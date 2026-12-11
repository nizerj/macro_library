"""
Federal Reserve Economic Data (FRED) Time-Series Data Provider.
"""

from typing import Optional
import datetime
import io
import requests
import pandas as pd
import polars as pl
from macro_library.config import REQUEST_TIMEOUT, DEFAULT_USER_AGENT
from macro_library.data.cache import CacheManager


class FREDProvider:
    """Ingests international macroeconomic time-series from St. Louis Fed FRED."""

    BASE_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

    def __init__(self, cache_manager: Optional[CacheManager] = None, timeout: int = REQUEST_TIMEOUT):
        self.cache = cache_manager or CacheManager()
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "curl/8.18.0",
            "Accept": "*/*",
        })

    def fetch_series(
        self,
        series_id_or_indicator: str,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        use_cache: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """
        Fetch a series from FRED by series ID (e.g. 'FEDFUNDS', 'DGS10', 'CPIAUCSL') or catalog key.
        """
        from macro_library.data.catalog import INDICATORS

        key = str(series_id_or_indicator).upper()
        if key in INDICATORS:
            series_id = INDICATORS[key].code
            col_name = INDICATORS[key].id
        else:
            series_id = key
            col_name = key

        cache_key = f"fred_{series_id.lower()}"

        if use_cache:
            cached = self.cache.get(
                cache_key, start_date=start_date, end_date=end_date, as_polars=as_polars, check_coverage=True
            )
            if cached is not None and len(cached) > 0:
                return cached

        try:
            df = self._download(series_id, col_name)
        except Exception as exc:
            if not use_cache:
                raise
            return self.cache.stale_fallback(
                cache_key, start_date, end_date, as_polars, exc, f"FRED series {series_id}"
            )

        if use_cache and len(df) > 0:
            # fredgraph.csv always returns the full history
            self.cache.put(cache_key, df, covers=(None, None))

        if start_date:
            df = df[df["date"] >= pd.to_datetime(start_date)]
        if end_date:
            df = df[df["date"] <= pd.to_datetime(end_date)]

        if as_polars:
            return pl.from_pandas(df)
        return df

    def _download(self, series_id: str, col_name: str) -> pd.DataFrame:
        """Network download (no cache)."""
        url = self.BASE_URL.format(series_id=series_id)

        resp = None
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 200:
                    break
            except (requests.RequestException, TimeoutError):
                if attempt == 2:
                    raise

        if resp is None or resp.status_code != 200:
            status = resp.status_code if resp else "No Response"
            raise ConnectionError(f"Failed to fetch FRED series {series_id}: HTTP {status}")

        csv_text = resp.text
        if not csv_text or "observation_date" not in csv_text and "DATE" not in csv_text:
            df = pd.DataFrame(columns=["date", col_name])
        else:
            raw_df = pd.read_csv(io.StringIO(csv_text))
            date_col = raw_df.columns[0]
            val_col = raw_df.columns[1]

            raw_df["date"] = pd.to_datetime(raw_df[date_col], errors="coerce")
            raw_df[col_name] = pd.to_numeric(raw_df[val_col], errors="coerce")
            df = raw_df[["date", col_name]].dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
        return df
