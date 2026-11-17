"""
macro_library - Lightweight Local Macroeconomic & Market Time-Series Library.

Ingests 124 Brazilian and Global macroeconomic series (via BCB SGS, Ipeadata, B3,
FRED, and Yahoo Finance) using Pandas and Polars, computes rolling indicators and
spread differences, and provides a clean HTML/JS GUI.
"""

from macro_library.data.catalog import (
    Indicator,
    INDICATORS,
    DataCatalog,
    Domain,
    Category,
    Frequency,
    ProviderType,
)
from macro_library.data.bcb import BCBProvider
from macro_library.data.ipea import IpeaProvider
from macro_library.data.b3 import B3DIProvider
from macro_library.data.fred import FREDProvider
from macro_library.data.yahoo import YahooProvider
from macro_library.data.engine import DataEngine
from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer
from macro_library.indicators.inflation import InflationEngine
from macro_library.indicators.interest_rate import InterestRateEngine
from macro_library.indicators.yield_curve import YieldCurveEngine
from macro_library.indicators.activity import ActivityEngine
from macro_library.indicators.technical import TechnicalEngine
from macro_library.indicators.rolling import RollingEngine

__version__ = "0.1.0"
__all__ = [
    "Indicator",
    "INDICATORS",
    "DataCatalog",
    "Domain",
    "Category",
    "Frequency",
    "ProviderType",
    "BCBProvider",
    "IpeaProvider",
    "B3DIProvider",
    "FREDProvider",
    "YahooProvider",
    "DataEngine",
    "TimeSeriesHarmonizer",
    "InflationEngine",
    "InterestRateEngine",
    "YieldCurveEngine",
    "ActivityEngine",
    "TechnicalEngine",
    "RollingEngine",
]
