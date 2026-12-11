"""
Mixed-Frequency Time-Series Harmonizer and Lookahead Bias Prevention.
"""

from typing import Optional, List, Dict
import numpy as np
import pandas as pd
import polars as pl
from macro_library.timeseries.calendar import BrazilCalendar
from macro_library.timeseries.returns import annual_to_daily_rate
from macro_library.timeseries.publication import PUBLICATION_LAG_BD, frequency_code, to_publication_dates


class TimeSeriesHarmonizer:
    """
    Harmonizes daily and monthly macroeconomic/financial series into aligned,
    leakage-free datasets for indicators and backtesting.
    """

    # Publication lags (in business days) to prevent lookahead bias
    DEFAULT_LAGS = {
        "IPCA": 10,       # Published around 10th-12th of following month
        "IPCA_15": 15,    # Published mid-month
        "IGP_M": 1,       # Published around end of month or 1st day of next month
        "IBC_BR": 35,     # Published ~5 weeks after reference month
        "CURRENT_ACCOUNT": 25,  # Published late in subsequent month
    }

    def __init__(self, publication_lags: Optional[Dict[str, int]] = None):
        self.lags = publication_lags or self.DEFAULT_LAGS

    def align_to_daily(
        self,
        df: pd.DataFrame | pl.DataFrame,
        apply_publication_lags: bool = True,
        business_days_only: bool = True,
        ffill: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """
        Harmonize mixed daily and monthly series onto a continuous daily business day index.

        With ``apply_publication_lags`` (default), monthly/quarterly catalog series
        are placed on the date they become known — end of the reference period
        plus a publication lag — instead of the start of the period, so no value
        is used before it was published. Lags (``publication_lags`` or the
        defaults) count business days after the period end for those series;
        other columns listed in the lag map are shifted by that many rows.
        """
        if isinstance(df, pl.DataFrame):
            df_pd = df.to_pandas()
        else:
            df_pd = df.copy()

        if "date" not in df_pd.columns:
            raise KeyError("DataFrame must contain a 'date' column.")

        df_pd["date"] = pd.to_datetime(df_pd["date"])
        df_pd = df_pd.sort_values("date").drop_duplicates(subset=["date"])

        # Catalog monthly/quarterly series: move each observation to its publication
        # date (end of reference period + lag), see timeseries/publication.py.
        published = {}
        if apply_publication_lags:
            for col in [c for c in df_pd.columns if c != "date" and frequency_code(c)]:
                lag = self.lags.get(col, PUBLICATION_LAG_BD.get(col, 0))
                pub = to_publication_dates(df_pd, col, lag_bd=lag)
                # an (estimated) publication date after today: the value is not known yet
                published[col] = pub[pub["date"] <= pd.Timestamp.today().normalize()]
            df_pd = df_pd.drop(columns=list(published))

        all_dates = [df_pd["date"]] + [p["date"] for p in published.values()]
        min_date = min(d.min() for d in all_dates if len(d))
        max_date = max(d.max() for d in all_dates if len(d))

        if business_days_only:
            grid = BrazilCalendar.get_business_day_range(min_date, max_date)
        else:
            grid = pd.date_range(min_date, max_date, freq="D")

        base_df = pd.DataFrame({"date": grid})
        merged = pd.merge(base_df, df_pd, on="date", how="left")

        grid_values = pd.DatetimeIndex(grid).values
        for col, pub in published.items():
            # publication dates falling on a holiday count from the next grid day
            pos = np.searchsorted(grid_values, pub["date"].values, side="left")
            keep = pos < len(grid_values)
            snapped = pd.DataFrame({"date": grid_values[pos[keep]], col: pub[col].to_numpy()[keep]})
            snapped = snapped.drop_duplicates(subset="date", keep="last")
            merged = merged.merge(snapped, on="date", how="left")

        # Other columns with a lag: shift the sparse observation by 'lag' business-day rows
        if apply_publication_lags:
            for col, lag in self.lags.items():
                if col in merged.columns and col not in published:
                    merged[col] = merged[col].shift(lag)

        if ffill:
            merged = merged.ffill()

        if as_polars:
            return pl.from_pandas(merged)
        return merged

    def align_to_monthly(
        self,
        df: pd.DataFrame | pl.DataFrame,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """
        Harmonize mixed series to monthly frequency (month-end observations).
        Daily rates/prices are sampled at month-end; monthly inflation rates are preserved.
        """
        if isinstance(df, pl.DataFrame):
            df_pd = df.to_pandas()
        else:
            df_pd = df.copy()

        df_pd["date"] = pd.to_datetime(df_pd["date"])
        df_pd = df_pd.sort_values("date").set_index("date")

        # Resample month-end taking last available observation
        monthly_df = df_pd.resample("ME").last().reset_index()

        if as_polars:
            return pl.from_pandas(monthly_df)
        return monthly_df
