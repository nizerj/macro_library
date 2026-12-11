"""
Yahoo Finance Time-Series Data Provider for Global Markets & Commodities.
"""

from typing import Optional
import datetime
import warnings
import pandas as pd
import polars as pl
from macro_library.data.cache import CacheManager

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class YahooProvider:
    """Ingests international market tickers, commodity futures, and global FX from Yahoo Finance."""

    DEFAULT_START = "2000-01-01"

    def __init__(self, cache_manager: Optional[CacheManager] = None):
        self.cache = cache_manager or CacheManager()

    def fetch_series(
        self,
        ticker_or_indicator: str,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        use_cache: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """
        Fetch close price series for a global ticker.
        """
        from macro_library.data.catalog import INDICATORS

        key = str(ticker_or_indicator).upper()
        if key in INDICATORS:
            ticker = INDICATORS[key].code
            col_name = INDICATORS[key].id
        else:
            ticker = ticker_or_indicator
            col_name = ticker_or_indicator

        clean_key = ticker.replace("^", "").replace("=", "_").replace("-", "_").lower()
        cache_key = f"yahoo_{clean_key}"

        if use_cache:
            cached = self.cache.get(
                cache_key, start_date=start_date, end_date=end_date, as_polars=as_polars, check_coverage=True
            )
            if cached is not None and len(cached) > 0:
                return cached

        try:
            df = self._download(ticker, col_name, start_date, end_date)
        except Exception as exc:
            if not use_cache:
                raise
            return self.cache.stale_fallback(
                cache_key, start_date, end_date, as_polars, exc, f"Yahoo Finance ticker {ticker}"
            )

        if use_cache and len(df) > 0:
            self.cache.put(cache_key, df, covers=(start_date or self.DEFAULT_START, end_date))

        if start_date:
            df = df[df["date"] >= pd.to_datetime(start_date)]
        if end_date:
            df = df[df["date"] <= pd.to_datetime(end_date)]

        if as_polars:
            return pl.from_pandas(df)
        return df

    def _download(self, ticker: str, col_name: str, start_date, end_date) -> pd.DataFrame:
        """Network download (no cache)."""
        if not HAS_YFINANCE:
            raise ImportError("yfinance is required for YahooProvider. Install via `pip install yfinance`.")

        # Download with warnings suppressed
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            # If start_date is not given, default to 2000-01-01
            s_date = str(start_date) if start_date else self.DEFAULT_START
            e_date = str(end_date) if end_date else None
            df_raw = yf.download(ticker, start=s_date, end=e_date, progress=False, auto_adjust=False)

        if df_raw.empty:
            df = pd.DataFrame(columns=["date", col_name])
        else:
            # Handle MultiIndex or single index columns
            if isinstance(df_raw.columns, pd.MultiIndex):
                if "Close" in df_raw.columns.get_level_values(0):
                    series = df_raw["Close"].iloc[:, 0]
                else:
                    series = df_raw.iloc[:, 0]
            else:
                series = df_raw["Close"] if "Close" in df_raw.columns else df_raw.iloc[:, 0]

            df = series.reset_index()
            # Check date column name
            date_col = df.columns[0]
            df = df.rename(columns={date_col: "date", df.columns[1]: col_name})
            df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
            df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
        return df
