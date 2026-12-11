"""
Bootstrap that runs macro_library *inside the browser* (Pyodide / WebAssembly).

This file is executed by the GUI (static/app.js) as a plain script — it is not
imported as a module — once the library sources shipped in
``static/macrolib_bundle.js`` have been written to Pyodide's virtual
filesystem and put on ``sys.path``. It lets the GUI use the library without a
local server having been started in a terminal.

What it does:

1. Installs minimal stand-ins for ``polars`` and ``requests`` *only if* they
   are not importable (neither ships with a plain Pyodide + pandas runtime).
   The library imports them at module level; the browser code paths here only
   use pandas, and all HTTP goes through ``BrowserSession`` below.
2. Builds a ``DataEngine`` whose providers talk HTTP through the browser
   (synchronous XMLHttpRequest, therefore subject to the remote server's CORS
   policy) and whose cache lives in memory for the session.
3. Exposes ``macrolib_handle(path, params_json) -> str`` — the same routes as
   the Flask server (see ``macro_library.web.api.dispatch``), JSON in/out.

Limitations (by design of the browser sandbox): FRED does not send CORS
headers, so browsers refuse to let a page read it; Yahoo Finance (yfinance) and
B3 (pyield) cannot run in the browser. Ipeadata works only if it allows
cross-origin requests. The full feature set needs ``macro-lib gui`` (or an
imported data backlog, for offline use).
"""

import datetime
import importlib.util
import json
import sys
import types
from urllib.parse import urlencode


# ---------------------------------------------------------------------------
# 1. Stand-ins for packages missing from the browser runtime
# ---------------------------------------------------------------------------
def _module_missing(name):
    if name in sys.modules:
        return sys.modules[name] is None
    try:
        return importlib.util.find_spec(name) is None
    except (ImportError, ValueError):
        return True


def _install_polars_stub():
    pl = types.ModuleType("polars")
    pl.__doc__ = "Stand-in installed by macro_library's browser runtime (polars is unavailable in Pyodide)."

    def _unavailable(*_args, **_kwargs):
        raise ImportError("polars is not available in the browser runtime; use pandas (as_polars=False).")

    class DataFrame:  # only used for isinstance checks / annotations
        def __init__(self, *args, **kwargs):
            _unavailable()

    class Series:
        def __init__(self, *args, **kwargs):
            _unavailable()

    pl.DataFrame = DataFrame
    pl.Series = Series
    pl.from_pandas = _unavailable
    pl.col = _unavailable
    sys.modules["polars"] = pl


def _install_requests_stub():
    rq = types.ModuleType("requests")
    rq.__doc__ = "Stand-in installed by macro_library's browser runtime; HTTP goes through BrowserSession."

    class RequestException(IOError):
        pass

    class ConnectionError(RequestException):  # noqa: A001 - mirrors requests' name
        pass

    class Timeout(RequestException):
        pass

    class Session:
        def __init__(self):
            self.headers = {}

        def get(self, url, params=None, timeout=None, **_kwargs):
            return BrowserSession().get(url, params=params, timeout=timeout)

    rq.RequestException = RequestException
    rq.ConnectionError = ConnectionError
    rq.Timeout = Timeout
    rq.Session = Session
    sys.modules["requests"] = rq


if _module_missing("polars"):
    _install_polars_stub()
if _module_missing("requests"):
    _install_requests_stub()

import pandas as pd  # noqa: E402
import requests  # noqa: E402  (real package or the stand-in above)

from macro_library.config import CACHE_MAX_AGE_HOURS  # noqa: E402
from macro_library.data.cache import CacheManager  # noqa: E402
from macro_library.data.engine import DataEngine  # noqa: E402
from macro_library.web import api as macrolib_api  # noqa: E402


# ---------------------------------------------------------------------------
# 2. Browser HTTP + in-memory cache
# ---------------------------------------------------------------------------
class BrowserResponse:
    """The subset of ``requests.Response`` used by the providers."""

    def __init__(self, status_code, text, url):
        self.status_code = int(status_code)
        self.text = text or ""
        self.url = url

    def json(self):
        return json.loads(self.text) if self.text.strip() else None


class BrowserSession:
    """
    ``requests.Session``-compatible GET over the browser's synchronous
    XMLHttpRequest. No custom headers are sent so requests stay CORS-"simple"
    (browsers forbid User-Agent overrides and would preflight other headers).
    """

    def __init__(self):
        self.headers = {}

    def get(self, url, params=None, timeout=None, **_kwargs):
        if params:
            url = f"{url}{'&' if '?' in url else '?'}{urlencode(params)}"
        try:
            from js import XMLHttpRequest  # provided by Pyodide

            xhr = XMLHttpRequest.new()
            xhr.open("GET", url, False)  # synchronous: providers are synchronous code
            xhr.send()
            status, text = xhr.status, xhr.responseText
        except Exception as e:  # JsException: network failure or CORS rejection
            raise requests.ConnectionError(
                f"The browser blocked or could not reach {url.split('?')[0]} "
                f"(network unavailable or the server does not allow CORS): {e}"
            )
        if int(status) == 0:
            raise requests.ConnectionError(f"No response from {url.split('?')[0]} (possibly blocked by CORS).")
        return BrowserResponse(status, text, url)


class MemoryCacheManager(CacheManager):
    """
    Session-scoped cache (no parquet/pyarrow in the browser). Same coverage /
    freshness / stale-fallback logic as the disk cache; only storage differs.
    """

    def __init__(self, max_age_hours=None):
        self.cache_dir = None
        hours = CACHE_MAX_AGE_HOURS if max_age_hours is None else max_age_hours
        self.max_age = datetime.timedelta(hours=float(hours))
        self._frames = {}
        self._metas = {}

    def entry_count(self):
        return len(self._frames)

    def _read_frame(self, key):
        df = self._frames.get(key)
        return None if df is None else df.copy()

    def _write_frame(self, key, df):
        self._frames[key] = df.copy()

    def _read_meta(self, key):
        meta = self._metas.get(key)
        return dict(meta) if meta else None

    def _write_meta(self, key, meta):
        if meta is None:
            self._metas.pop(key, None)
        else:
            self._metas[key] = dict(meta)

    def _delete(self, key):
        self._frames.pop(key, None)
        self._metas.pop(key, None)

    def clear(self, key=None):
        if key:
            self._delete(key)
        else:
            self._frames.clear()
            self._metas.clear()


# What can work from inside a browser tab (see module docstring).
BROWSER_PROVIDERS = {"bcb": True, "ipea": True, "fred": False, "yahoo": False, "b3": False}
BROWSER_PROVIDER_NOTES = {
    "fred": "FRED does not allow browsers to read its data directly (no CORS headers).",
    "yahoo": "Yahoo Finance (yfinance) cannot run inside a browser.",
    "b3": "B3 data (pyield) cannot be fetched inside a browser.",
}


def create_browser_engine():
    engine = DataEngine(cache_manager=MemoryCacheManager())
    for provider in (engine.bcb, engine.ipea, engine.fred):
        provider.session = BrowserSession()
    # Synchronous sleeps would freeze the page between BCB window requests.
    engine.bcb.chunk_pause = 0.0
    return engine


macrolib_engine = create_browser_engine()


# ---------------------------------------------------------------------------
# 3. Entry point called from JavaScript
# ---------------------------------------------------------------------------
def macrolib_handle(path, params_json="{}"):
    """JSON string in, JSON string out: ``{"status": int, "body": {...}}``."""
    try:
        params = json.loads(params_json) if params_json else {}
        result = macrolib_api.dispatch(
            macrolib_engine, str(path), params, runtime="pyodide",
            providers=BROWSER_PROVIDERS, provider_notes=BROWSER_PROVIDER_NOTES,
        )
        return json.dumps(result, ensure_ascii=False, allow_nan=False)
    except Exception as e:
        return json.dumps({"status": 500, "body": {"error": f"Error in the browser's Python: {e}"}})
