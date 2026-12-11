"""
Offline self-test: runs the real code (providers, cache, transformations,
terminal commands, backlog, GUI API) against the built-in mock-up data
(``macro_library.demo``). No internet needed; nothing outside a temporary
folder is touched.

    macro-lib selftest            (or: python -m macro_library.selftest)
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
import warnings
from pathlib import Path
from typing import Callable, List, Tuple

import numpy as np
import pandas as pd


@contextlib.contextmanager
def _in_dir(path: Path):
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


def _quiet(fn, *args, **kwargs):
    """Run fn capturing its printed output; returns (result, output)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*args, **kwargs)
    return result, buf.getvalue()


# ---------------------------------------------------------------------------
# Checks: each returns a short "what was verified" string or raises
# ---------------------------------------------------------------------------
def check_catalog(ctx) -> str:
    from macro_library.data.catalog import INDICATORS, DataCatalog
    from macro_library.backlog import backlog_indicator_ids

    assert len(INDICATORS) == 124, len(INDICATORS)
    assert len(backlog_indicator_ids()) == 123
    assert {m.id for m in DataCatalog.search("selic")} >= {"SELIC_OVER", "SELIC_META"}
    return "124 catalog entries, 123 time series, search works"


def check_providers(ctx) -> str:
    from macro_library.demo import DemoEngine

    engine = DemoEngine(cache_dir=str(ctx["tmp"] / "cache_providers"))
    got = {}
    for key in ("SELIC_OVER", "US_CPI", "EMBI_BRASIL", "IBOVESPA"):  # BCB, FRED, Ipeadata, Yahoo
        df = engine.fetch_indicator(key, start_date="2001-01-01")
        assert len(df) > 100 and df[key].notna().all(), key
        got[key] = len(df)
    windows = [c[1] for c in engine.bcb.session.calls]
    assert len(windows) >= 5, "long BCB ranges must be split into <=5-year windows"
    for w in windows:
        a = pd.to_datetime(w["dataInicial"], format="%d/%m/%Y")
        b = pd.to_datetime(w["dataFinal"], format="%d/%m/%Y")
        assert b < a + pd.DateOffset(years=5), w
    return f"BCB (JSON, {len(windows)} windows), FRED (CSV), Ipeadata (OData), Yahoo parsed: {got}"


def check_cache(ctx) -> str:
    from macro_library.data.cache import StaleCacheWarning
    from macro_library.demo import DemoEngine

    engine = DemoEngine(cache_dir=str(ctx["tmp"] / "cache_test"))
    bcb = engine.bcb
    first = bcb.fetch_series("432", start_date="2023-01-01")
    wider = bcb.fetch_series("432", start_date="2001-01-01")
    assert wider["date"].min() < pd.Timestamp("2002-01-01") < first["date"].min(), "wider range must refetch"
    n = len(bcb.session.calls)
    bcb.fetch_series("432", start_date="2010-01-01", end_date="2012-12-31")
    assert len(bcb.session.calls) == n, "covered range must come from the cache"

    meta_path = engine.cache._meta_path("bcb_sgs_432")
    meta = json.loads(meta_path.read_text())
    meta["fetched_at"] = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=3)).isoformat()
    meta_path.write_text(json.dumps(meta))

    class Offline:
        headers = {}

        def get(self, *a, **k):
            raise ConnectionError("offline (simulated)")

    bcb.session = Offline()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        stale = bcb.fetch_series("432", start_date="2001-01-01")
    assert len(stale) == len(wider) and any(issubclass(w.category, StaleCacheWarning) for w in caught)
    return "wider request refetches, covered range served from cache, offline falls back with a warning"


def check_transformations(ctx) -> str:
    from macro_library.indicators.inflation import InflationEngine
    from macro_library.indicators.rolling import RollingEngine

    dates = pd.date_range("2018-01-01", "2021-12-31", freq="B")
    df = pd.DataFrame({"date": dates, "IDX": 100 * 1.05 ** ((dates - dates[0]).days / 365.25)})
    monthly = pd.DataFrame({"date": pd.date_range("2018-01-01", periods=48, freq="MS")})
    monthly["IPCA"] = 0.4 + np.random.default_rng(1).normal(0, 0.2, 48)
    both = df.merge(monthly, on="date", how="outer")

    out = RollingEngine.rebased_100(both, ["IDX", "IPCA"])
    assert abs(out["IDX_REBASED_100"].dropna().iloc[0] - 100) < 1e-9
    out = RollingEngine.zscore(both, ["IDX"])
    z = out["IDX_ZSCORE"].dropna()
    assert abs(z.mean()) < 1e-9 and abs(z.std() - 1) < 1e-9
    out = RollingEngine.yoy_pct(both, ["IDX"])
    assert abs(out["IDX_YOY_PCT"].dropna().iloc[-1] - 5.0) < 0.05, "5%/year index must show ~5% YoY"
    out = RollingEngine.accum_12m(both, ["IPCA"])
    ours = out.dropna(subset=["IPCA"])["IPCA_ACCUM_12M"].to_numpy()
    ref = InflationEngine.rolling_12m_cumulative(monthly["IPCA"]).to_numpy()
    assert np.allclose(ours[11:], ref[11:]) and np.isnan(ours[:11]).all(), "12m compounding must match InflationEngine"
    try:
        import polars as pl
        res = RollingEngine.yoy_pct(pl.from_pandas(df), ["IDX"], as_polars=True)
        assert "IDX_YOY_PCT" in res.columns
        extra = ", polars in/out"
    except ImportError:
        extra = ""
    return f"rebased_100, zscore, yoy_pct, accum_12m (matches InflationEngine){extra}"


def check_publication_lags(ctx) -> str:
    from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer

    ipca = pd.DataFrame({"date": pd.to_datetime(["2024-01-01", "2024-02-01"]), "IPCA": [0.42, 0.83]})
    selic = pd.DataFrame({"date": pd.date_range("2024-01-02", "2024-04-30", freq="B"), "SELIC_OVER": 11.0})
    df = TimeSeriesHarmonizer().align_to_daily(selic.merge(ipca, on="date", how="outer")).set_index("date")
    assert np.isnan(df.loc["2024-02-09", "IPCA"]), "January IPCA must not be known before its release"
    assert df.loc["2024-02-15", "IPCA"] == 0.42 and df.loc["2024-03-01", "IPCA"] == 0.42
    return "January IPCA appears only after its publication (mid-February), never on Jan 1"


def check_cli_fetch(ctx) -> str:
    from macro_library.backlog import read_backlog
    from macro_library.cli import main

    work = ctx["tmp"] / "cli_fetch"
    work.mkdir()
    with _in_dir(work):
        rc, out = _quiet(main, ["fetch", "SELIC_OVER,IPCA", "--demo", "--start", "2022-01-01", "--transform", "auto"])
        assert rc == 0, out
        assert "SELIC_OVER_MINUS_IPCA" in out, "spread column printed"
        folder = work / "data_backlog_python_demo"
        m1, frames1 = read_backlog(folder)
        rc, out = _quiet(main, ["fetch", "SELIC_OVER", "--demo", "--start", "2015-01-01"])
        m2, frames2 = read_backlog(folder)
    assert set(frames1) == {"SELIC_OVER", "IPCA"}
    assert len(frames2["SELIC_OVER"]) > len(frames1["SELIC_OVER"]), "second run must merge older data"
    assert len(frames2["IPCA"]) == len(frames1["IPCA"]), "series not fetched again must be kept"
    return f"'macro-lib fetch' printed the spread and saved/merged {folder.name} ({len(frames2['SELIC_OVER'])} SELIC rows)"


def check_cli_backlog(ctx) -> str:
    from macro_library.backlog import read_backlog
    from macro_library.cli import main

    work = ctx["tmp"] / "cli_backlog"
    work.mkdir()
    rc, out = _quiet(main, ["backlog", "--demo", "--start", "2018-01-01", "--out", str(work), "--format", "zip"])
    assert rc == 0, out
    archive = work / "data_backlog_python_demo.zip"
    manifest, frames = read_backlog(archive)
    ok = [e for e in manifest["series"] if e.get("status") == "ok"]
    assert len(ok) == 123 and len(frames) == 123, f"{len(ok)} ok"
    assert not any(e["id"] == "DI_FUTURES" for e in manifest["series"])
    ctx["archive"] = archive
    return f"'macro-lib backlog' saved {len(ok)}/123 series and packed {archive.name}"


def check_gui_api(ctx) -> str:
    from macro_library.demo import DemoEngine
    from macro_library.web.server import create_app

    app = create_app(DemoEngine(cache_dir=str(ctx["tmp"] / "cache_gui")))
    app.config["TESTING"] = True
    with app.test_client() as c:
        assert c.get("/").status_code == 200 and c.get("/app.js").status_code == 200
        status = c.get("/api/status").get_json()
        assert status["demo"] is True and status["app"] == "MacroSeries Studio"
        assert c.get("/api/catalog").get_json()["total"] == 124
        ind = c.get("/api/indicator?id=IPCA&start=2020-01-01").get_json()
        assert ind["count"] > 50
        raw = c.get("/api/series?indicators=SELIC_OVER,IPCA&start=2022-01-01&transform=none").get_json()
        auto = c.get("/api/series?indicators=SELIC_OVER,IPCA&start=2022-01-01&transform=auto").get_json()
        assert raw["warnings"], "different units must be flagged"
        assert not auto["warnings"] and auto["transforms"]["IPCA"] == "accum_12m"
    return "status (demo flag), catalog, indicator, /api/series with transform=auto and unit warnings"


def check_bundle(ctx) -> str:
    from macro_library.web.bundle import BUNDLE_FILENAME, STATIC_DIR, build_bundle

    on_disk = (STATIC_DIR / BUNDLE_FILENAME).read_text(encoding="utf-8")
    assert on_disk == build_bundle(), "static/macrolib_bundle.js is outdated: run `macro-lib build-web`"
    return "static/macrolib_bundle.js matches the library"


def check_gui_lifecycle(ctx) -> str:
    from macro_library.web.lifecycle import BrowserWatchdog

    t, stopped = [0.0], []
    w = BrowserWatchdog(lambda: stopped.append(t[0]), grace=8, timeout=180, clock=lambda: t[0])
    assert not w.check(), "must not stop before a tab connected"
    w.heartbeat("tab"); t[0] = 5; w.goodbye("tab"); t[0] = 6; w.check(); t[0] = 7; w.heartbeat("tab-reloaded")
    t[0] = 30; assert not w.check(), "a reload must not stop the server"
    w.goodbye("tab-reloaded"); t[0] = 31; w.check(); t[0] = 40
    assert w.check() and stopped, "closing the last tab must stop the server"
    return "the server stops after the last GUI tab closes, not on a reload"


def check_saved_combinations(ctx) -> str:
    from macro_library.demo import DemoEngine
    from macro_library.web.server import create_app

    views_file = ctx["tmp"] / "views.json"
    app = create_app(DemoEngine(cache_dir=str(ctx["tmp"] / "cache_views")), views_file=views_file)
    with app.test_client() as c:
        view = {"id": "v1", "name": "Real Interest Rate", "series": [{"catalogId": "SELIC_OVER"}, {"catalogId": "IPCA"}],
                "settings": {"displayMode": "difference", "seriesA": "SELIC_OVER", "seriesB": "IPCA", "transformMode": "auto"}}
        assert c.post("/api/views", json={"views": [view]}).status_code == 200
        got = c.get("/api/views").get_json()["views"]
        assert got == [view] and views_file.is_file()
        assert c.post("/api/views", json={"views": [{"name": "no id"}]}).status_code == 400
    return "a saved combination (Real Interest Rate = Selic - IPCA) is stored on disk and read back"


def check_included_backlog(ctx) -> str:
    from macro_library.backlog import read_backlog
    from macro_library.web.server import default_included_backlog

    path = default_included_backlog()
    if not path.is_file():
        return f"no {path.name} in the project folder (optional)"
    manifest, frames = read_backlog(path)
    assert frames, "the included backlog has no series"
    return f"{path.name}: {len(frames)} series, created {str(manifest.get('created_at', '?'))[:10]}"


CHECKS: List[Tuple[str, Callable]] = [
    ("Catalog", check_catalog),
    ("Data providers on mock HTTP", check_providers),
    ("Cache coverage / refresh / offline fallback", check_cache),
    ("Transformations (RollingEngine)", check_transformations),
    ("Publication lags (no look-ahead)", check_publication_lags),
    ("Terminal: macro-lib fetch -> data_backlog_python", check_cli_fetch),
    ("Terminal: macro-lib backlog (all series)", check_cli_backlog),
    ("GUI server API", check_gui_api),
    ("GUI server stops when its tab closes", check_gui_lifecycle),
    ("Saved combinations (stored on disk)", check_saved_combinations),
    ("Included data backlog (data_backlog.zip)", check_included_backlog),
    ("GUI bundle up to date", check_bundle),
]


def run_all(keep: bool = False, stream=None) -> Tuple[int, int]:
    """Run every check; returns (passed, failed)."""
    stream = stream or sys.stdout
    tmp = Path(tempfile.mkdtemp(prefix="macrolib_selftest_"))
    ctx = {"tmp": tmp}
    passed = failed = 0
    print("macro_library offline self-test (synthetic data, no internet)\n", file=stream)
    try:
        for name, fn in CHECKS:
            t0 = time.time()
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    detail = fn(ctx)
                passed += 1
                print(f"[PASS] {name} ({time.time() - t0:.1f}s)\n       {detail}", file=stream)
            except Exception as e:
                failed += 1
                print(f"[FAIL] {name}: {e}", file=stream)
                print("       " + traceback.format_exc().strip().replace("\n", "\n       "), file=stream)
    finally:
        if keep:
            print(f"\nTest files kept in: {tmp}", file=stream)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{passed} passed, {failed} failed", file=stream)
    return passed, failed


def main(keep: bool = False) -> int:
    _, failed = run_all(keep=keep)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(keep="--keep" in sys.argv))
