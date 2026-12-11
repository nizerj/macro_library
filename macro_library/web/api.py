"""
Transport-agnostic API behind the Macro Library web GUI (MacroSeries Studio).

The same functions serve two runtimes, so they always answer identically:

* the local Flask server (``macro_library.web.server``), and
* the in-browser Python runtime (Pyodide), see ``pyodide_bootstrap.py``.

Keep this module free of Flask / server-only imports: it is executed inside
the browser too.
"""

from __future__ import annotations

import math
import warnings
from typing import Any, Dict, List, Mapping, Optional

import pandas as pd

from macro_library import __version__
from macro_library.data.cache import StaleCacheWarning
from macro_library.data.catalog import INDICATORS, Category, Domain, DataCatalog, IndicatorMeta
from macro_library.indicators.rolling import (
    TRANSFORM_CHOICES,
    TRANSFORM_LABELS,
    TRANSFORMS,
    RollingEngine,
    suggest_transform,
    transform_warning,
    transformed_unit,
    unit_family,
)
from macro_library.timeseries.publication import publication_lag_bd, to_publication_dates

APP_NAME = "MacroSeries Studio"

# Friendly metadata for common SGS codes that the catalog does not describe.
# Ported from graph_plotter/app.py (SGS_METADATA) so its presets keep their names
# (series names stay in Portuguese, as published by the Central Bank).
SGS_PRESETS: Dict[str, Dict[str, str]] = {
    "432": {"name": "Taxa Selic Meta (% a.a.)", "unit": "% a.a.", "freq": "Daily"},
    "11": {"name": "Taxa CDI (% a.a.)", "unit": "% a.a.", "freq": "Daily"},
    "433": {"name": "IPCA - Variação Mensal (%)", "unit": "%", "freq": "Monthly"},
    "189": {"name": "IGP-M - Variação Mensal (%)", "unit": "%", "freq": "Monthly"},
    "4537": {"name": "Dívida Bruta do Governo Geral - DBGG (% PIB)", "unit": "% do PIB", "freq": "Monthly"},
    "4504": {"name": "Dívida Líquida do Setor Público - DLSP (% PIB)", "unit": "% do PIB", "freq": "Monthly"},
    "25053": {"name": "Custo Médio da DPF em 12 meses (% a.a.)", "unit": "% a.a.", "freq": "Monthly"},
    "1": {"name": "Taxa de Câmbio USD/BRL (PTAX Venda)", "unit": "R$", "freq": "Daily"},
    "24363": {"name": "IBC-Br - Índice de Atividade Econômica", "unit": "Índice", "freq": "Monthly"},
    "13522": {"name": "Meta para a Inflação (% a.a.)", "unit": "% a.a.", "freq": "Annual"},
    "4380": {"name": "PIB Acumulado 12 Meses (R$ Milhões)", "unit": "R$ Milhões", "freq": "Monthly"},
    "12": {"name": "Taxa Selic Acumulada no Mês (% a.m.)", "unit": "% a.m.", "freq": "Monthly"},
}


# Catalog entries that are not a single time series. They stay in the library
# catalog but the GUI hides them and the data backlog skips them.
NON_TIMESERIES: Dict[str, str] = {
    "DI_FUTURES": (
        "The B3 DI futures curve is a term structure, not a single time series: building it as a "
        "series requires downloading one curve per day (~1,250 downloads since 2001). Use "
        "B3DIProvider.fetch_curve / fetch_vertices_history in the library instead."
    ),
}


class ApiError(Exception):
    """Error carrying an HTTP-like status code for the GUI."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def parse_date(value: Any) -> Optional[pd.Timestamp]:
    """
    Parse the date formats used by the GUI: ``YYYY-MM-DD``, ``DD/MM/YYYY``,
    ``MM/YYYY``, ``YYYY-MM`` and ``YYYY``. Returns None for empty input.

    Slash dates are always day-first (Brazilian convention), unlike a bare
    ``pd.to_datetime`` which would read ``01/02/2001`` as January 2nd.
    """
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        if "/" in s:
            parts = s.split("/")
            if len(parts) == 3:
                return pd.Timestamp(int(parts[2]), int(parts[1]), int(parts[0]))
            if len(parts) == 2:
                return pd.Timestamp(int(parts[1]), int(parts[0]), 1)
        elif s.isdigit() and len(s) == 4:
            return pd.Timestamp(int(s), 1, 1)
        else:
            parts = s[:10].split("-")
            if len(parts) == 3:
                return pd.Timestamp(int(parts[0]), int(parts[1]), int(parts[2]))
            if len(parts) == 2:
                return pd.Timestamp(int(parts[0]), int(parts[1]), 1)
    except ValueError:
        pass
    raise ApiError(f"Invalid date: '{s}'. Use YYYY-MM-DD or DD/MM/YYYY.", 400)


def _iso(ts: Optional[pd.Timestamp]) -> Optional[str]:
    return ts.strftime("%Y-%m-%d") if ts is not None else None


def indicator_to_dict(meta: IndicatorMeta) -> Dict[str, str]:
    return {
        "id": meta.id,
        "name": meta.name,
        "domain": meta.domain.value,
        "category": meta.category.value,
        "frequency": meta.frequency.value,
        "source_entity": meta.source_entity,
        "primary_metric": meta.primary_metric,
        "code": meta.code,
        "provider": meta.provider.value,
        "description": meta.description,
        "timeseries": meta.id not in NON_TIMESERIES,
        "publication_lag_bd": publication_lag_bd(meta.id),
    }


def frame_to_records(df: Optional[pd.DataFrame], column: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Convert a provider DataFrame (``date`` + one value column) into
    ``[{"date": "YYYY-MM-DD", "value": float}, ...]`` sorted by date.
    Missing / non-finite observations are dropped.
    """
    if df is None or len(df) == 0:
        return []
    if "date" not in df.columns:
        if isinstance(df.index, pd.DatetimeIndex):
            df = df.reset_index().rename(columns={df.index.name or "index": "date"})
        else:
            return []

    value_col = column if column and column in df.columns else None
    if value_col is None:
        candidates = [c for c in df.columns if c != "date"]
        if not candidates:
            return []
        value_col = candidates[0]

    out = pd.DataFrame({
        "date": pd.to_datetime(df["date"], errors="coerce"),
        "value": pd.to_numeric(df[value_col], errors="coerce"),
    }).dropna()
    out = out.sort_values("date").drop_duplicates(subset="date", keep="last")

    records = []
    for d, v in zip(out["date"], out["value"]):
        fv = float(v)
        if math.isfinite(fv):
            records.append({"date": d.strftime("%Y-%m-%d"), "value": fv})
    return records


def _fetch_with_warnings(fn, *args, **kwargs):
    """Run a provider call, collecting StaleCacheWarning messages for the GUI."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", StaleCacheWarning)
        result = fn(*args, **kwargs)
    notes = [str(w.message) for w in caught if issubclass(w.category, StaleCacheWarning)]
    return result, notes


def provider_capabilities() -> Dict[str, bool]:
    """Which data providers can work in the current Python environment."""
    from macro_library.data.b3 import HAS_PYIELD
    from macro_library.data.yahoo import HAS_YFINANCE

    return {"bcb": True, "ipea": True, "fred": True, "yahoo": bool(HAS_YFINANCE), "b3": bool(HAS_PYIELD)}


def server_provider_notes() -> Dict[str, str]:
    """Why an unavailable provider is unavailable (server runtime)."""
    caps = provider_capabilities()
    notes = {}
    if not caps["yahoo"]:
        notes["yahoo"] = "The server does not have the yfinance package installed (pip install yfinance)."
    if not caps["b3"]:
        notes["b3"] = "The server does not have the pyield package installed (pip install pyield)."
    return notes


# ---------------------------------------------------------------------------
# Payloads
# ---------------------------------------------------------------------------
def catalog_payload(
    search: Optional[str] = None,
    domain: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    """All catalog indicators (optionally filtered) plus the filter vocabularies."""
    items = DataCatalog.search(search) if search else DataCatalog.list_all()
    if domain and domain.lower() != "all":
        items = [m for m in items if m.domain.value.lower() == domain.lower()]
    if category and category.lower() != "all":
        items = [m for m in items if m.category.value.lower() == category.lower()]

    result = [indicator_to_dict(m) for m in items]
    return {
        "total": len(result),
        "domains": [d.value for d in Domain],
        "categories": [c.value for c in Category],
        "indicators": result,
    }


def indicator_payload(
    engine,
    indicator_id: str,
    start: Any = None,
    end: Any = None,
) -> Dict[str, Any]:
    """Raw observations (native frequency) of one catalog indicator via ``DataEngine``."""
    key = str(indicator_id or "").strip().upper()
    if not key:
        raise ApiError("Missing 'id' parameter.", 400)
    meta = INDICATORS.get(key)
    if meta is None:
        raise ApiError(f"Indicator '{key}' is not in the catalog.", 404)
    if key in NON_TIMESERIES:
        raise ApiError(NON_TIMESERIES[key], 422)

    start_ts, end_ts = parse_date(start), parse_date(end)
    try:
        df, notes = _fetch_with_warnings(engine.fetch_indicator, key, start_date=_iso(start_ts), end_date=_iso(end_ts))
    except ImportError as e:
        raise ApiError(f"{meta.name} ({key}) needs a package that is missing in this environment: {e}", 501)
    except Exception as e:  # network / provider failure
        raise ApiError(f"Could not fetch {meta.name} ({key}) from {meta.source_entity}: {e}", 502)

    if not isinstance(df, pd.DataFrame) and hasattr(df, "to_pandas"):
        df = df.to_pandas()
    records = frame_to_records(df, column=key)
    return {
        "id": key,
        "metadata": indicator_to_dict(meta),
        "start": _iso(start_ts),
        "end": _iso(end_ts),
        "count": len(records),
        "warnings": notes,
        "data": records,
    }


def sgs_metadata(code: str) -> Dict[str, str]:
    """Name / unit / frequency for an arbitrary BCB SGS code (catalog first, then presets)."""
    for meta in INDICATORS.values():
        if meta.provider.value == "bcb" and meta.code == code:
            return {
                "id": meta.id,
                "name": meta.name,
                "unit": meta.primary_metric,
                "freq": meta.frequency.value,
                "category": meta.category.value,
            }
    if code in SGS_PRESETS:
        return dict(SGS_PRESETS[code])
    return {"name": f"SGS series {code}", "unit": "", "freq": "N/A"}


def sgs_payload(engine, code: Any, start: Any = None, end: Any = None) -> Dict[str, Any]:
    """Any BCB SGS series by numeric code, fetched through the library's ``BCBProvider``."""
    code_str = str(code or "").strip()
    if not code_str.isdigit():
        raise ApiError("Invalid or missing SGS code.", 400)

    start_ts, end_ts = parse_date(start), parse_date(end)
    try:
        df, notes = _fetch_with_warnings(
            engine.bcb.fetch_series, code_str, start_date=_iso(start_ts), end_date=_iso(end_ts)
        )
    except Exception as e:
        raise ApiError(f"Could not fetch SGS series {code_str} from the Central Bank: {e}", 502)

    if not isinstance(df, pd.DataFrame) and hasattr(df, "to_pandas"):
        df = df.to_pandas()
    records = frame_to_records(df)
    return {
        "code": int(code_str),
        "metadata": sgs_metadata(code_str),
        "start": _iso(start_ts),
        "end": _iso(end_ts),
        "count": len(records),
        "warnings": notes,
        "data": records,
    }


def _parse_bool(value: Any, default: bool) -> bool:
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() not in ("0", "false", "no", "off")


def resolve_transforms(transform: Any, keys: List[str]) -> Dict[str, str]:
    """
    ``transform`` is one method for all series (``none``, ``rebased_100``,
    ``zscore``, ``yoy_pct``, ``accum_12m`` or ``auto``) or per series, e.g.
    ``IPCA:accum_12m,SELIC_OVER:none`` (unlisted series: none).
    """
    spec = (transform or "none").strip()
    if ":" in spec:
        chosen = {}
        for part in spec.split(","):
            if not part.strip():
                continue
            key, _, method = part.partition(":")
            chosen[key.strip().upper()] = method.strip().lower()
    else:
        chosen = {k: spec.lower() for k in keys}
    methods = {}
    for k in keys:
        m = chosen.get(k, "none")
        if m not in TRANSFORM_CHOICES:
            raise ApiError(f"Unknown transform '{m}'. Use one of: {', '.join(TRANSFORM_CHOICES)}.", 400)
        if m == "auto":
            meta = INDICATORS.get(k)
            m = suggest_transform(meta.primary_metric if meta else "")
        methods[k] = m
    return methods


def build_series_frame(engine, harmonizer, keys, start_ts, end_ts, methods, use_lags):
    """
    Shared by ``/api/series`` and ``macro-lib fetch``. Returns
    ``(df_raw, df, available_keys)``: the downloaded native observations and a
    daily business-day frame where each series was (1) transformed on its own
    observations (yoy_pct / accum_12m), (2) moved to its publication dates when
    ``use_lags``, (3) aligned and forward-filled, (4) cut to the range and
    transformed relative to it (rebased_100 / zscore). ``df`` is None if no data.
    """
    needs_history = any(m in ("yoy_pct", "accum_12m") for m in methods.values())
    # YoY / 12-month compounding need one extra year of history before the start
    fetch_start = start_ts - pd.DateOffset(months=13) if (start_ts is not None and needs_history) else start_ts
    df_raw = engine.fetch_multiple(keys, start_date=_iso(fetch_start), end_date=_iso(end_ts))
    if df_raw is None or df_raw.empty or "date" not in df_raw.columns:
        return df_raw, None, []
    df_raw = df_raw.copy()
    df_raw["date"] = pd.to_datetime(df_raw["date"])
    avail = [k for k in keys if k in df_raw.columns]
    if not avail:
        return df_raw, None, []

    parts = []
    for k in avail:
        native = df_raw[["date", k]].dropna()
        if methods.get(k) in ("yoy_pct", "accum_12m"):
            native = RollingEngine.apply_transform(native, methods[k], [k]).dropna()
        if use_lags:
            native = to_publication_dates(native, k)
        parts.append(native)
    merged = parts[0]
    for part in parts[1:]:
        merged = merged.merge(part, on="date", how="outer")

    df = harmonizer.align_to_daily(merged, apply_publication_lags=False, ffill=True)
    if start_ts is not None:
        df = df[df["date"] >= start_ts]
    # values whose publication date is still in the future are not known yet
    df = df[df["date"] <= (end_ts if end_ts is not None else pd.Timestamp.today().normalize())]
    df = df.sort_values("date").reset_index(drop=True)
    for k in avail:
        if methods.get(k) in ("rebased_100", "zscore"):
            df = RollingEngine.apply_transform(df, methods[k], [k])
    return df_raw, df, avail


def series_payload(
    engine,
    harmonizer,
    indicators: str,
    start: Any = None,
    end: Any = None,
    window: Any = 21,
    diff_a: str = "",
    diff_b: str = "",
    transform: str = "none",
    lags: Any = None,
) -> Dict[str, Any]:
    """
    Up to 3 series aligned on a daily business-day grid, with rolling means, stats
    and the A minus B spread (legacy ``/api/series``), plus:

    * ``transform``: none | rebased_100 | zscore | yoy_pct | accum_12m | auto, for all
      series or per series (``IPCA:accum_12m,SELIC_OVER:none``), applied *before*
      the spread so series with different units or scales (e.g. an annual policy
      rate vs a monthly inflation rate) become comparable;
    * ``lags`` (default on): monthly/quarterly series are placed on their
      publication dates, so the spread never uses a value before it was published.
    """
    try:
        rolling_window = int(window or 21)
    except (TypeError, ValueError):
        raise ApiError("'window' must be an integer number of business days.", 400)
    use_lags = _parse_bool(lags, True)
    diff_a, diff_b = (diff_a or "").strip().upper(), (diff_b or "").strip().upper()

    keys = []
    for k in (indicators or "").split(","):
        k_clean = k.strip().upper()
        if k_clean and k_clean not in keys:
            keys.append(k_clean)
    keys = keys[:3]  # Enforce maximum of 3 series
    if not keys:
        raise ApiError("Please select at least 1 series.", 400)

    methods = resolve_transforms(transform, keys)

    start_ts, end_ts = parse_date(start), parse_date(end)
    base = {
        "selected": keys,
        "rolling_window": rolling_window,
        "transform": (transform or "none").strip().lower(),
        "transforms": methods,
        "publication_lags": use_lags,
        "units": {},
        "warnings": [],
    }
    df_raw, df, avail = build_series_frame(engine, harmonizer, keys, start_ts, end_ts, methods, use_lags)
    if df is None:
        return {**base, "dates": [], "series": {}, "rolling_mean": {}, "stats": {}, "comparison": None}

    df_rolled = RollingEngine.rolling_stats(df, columns=avail, window=rolling_window)

    def _clean(series):
        return [round(float(v), 6) if pd.notna(v) else None for v in series]

    dates = df_rolled["date"].dt.strftime("%Y-%m-%d").tolist()
    series_out, rolling_mean_out, stats_out = {}, {}, {}
    for k in avail:
        meta = INDICATORS.get(k)
        raw_unit = meta.primary_metric if meta else ""
        unit = transformed_unit(raw_unit, methods[k])
        base["units"][k] = unit
        note = transform_warning(raw_unit, methods[k], k)
        if note:
            base["warnings"].append(note)
        s = pd.to_numeric(df_rolled[k], errors="coerce")
        sma_col = f"{k}_SMA_{rolling_window}"
        s_sma = pd.to_numeric(df_rolled[sma_col], errors="coerce") if sma_col in df_rolled.columns else s
        series_out[k] = _clean(s)
        rolling_mean_out[k] = _clean(s_sma)
        valid = s.dropna()
        if len(valid) > 0:
            first_v, last_v = float(valid.iloc[0]), float(valid.iloc[-1])
            stats_out[k] = {
                "id": k,
                "name": meta.name if meta else k,
                "category": meta.category.value if meta else "",
                "unit": unit,
                "source": meta.source_entity if meta else "",
                "latest": round(last_v, 4),
                "first": round(first_v, 4),
                "change": round(last_v - first_v, 4),
                "min": round(float(valid.min()), 4),
                "max": round(float(valid.max()), 4),
                "mean": round(float(valid.mean()), 4),
                "std": round(float(valid.std()), 4) if len(valid) > 1 else 0.0,
                "count": int(len(valid)),
            }

    # Comparison pair (two juxtaposed series and their difference A - B)
    comparison = None
    if len(avail) >= 2:
        pair_a = diff_a if diff_a in avail else avail[0]
        pair_b = diff_b if (diff_b in avail and diff_b != pair_a) else (avail[1] if avail[0] == pair_a else avail[0])
        df_diff = RollingEngine.compute_difference(
            df_rolled, pair_a, pair_b, output_col="PAIR_DIFF", rolling_window=rolling_window
        )
        diff_s = pd.to_numeric(df_diff["PAIR_DIFF"], errors="coerce")
        diff_sma = pd.to_numeric(df_diff[f"PAIR_DIFF_SMA_{rolling_window}"], errors="coerce")
        valid_diff = diff_s.dropna()
        meta_a, meta_b = INDICATORS.get(pair_a), INDICATORS.get(pair_b)
        unit_a, unit_b = base["units"].get(pair_a, ""), base["units"].get(pair_b, "")
        fam_a = unit_family(meta_a.primary_metric if meta_a else "", methods[pair_a])
        fam_b = unit_family(meta_b.primary_metric if meta_b else "", methods[pair_b])
        if "unknown" not in (fam_a, fam_b) and fam_a != fam_b:
            base["warnings"].append(
                f"{pair_a} ({unit_a}) and {pair_b} ({unit_b}) are not on the same scale: the difference mixes "
                "units. Try transform=auto (12-month compounded for monthly % rates, YoY % for levels) or zscore."
            )
        comparison = {
            "series_a": pair_a,
            "series_b": pair_b,
            "name_a": meta_a.name if meta_a else pair_a,
            "name_b": meta_b.name if meta_b else pair_b,
            "label": f"{pair_a} minus {pair_b}",
            "difference": _clean(diff_s),
            "difference_rolling": _clean(diff_sma),
            "stats": {
                "latest": round(float(valid_diff.iloc[-1]), 4) if len(valid_diff) > 0 else None,
                "mean": round(float(valid_diff.mean()), 4) if len(valid_diff) > 0 else None,
                "min": round(float(valid_diff.min()), 4) if len(valid_diff) > 0 else None,
                "max": round(float(valid_diff.max()), 4) if len(valid_diff) > 0 else None,
            },
        }

    return {
        **base,
        "dates": dates,
        "series": series_out,
        "rolling_mean": rolling_mean_out,
        "stats": stats_out,
        "comparison": comparison,
    }


def status_payload(
    engine=None,
    runtime: str = "server",
    providers: Optional[Mapping[str, bool]] = None,
    notes: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    cached = 0
    cache = getattr(engine, "cache", None)
    if cache is not None:
        if hasattr(cache, "entry_count"):
            cached = cache.entry_count()
        elif getattr(cache, "cache_dir", None) is not None:
            try:
                cached = sum(1 for _ in cache.cache_dir.glob("*.parquet"))
            except OSError:
                cached = 0
    return {
        "status": "online",
        "app": APP_NAME,
        "version": __version__,
        "runtime": runtime,
        "demo": bool(getattr(engine, "demo", False)),
        "catalog_total": len(INDICATORS),
        "cached_series_count": cached,
        "providers": dict(providers) if providers is not None else provider_capabilities(),
        "provider_notes": dict(notes) if notes is not None else (server_provider_notes() if providers is None else {}),
        "presets": SGS_PRESETS,
    }


# ---------------------------------------------------------------------------
# Router (used by the in-browser runtime; Flask has its own routes)
# ---------------------------------------------------------------------------
def dispatch(
    engine,
    path: str,
    params: Optional[Mapping[str, Any]] = None,
    runtime: str = "pyodide",
    providers: Optional[Mapping[str, bool]] = None,
    provider_notes: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Route ``path`` + ``params`` to a payload. Returns ``{"status": int, "body": dict}``."""
    p = dict(params or {})
    try:
        if path == "/api/status":
            body = status_payload(engine, runtime=runtime, providers=providers, notes=provider_notes)
        elif path == "/api/catalog":
            body = catalog_payload(p.get("search"), p.get("domain"), p.get("category"))
        elif path == "/api/indicator":
            body = indicator_payload(engine, p.get("id"), p.get("start"), p.get("end"))
        elif path == "/api/sgs":
            body = sgs_payload(engine, p.get("code"), p.get("start"), p.get("end"))
        elif path == "/api/series":
            from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer
            body = series_payload(
                engine, TimeSeriesHarmonizer(), p.get("indicators", ""), p.get("start"), p.get("end"),
                p.get("window", 21), p.get("diff_a", ""), p.get("diff_b", ""),
                p.get("transform", "none"), p.get("lags"),
            )
        else:
            return {"status": 404, "body": {"error": f"Unknown route: {path}"}}
    except ApiError as e:
        return {"status": e.status, "body": {"error": e.message}}
    except Exception as e:  # never let the GUI hang on an unexpected error
        return {"status": 500, "body": {"error": f"Internal error: {e}"}}
    return {"status": 200, "body": body}
