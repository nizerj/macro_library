"""
Local copies of the GUI's JavaScript libraries (Chart.js, PapaParse).

``index.html`` loads ``static/vendor/*.js`` first and falls back to the CDN,
so once these files exist the GUI works on machines without internet.
If neither is reachable, the GUI uses its built-in simplified chart / CSV
parser (``static/fallbacks.js``).

Download once, on a machine with internet::

    macro-lib vendor-web
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, Optional

STATIC_DIR = Path(__file__).resolve().parent / "static"
VENDOR_DIR = STATIC_DIR / "vendor"

# Must match the CDN fallbacks in static/index.html
VENDOR_FILES: Dict[str, str] = {
    "chart.umd.min.js": "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js",
    "papaparse.min.js": "https://cdnjs.cloudflare.com/ajax/libs/PapaParse/5.4.1/papaparse.min.js",
}


def _http_get(url: str) -> bytes:
    import requests
    from macro_library.config import DEFAULT_USER_AGENT, REQUEST_TIMEOUT

    resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": DEFAULT_USER_AGENT})
    resp.raise_for_status()
    return resp.content


def missing_vendor_files(vendor_dir: Path = VENDOR_DIR) -> list:
    return [name for name in VENDOR_FILES if not (vendor_dir / name).is_file()]


def download_vendor(
    force: bool = False,
    vendor_dir: Path = VENDOR_DIR,
    fetch: Optional[Callable[[str], bytes]] = None,
) -> Dict[str, str]:
    """Download missing (or all, with ``force``) vendor files. Returns ``{file: status}``."""
    fetch = fetch or _http_get
    vendor_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for name, url in VENDOR_FILES.items():
        target = vendor_dir / name
        if target.is_file() and not force:
            result[name] = "present"
            continue
        try:
            payload = fetch(url)
            if len(payload) < 1000 or b"<html" in payload[:200].lower():
                raise ValueError("unexpected response (not a JavaScript file)")
            tmp = target.with_suffix(".part")
            tmp.write_bytes(payload)
            tmp.replace(target)
            result[name] = "downloaded"
        except Exception as e:
            result[name] = f"failed: {e}"
    return result
