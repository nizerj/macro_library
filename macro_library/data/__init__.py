"""
Data ingestion layer for macro_library (National & International Macroeconomic Series).
"""

from macro_library.data.catalog import (
    Indicator,
    INDICATORS,
    DataCatalog,
    Frequency,
    Domain,
    Category,
    ProviderType,
    IndicatorMeta,
)
from macro_library.data.cache import CacheManager
from macro_library.data.bcb import BCBProvider
from macro_library.data.ipea import IpeaProvider
from macro_library.data.b3 import B3DIProvider, STANDARD_VERTICES_DU
from macro_library.data.fred import FREDProvider
from macro_library.data.yahoo import YahooProvider
from macro_library.data.engine import DataEngine

__all__ = [
    "Indicator",
    "INDICATORS",
    "DataCatalog",
    "Frequency",
    "Domain",
    "Category",
    "ProviderType",
    "IndicatorMeta",
    "CacheManager",
    "BCBProvider",
    "IpeaProvider",
    "B3DIProvider",
    "STANDARD_VERTICES_DU",
    "FREDProvider",
    "YahooProvider",
    "DataEngine",
]
