"""
Demo / offline mock-up data.

``DemoEngine`` is a real ``DataEngine`` whose *network layer* is replaced by
deterministic synthetic data: the BCB, FRED and Ipeadata providers receive
fake HTTP responses in the exact formats those APIs use (JSON / CSV / OData),
and Yahoo downloads are simulated. Everything else — parsing, 5-year BCB
chunking, caching, merging, transformations, the GUI API — runs unchanged.

Used by ``macro-lib ... --demo`` (try the tools without internet) and by the
offline self-test (``macro-lib selftest``). Demo data is fake: the GUI shows a
"DEMO DATA" badge and the terminal writes to ``data_backlog_python_demo``.
"""

from __future__ import annotations

import atexit
import json
import re
import shutil
import tempfile
import zlib
from functools import lru_cache
from typing import Optional

import numpy as np
import pandas as pd

from macro_library.data.cache import CacheManager
from macro_library.data.catalog import INDICATORS
from macro_library.data.engine import DataEngine
from macro_library.indicators.rolling import unit_kind

HISTORY_START = pd.Timestamp("1995-01-02")


def _today() -> pd.Timestamp:
    return pd.Timestamp.today().normalize()


def _meta_for(provider: str, code: str):
    for meta in INDICATORS.values():
        if meta.provider.value == provider and meta.code.upper() == str(code).upper():
            return meta
    return None


@lru_cache(maxsize=512)
def synthetic_series(key: str, unit: str, frequency: str, end: Optional[str] = None) -> pd.Series:
    """
    Deterministic fake history (1995 -> today) shaped by the unit:
    monthly % rates ~0.4%, annual rates mean-reverting around 9% (3% for US/euro
    series), % levels around 8, levels as a growing random walk from 100.
    The value of a given date never depends on the requested window.
    """
    end_ts = pd.Timestamp(end) if end else _today()
    freq = {"Daily": "B", "Monthly": "MS", "Quarterly": "QS"}.get(frequency, "MS")
    dates = pd.date_range(HISTORY_START, end_ts, freq=freq)
    if freq != "B":
        # like real releases: only completed months / quarters exist
        period_ends = dates.to_period("Q" if freq == "QS" else "M").to_timestamp(how="end")
        dates = dates[period_ends < end_ts]
    n = len(dates)
    rng = np.random.default_rng(zlib.crc32(key.encode("utf-8")))
    steps_per_year = {"B": 252, "MS": 12, "QS": 4}[freq]
    kind = unit_kind(unit)
    us = key.startswith(("US_", "ECB", "FED", "EURO"))
    if kind == "rate_monthly":
        vals = 0.4 + 0.25 * np.sin(np.arange(n) / steps_per_year * 2.1) + rng.normal(0, 0.15, n)
    elif kind == "rate_daily":
        annual = 9.0 + 3.0 * np.sin(np.arange(n) / steps_per_year)
        vals = ((1 + annual / 100) ** (1 / 252) - 1) * 100
    elif kind in ("rate_annual", "pct_level"):
        level = 3.0 if us else (9.0 if kind == "rate_annual" else 8.0)
        x = np.empty(n)
        x[0] = level
        shocks = rng.normal(0, 2.0 / np.sqrt(steps_per_year), n)
        for i in range(1, n):
            x[i] = x[i - 1] + 0.5 / steps_per_year * (level - x[i - 1]) + shocks[i]
        vals = np.clip(x, 0.25, None)
    else:
        vol = 0.03 if "index number" in unit.lower() else 0.15   # price indexes move slowly, markets do not
        returns = rng.normal(0.04 / steps_per_year, vol / np.sqrt(steps_per_year), n)
        vals = 100 * np.exp(np.cumsum(returns))
    return pd.Series(np.round(vals, 6), index=dates)


def _series_for(provider: str, code: str) -> pd.Series:
    meta = _meta_for(provider, code)
    if meta is not None:
        return synthetic_series(meta.id, meta.primary_metric, meta.frequency.value)
    # unknown code (e.g. an SGS code typed by the user): a daily-ish annual rate
    return synthetic_series(f"{provider}:{code}", "% a.a.", "Monthly")


class _Response:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text

    def json(self):
        return json.loads(self.text) if self.text else None


class MockBCBSession:
    """Answers like api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados (JSON, DD/MM/YYYY, 404 if empty)."""

    def __init__(self):
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None, **kwargs):
        self.calls.append((url, dict(params or {})))
        code = re.search(r"bcdata\.sgs\.(\d+)", url).group(1)
        s = _series_for("bcb", code)
        params = params or {}
        if params.get("dataInicial"):
            s = s[s.index >= pd.to_datetime(params["dataInicial"], format="%d/%m/%Y")]
        if params.get("dataFinal"):
            s = s[s.index <= pd.to_datetime(params["dataFinal"], format="%d/%m/%Y")]
        if s.empty:
            return _Response(404, "")
        rows = [{"data": d.strftime("%d/%m/%Y"), "valor": f"{v:.6f}"} for d, v in s.items()]
        return _Response(200, json.dumps(rows))


class MockFREDSession:
    """Answers like fred.stlouisfed.org/graph/fredgraph.csv?id=... (full-history CSV)."""

    def __init__(self):
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None, **kwargs):
        self.calls.append(url)
        code = url.split("id=", 1)[1]
        s = _series_for("fred", code)
        lines = [f"observation_date,{code}"] + [f"{d:%Y-%m-%d},{v}" for d, v in s.items()]
        return _Response(200, "\n".join(lines) + "\n")


class MockIpeaSession:
    """Answers like the Ipeadata OData v4 ValoresSerie endpoint."""

    def __init__(self):
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None, **kwargs):
        self.calls.append(url)
        code = re.search(r"SERCODIGO='([^']+)'", url).group(1)
        s = _series_for("ipea", code)
        rows = [{"VALDATA": f"{d:%Y-%m-%d}T00:00:00-03:00", "VALVALOR": v} for d, v in s.items()]
        return _Response(200, json.dumps({"value": rows}))


def _yahoo_download(ticker: str, col_name: str, start_date=None, end_date=None) -> pd.DataFrame:
    s = _series_for("yahoo", ticker)
    s = s[s.index >= pd.to_datetime(start_date or "2000-01-01")]
    if end_date:
        s = s[s.index <= pd.to_datetime(end_date)]
    return pd.DataFrame({"date": s.index, col_name: s.to_numpy()})


class DemoEngine(DataEngine):
    """``DataEngine`` on synthetic data (no internet). Uses its own temporary cache."""

    demo = True

    def __init__(self, cache_dir: Optional[str] = None):
        if cache_dir is None:
            cache_dir = tempfile.mkdtemp(prefix="macrolib_demo_cache_")
            atexit.register(shutil.rmtree, cache_dir, True)
        super().__init__(cache_manager=CacheManager(cache_dir))
        self.bcb.session = MockBCBSession()
        self.bcb.chunk_pause = 0.0
        self.fred.session = MockFREDSession()
        self.ipea.session = MockIpeaSession()
        self.yahoo._download = _yahoo_download

    def fetch_indicator(self, indicator, start_date=None, end_date=None, use_cache=True, as_polars=False):
        key = str(getattr(indicator, "value", indicator)).upper()
        if key == "DI_FUTURES":  # a B3 curve, not a time series: give a synthetic 1-year vertex instead of pyield
            s = synthetic_series(key, "% a.a.", "Daily")
            s = s[(s.index >= pd.to_datetime(start_date or "2023-01-01")) & (s.index <= pd.to_datetime(end_date or _today()))]
            return pd.DataFrame({"date": s.index, key: s.to_numpy()})
        return super().fetch_indicator(indicator, start_date, end_date, use_cache=use_cache, as_polars=as_polars)
