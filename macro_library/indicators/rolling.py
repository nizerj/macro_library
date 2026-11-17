"""
General Rolling Indicators & Series Comparison Engine.
Supports both Pandas and Polars DataFrames.
"""

from typing import Optional, List, Union
import numpy as np
import pandas as pd
import polars as pl
from macro_library.config import ANNUAL_BUSINESS_DAYS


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
