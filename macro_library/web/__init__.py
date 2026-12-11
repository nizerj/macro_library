"""
Web GUI backend for macro_library.

``create_app`` / ``app`` are resolved lazily so that ``macro_library.web.api``
can be imported where Flask is unavailable (the in-browser Pyodide runtime).
"""

__all__ = ["create_app", "app"]


def __getattr__(name):
    if name in __all__:
        from macro_library.web import server

        return getattr(server, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
