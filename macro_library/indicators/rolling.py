"""
General Rolling Indicators & Series Comparison Engine.
Supports both Pandas and Polars DataFrames.
"""

from typing import Optional, List, Union
import numpy as np
import pandas as pd
import polars as pl
from macro_library.config import ANNUAL_BUSINESS_DAYS


# Transformations that make series with different units / scales comparable.
# The GUI (static/transforms.js) implements the same formulas; keep them in sync.
TRANSFORMS = ("none", "rebased_100", "zscore", "yoy_pct", "accum_12m")
# "auto" picks a transformation per series from its unit (see suggest_transform)
TRANSFORM_CHOICES = TRANSFORMS + ("auto",)
TRANSFORM_LABELS = {
    "none": "Levels (no transformation)",
    "rebased_100": "Rebased (first value = 100)",
    "zscore": "Z-score (standard deviations from the mean)",
    "yoy_pct": "Year-over-year % change",
    "accum_12m": "12-month compounded % (for monthly % rates, e.g. inflation)",
    "auto": "Auto: comparable units (per series)",
}
# Max distance between "one year before" and the observation used as the YoY base
YOY_BASE_TOLERANCE = pd.Timedelta(days=92)
# accum_12m: the series must start at most this long after "one year before t"
ACCUM_START_TOLERANCE = pd.Timedelta(days=31)


def transformed_unit(unit: str, method: str) -> str:
    """Unit label of a series after ``method``."""
    return {
        "rebased_100": "Index (first = 100)",
        "zscore": "Z-score",
        "yoy_pct": "% YoY",
        "accum_12m": "% 12m compounded",
    }.get(method, unit or "")


def unit_kind(unit: str) -> str:
    """
    Classify a unit label (catalog ``primary_metric``) for comparability:
    ``rate_monthly`` / ``rate_daily`` (% change per period), ``rate_annual``,
    ``pct_level`` (a percentage that is a level, e.g. unemployment, % of GDP,
    spreads in p.p.), ``level`` (indexes, prices, currency amounts, counts) or
    ``unknown`` (empty label).
    """
    u = (unit or "").strip().lower()
    if not u:
        return "unknown"
    if "monthly" in u or "a.m." in u or "m/m" in u:
        return "rate_monthly"
    if "daily" in u or "a.d." in u:
        return "rate_daily"
    if "a.a." in u or "12m" in u or "yoy" in u or "annual" in u:
        return "rate_annual"
    if u.startswith("%") or "percentage point" in u or "bps" in u or "basis point" in u:
        return "pct_level"
    return "level"


def suggest_transform(unit: str) -> str:
    """Transformation that puts a series on a comparable footing ("auto")."""
    kind = unit_kind(unit)
    if kind in ("rate_monthly", "rate_daily"):
        return "accum_12m"
    if kind == "level":
        return "yoy_pct"
    return "none"


def unit_family(unit: str, method: str = "none") -> str:
    """Series in the same family can be subtracted/divided meaningfully."""
    if method == "zscore":
        return "zscore"
    if method == "rebased_100":
        return "rebased"
    if method in ("yoy_pct", "accum_12m"):
        return "annual_pct"
    kind = unit_kind(unit)
    if kind == "rate_annual":
        return "annual_pct"
    if kind == "level":
        return f"level:{(unit or '').strip().lower()}"
    return kind


def transform_warning(unit: str, method: str, name: str = "") -> Optional[str]:
    """A warning when ``method`` does not fit a series with this unit, else None."""
    kind = unit_kind(unit)
    label = f"{name} " if name else ""
    if method == "accum_12m" and kind in ("rate_annual", "pct_level", "level"):
        return (f"{label}({unit}): 12-month compounding is meant for monthly/daily % rates "
                "(e.g. monthly inflation); the result is not meaningful for this unit.")
    if method == "yoy_pct" and kind in ("rate_monthly", "rate_daily", "rate_annual", "pct_level"):
        return (f"{label}({unit}): the YoY % change of a percentage is rarely meaningful; "
                "use 12-month compounded for monthly % rates or keep annual rates as levels.")
    return None


def _native(df: pd.DataFrame, col: str) -> pd.Series:
    """Observations of ``col`` indexed by date (NaN rows of an outer-merged frame removed)."""
    s = pd.Series(pd.to_numeric(df[col], errors="coerce").to_numpy(), index=pd.to_datetime(df["date"]))
    s = s.dropna()
    return s[~s.index.duplicated(keep="last")].sort_index()


def _back_onto(df: pd.DataFrame, col: str, values: pd.Series) -> np.ndarray:
    """Place per-date results back on ``df`` rows that had an observation of ``col``."""
    dates = pd.to_datetime(df["date"])
    # explicit copy: with pandas copy-on-write (pandas >= 3) to_numpy() may be a read-only view
    out = np.array(values.reindex(dates).to_numpy(dtype=float), dtype=float, copy=True)
    out[pd.to_numeric(df[col], errors="coerce").isna().to_numpy()] = np.nan
    return out


def yoy_pct_series(s: pd.Series) -> pd.Series:
    """
    % change versus the value one calendar year earlier:
    ``(x_t - x_base) / |x_base| * 100`` where ``x_base`` is the last observation
    on or before ``t - 1 year`` (within 92 days of it). Works for any frequency.
    """
    s = s.dropna().sort_index()
    out = np.full(len(s), np.nan)
    if len(s) == 0:
        return pd.Series(out, index=s.index)
    dates = s.index.values
    vals = s.to_numpy(dtype=float)
    targets = (s.index - pd.DateOffset(years=1)).values
    pos = np.searchsorted(dates, targets, side="right") - 1
    has = pos >= 0
    safe = np.clip(pos, 0, None)
    base = vals[safe]
    fresh = (targets - dates[safe]) <= YOY_BASE_TOLERANCE.to_timedelta64()
    ok = has & fresh & (base != 0)
    out[ok] = (vals[ok] - base[ok]) / np.abs(base[ok]) * 100.0
    return pd.Series(out, index=s.index)


def accum_12m_series(s: pd.Series) -> pd.Series:
    """
    Compounded % over the trailing 12 months for a series of % rates:
    ``(prod(1 + x_i/100) - 1) * 100`` over observations in ``(t - 1 year, t]``.
    Requires the series to start within 31 days after ``t - 1 year``. For monthly data this equals
    ``InflationEngine.rolling_12m_cumulative``; for daily % rates (e.g. CDI
    daily) it gives the 12-month accumulated return.
    """
    s = s.dropna().sort_index()
    out = np.full(len(s), np.nan)
    if len(s) == 0:
        return pd.Series(out, index=s.index)
    dates = s.index.values
    x = s.to_numpy(dtype=float) / 100.0
    with np.errstate(invalid="ignore", divide="ignore"):
        logs = np.where(x > -1.0, np.log1p(np.where(x > -1.0, x, 0.0)), np.nan)
    bad = np.concatenate([[0], np.cumsum(np.isnan(logs))])
    cum = np.concatenate([[0.0], np.cumsum(np.nan_to_num(logs))])
    targets = (s.index - pd.DateOffset(years=1)).values
    lo = np.searchsorted(dates, targets, side="right")  # first observation inside the window
    idx = np.arange(len(s))
    # the series must start no later than one month into the window (full 12 months covered)
    covered = dates[0] <= targets + ACCUM_START_TOLERANCE.to_timedelta64()
    ok = covered & (bad[idx + 1] - bad[lo] == 0)
    out[ok] = np.expm1(cum[idx[ok] + 1] - cum[lo[ok]]) * 100.0
    return pd.Series(out, index=s.index)


def rebased_100_series(s: pd.Series) -> pd.Series:
    """``100 * x / x_first`` (first non-zero observation)."""
    s = s.dropna().sort_index()
    nz = s[s != 0]
    if len(nz) == 0:
        return s * np.nan
    return s / nz.iloc[0] * 100.0


def zscore_series(s: pd.Series, window: Optional[int] = None) -> pd.Series:
    """``(x - mean) / std`` over the whole series, or over a rolling ``window`` of observations."""
    s = s.dropna().sort_index()
    if window:
        mean = s.rolling(window=window, min_periods=max(2, window // 3)).mean()
        std = s.rolling(window=window, min_periods=max(2, window // 3)).std()
        return (s - mean) / std.replace(0, np.nan)
    if len(s) < 2 or s.std() == 0:
        return s * np.nan
    return (s - s.mean()) / s.std()


_SERIES_TRANSFORMS = {
    "rebased_100": rebased_100_series,
    "zscore": zscore_series,
    "yoy_pct": yoy_pct_series,
    "accum_12m": accum_12m_series,
}


class RollingEngine:
    """Computes rolling statistics, momentum, volatility, z-scores, and pairwise differences."""

    @staticmethod
    def rolling_stats(
        df: pd.DataFrame | pl.DataFrame,
        columns: Optional[List[str]] = None,
        window: int = 21,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """
        Compute rolling mean, rolling std, rolling z-score, and rolling change for specified columns.
        """
        if isinstance(df, pl.DataFrame):
            df_pd = df.to_pandas()
        else:
            df_pd = df.copy()

        target_cols = columns or [c for c in df_pd.columns if c != "date" and pd.api.types.is_numeric_dtype(df_pd[c])]
        min_p = max(2, window // 3)

        for col in target_cols:
            if col not in df_pd.columns:
                continue
            s = pd.to_numeric(df_pd[col], errors="coerce")
            r_mean = s.rolling(window=window, min_periods=min_p).mean()
            r_std = s.rolling(window=window, min_periods=min_p).std()
            df_pd[f"{col}_SMA_{window}"] = r_mean
            df_pd[f"{col}_STD_{window}"] = r_std
            df_pd[f"{col}_ZSCORE_{window}"] = (s - r_mean) / (r_std.replace(0, np.nan))
            df_pd[f"{col}_DIFF_{window}"] = s.diff(window)

        if as_polars:
            return pl.from_pandas(df_pd)
        return df_pd

    @staticmethod
    def compute_difference(
        df: pd.DataFrame | pl.DataFrame,
        series_a: str,
        series_b: str,
        output_col: Optional[str] = None,
        rolling_window: int = 21,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """
        Compute exact difference between two series (series_a - series_b) and its rolling mean.
        """
        if isinstance(df, pl.DataFrame):
            df_pd = df.to_pandas()
        else:
            df_pd = df.copy()

        if series_a not in df_pd.columns or series_b not in df_pd.columns:
            raise KeyError(f"Both '{series_a}' and '{series_b}' must be present in DataFrame columns.")

        col_name = output_col or f"DIFF_{series_a}_MINUS_{series_b}"
        a_num = pd.to_numeric(df_pd[series_a], errors="coerce")
        b_num = pd.to_numeric(df_pd[series_b], errors="coerce")

        diff_s = a_num - b_num
        df_pd[col_name] = diff_s
        df_pd[f"{col_name}_SMA_{rolling_window}"] = diff_s.rolling(
            window=rolling_window, min_periods=max(1, rolling_window // 3)
        ).mean()

        if as_polars:
            return pl.from_pandas(df_pd)
        return df_pd

    # ------------------------------------------------------------------
    # Comparability transformations (date-aware; NaN rows of outer-merged
    # frames are skipped so each column uses its own observations)
    # ------------------------------------------------------------------
    @staticmethod
    def _add_transformed(df, method, columns, suffix, as_polars, **kwargs):
        df_pd = df.to_pandas() if isinstance(df, pl.DataFrame) else df.copy()
        if "date" not in df_pd.columns:
            raise KeyError("DataFrame must contain a 'date' column.")
        target_cols = columns or [c for c in df_pd.columns if c != "date" and pd.api.types.is_numeric_dtype(df_pd[c])]
        fn = _SERIES_TRANSFORMS[method]
        for col in target_cols:
            if col not in df_pd.columns:
                continue
            result = fn(_native(df_pd, col), **kwargs)
            df_pd[f"{col}{suffix}"] = _back_onto(df_pd, col, result)
        if as_polars:
            return pl.from_pandas(df_pd)
        return df_pd

    @staticmethod
    def rebased_100(
        df: pd.DataFrame | pl.DataFrame,
        columns: Optional[List[str]] = None,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Add ``<col>_REBASED_100``: each series divided by its first value, times 100."""
        return RollingEngine._add_transformed(df, "rebased_100", columns, "_REBASED_100", as_polars)

    @staticmethod
    def zscore(
        df: pd.DataFrame | pl.DataFrame,
        columns: Optional[List[str]] = None,
        window: Optional[int] = None,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """
        Add ``<col>_ZSCORE``: standard deviations from the full-sample mean
        (or ``<col>_ZSCORE_<window>`` for a rolling window of observations).
        """
        suffix = f"_ZSCORE_{window}" if window else "_ZSCORE"
        return RollingEngine._add_transformed(df, "zscore", columns, suffix, as_polars, window=window)

    @staticmethod
    def yoy_pct(
        df: pd.DataFrame | pl.DataFrame,
        columns: Optional[List[str]] = None,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Add ``<col>_YOY_PCT``: % change versus one calendar year earlier (any frequency)."""
        return RollingEngine._add_transformed(df, "yoy_pct", columns, "_YOY_PCT", as_polars)

    @staticmethod
    def accum_12m(
        df: pd.DataFrame | pl.DataFrame,
        columns: Optional[List[str]] = None,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Add ``<col>_ACCUM_12M``: trailing 12-month compounded % of a % rate series."""
        return RollingEngine._add_transformed(df, "accum_12m", columns, "_ACCUM_12M", as_polars)

    @staticmethod
    def apply_transform(
        df: pd.DataFrame | pl.DataFrame,
        method: str,
        columns: Optional[List[str]] = None,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Replace the values of ``columns`` by ``method`` (one of ``TRANSFORMS``)."""
        if method not in TRANSFORMS:
            raise ValueError(f"Unknown transform '{method}'. Use one of: {', '.join(TRANSFORMS)}.")
        df_pd = df.to_pandas() if isinstance(df, pl.DataFrame) else df.copy()
        if method != "none":
            target_cols = columns or [c for c in df_pd.columns if c != "date" and pd.api.types.is_numeric_dtype(df_pd[c])]
            for col in target_cols:
                if col in df_pd.columns:
                    df_pd[col] = _back_onto(df_pd, col, _SERIES_TRANSFORMS[method](_native(df_pd, col)))
        if as_polars:
            return pl.from_pandas(df_pd)
        return df_pd
