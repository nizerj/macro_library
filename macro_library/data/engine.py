"""
Unified Macro Data Engine for Brazilian National & International Time-Series Ingestion.
"""

from typing import Optional, List, Dict, Union
import datetime
import pandas as pd
import polars as pl
from macro_library.data.catalog import (
    INDICATORS,
    Indicator,
    IndicatorMeta,
    ProviderType,
    Domain,
    Category,
    DataCatalog,
)
from macro_library.data.cache import CacheManager
from macro_library.data.bcb import BCBProvider
from macro_library.data.ipea import IpeaProvider
from macro_library.data.b3 import B3DIProvider
from macro_library.data.fred import FREDProvider
from macro_library.data.yahoo import YahooProvider


class DataEngine:
    """Unified client to fetch and combine macroeconomic and financial indicators across all providers."""

    def __init__(self, cache_manager: Optional[CacheManager] = None):
        self.cache = cache_manager or CacheManager()
        self.bcb = BCBProvider(cache_manager=self.cache)
        self.ipea = IpeaProvider(cache_manager=self.cache)
        self.b3 = B3DIProvider(cache_manager=self.cache)
        self.fred = FREDProvider(cache_manager=self.cache)
        self.yahoo = YahooProvider(cache_manager=self.cache)

    def fetch_indicator(
        self,
        indicator: str | Indicator,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        use_cache: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Fetch a single indicator by canonical name or enum across national and international providers."""
        key = indicator.value if isinstance(indicator, Indicator) else str(indicator).upper()

        if key in INDICATORS:
            meta = INDICATORS[key]
            provider = meta.provider
        else:
            # Attempt to infer provider from string format
            if key.isdigit():
                provider = ProviderType.BCB
            elif key.startswith("^") or "=" in key:
                provider = ProviderType.YAHOO
            else:
                provider = ProviderType.FRED

        if provider == ProviderType.BCB:
            return self.bcb.fetch_series(key, start_date=start_date, end_date=end_date, use_cache=use_cache, as_polars=as_polars)
        elif provider == ProviderType.IPEA:
            return self.ipea.fetch_series(key, start_date=start_date, end_date=end_date, use_cache=use_cache, as_polars=as_polars)
        elif provider == ProviderType.FRED:
            return self.fred.fetch_series(key, start_date=start_date, end_date=end_date, use_cache=use_cache, as_polars=as_polars)
        elif provider == ProviderType.YAHOO:
            return self.yahoo.fetch_series(key, start_date=start_date, end_date=end_date, use_cache=use_cache, as_polars=as_polars)
        elif provider == ProviderType.B3:
            # For DI_FUTURES in a scalar time-series context, return 1-Year DI vertex or raise if curve requested
            dt_start = pd.to_datetime(start_date or "2023-01-01")
            dt_end = pd.to_datetime(end_date or datetime.date.today())
            from macro_library.timeseries.calendar import BrazilCalendar
            b_days = BrazilCalendar.get_business_day_range(dt_start, dt_end)
            # Sample weekly or daily if short range to avoid slow API calls
            sample_days = b_days if len(b_days) <= 30 else b_days[::5]
            df_v = self.b3.fetch_vertices_history(list(sample_days), vertices={"DI_FUTURES": 252}, use_cache=use_cache, as_polars=False)
            if len(df_v) > 0 and "DI_FUTURES" in df_v.columns:
                df_v["DI_FUTURES"] = df_v["DI_FUTURES"] * 100.0  # Convert decimal to % a.a.
            if as_polars:
                return pl.from_pandas(df_v)
            return df_v
        else:
            raise NotImplementedError(f"Provider {provider} not supported.")

    def fetch_multiple(
        self,
        indicators: List[str | Indicator],
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        use_cache: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Fetch multiple indicators and merge into a single DataFrame indexed by date."""
        dfs: List[pd.DataFrame] = []

        for item in indicators:
            key = item.value if isinstance(item, Indicator) else str(item).upper()

            try:
                df_i = self.fetch_indicator(
                    key,
                    start_date=start_date,
                    end_date=end_date,
                    use_cache=use_cache,
                    as_polars=False,
                )
                if df_i is not None and len(df_i) > 0:
                    dfs.append(df_i)
            except Exception as e:
                print(f"Warning: Failed to fetch {key}: {e}")
                continue

        if not dfs:
            result = pd.DataFrame(columns=["date"])
        else:
            result = dfs[0]
            for df_next in dfs[1:]:
                result = pd.merge(result, df_next, on="date", how="outer")
            result = result.sort_values("date").reset_index(drop=True)

        if as_polars:
            return pl.from_pandas(result)
        return result

    def fetch_all_core(
        self,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        use_cache: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Fetch the original 10 foundational Brazilian indicators."""
        core_keys = [
            "SELIC_OVER",
            "CDI",
            "IPCA",
            "IPCA_15",
            "IGP_M",
            "IBC_BR",
            "USD_BRL",
            "CURRENT_ACCOUNT",
            "EMBI_BRASIL",
        ]
        return self.fetch_multiple(core_keys, start_date=start_date, end_date=end_date, use_cache=use_cache, as_polars=as_polars)

    def fetch_all_national(
        self,
        category: Optional[Category | str] = None,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        use_cache: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Fetch all Brazilian national macroeconomic series (optionally filtered by category)."""
        national_metas = DataCatalog.list_national()
        if category:
            cat_str = category.value if isinstance(category, Category) else str(category)
            national_metas = [m for m in national_metas if m.category.value.lower() == cat_str.lower()]

        keys = [m.id for m in national_metas if m.id != "DI_FUTURES"]
        return self.fetch_multiple(keys, start_date=start_date, end_date=end_date, use_cache=use_cache, as_polars=as_polars)

    def fetch_all_international(
        self,
        category: Optional[Category | str] = None,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        use_cache: bool = True,
        as_polars: bool = False,
    ) -> pd.DataFrame | pl.DataFrame:
        """Fetch all global/international macroeconomic series (optionally filtered by category)."""
        intl_metas = DataCatalog.list_international()
        if category:
            cat_str = category.value if isinstance(category, Category) else str(category)
            intl_metas = [m for m in intl_metas if m.category.value.lower() == cat_str.lower()]

        keys = [m.id for m in intl_metas]
        return self.fetch_multiple(keys, start_date=start_date, end_date=end_date, use_cache=use_cache, as_polars=as_polars)
