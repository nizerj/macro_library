"""
Configuration settings for macro_library.
"""

from pathlib import Path
import os

# Default cache directory (uses existing conjunctural cache if present, or ~/.cache/macro_library)
_conjunctural_cache = Path.home() / ".cache" / "conjunctural"
_default_dir = _conjunctural_cache if _conjunctural_cache.exists() else Path.home() / ".cache" / "macro_library"
DEFAULT_CACHE_DIR = Path(os.environ.get("MACRO_LIB_CACHE_DIR", _default_dir))

# Cached series requested "up to today" are refreshed after this many hours
CACHE_MAX_AGE_HOURS = float(os.environ.get("MACRO_LIB_CACHE_MAX_AGE_HOURS", "12"))

# Network settings
REQUEST_TIMEOUT = int(os.environ.get("MACRO_LIB_TIMEOUT", "20"))
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 MacroLibrary/0.1"
)

# Brazilian convention
ANNUAL_BUSINESS_DAYS = 252


def get_cache_dir() -> Path:
    DEFAULT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return DEFAULT_CACHE_DIR
