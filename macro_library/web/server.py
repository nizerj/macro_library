"""
Flask server for the Macro Library web GUI (MacroSeries Studio).

Serves the static GUI (``static/``) and a JSON API backed by the library:

* ``/api/status``    backend health, provider availability, cache size
* ``/api/catalog``   the 124-indicator catalog (search / domain / category filters)
* ``/api/indicator`` raw observations of one catalog indicator (via ``DataEngine``)
* ``/api/sgs``       any BCB SGS code (via ``BCBProvider``; long ranges are chunked)
* ``/api/fetch_url`` CORS-free proxy for remote CSV links
* ``/api/series``    up to 3 series aligned daily + rolling mean + A-B spread, with
                     optional transformation and publication-date alignment
* ``/api/views``     saved combinations (GET the list, POST the whole list)
* ``/api/included_backlog``  the project's data_backlog.zip, if present
* ``/api/heartbeat``, ``/api/goodbye``  open GUI tabs (server stops when the last closes)

The same payloads are produced in the browser by the Pyodide runtime; both go
through ``macro_library.web.api`` so they cannot drift apart.
"""

from pathlib import Path
from typing import Optional

import datetime
import os

import requests
from flask import Flask, Response, jsonify, request, send_file, send_from_directory

from macro_library.config import DEFAULT_USER_AGENT, REQUEST_TIMEOUT
from macro_library.data.engine import DataEngine
from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer
from macro_library.web import api
from macro_library.web.bundle import BUNDLE_FILENAME, build_bundle
from macro_library.web.views import default_views_file, load_views, save_views

STATIC_DIR = Path(__file__).parent / "static"
# The project folder (the one with README.md / data_backlog.zip) when running from source
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def default_included_backlog() -> Path:
    return Path(os.environ.get("MACRO_LIB_INCLUDED_BACKLOG", PROJECT_ROOT / "data_backlog.zip"))


def create_app(
    engine: Optional[DataEngine] = None,
    views_file: Optional[Path] = None,
    included_backlog: Optional[Path] = None,
) -> Flask:
    """
    Build the GUI app. ``engine`` defaults to a ``DataEngine`` with the on-disk
    cache; ``views_file`` / ``included_backlog`` default to
    ``macrolib_saved_views.json`` (current folder) / the project's data_backlog.zip.
    """
    engine = engine if engine is not None else DataEngine()
    views_path = Path(views_file) if views_file else default_views_file()
    backlog_path = Path(included_backlog) if included_backlog else default_included_backlog()
    harmonizer = TimeSeriesHarmonizer()

    # static_url_path="" serves static/ at the site root, so index.html can use
    # relative links that work both over HTTP and when opened from disk (file://).
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")
    app.config["MACROLIB_ENGINE"] = engine

    def _error(message: str, status: int):
        return jsonify({"error": message}), status

    @app.after_request
    def _cors(resp):
        # Lets the GUI reach this server even when index.html is opened from disk.
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Access-Control-Max-Age"] = "600"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return resp

    @app.route("/")
    def index():
        return send_from_directory(str(STATIC_DIR), "index.html")

    @app.route(f"/{BUNDLE_FILENAME}")
    def bundle_js():
        # Always current with the installed library (the on-disk copy is for file:// use).
        return Response(build_bundle(), mimetype="text/javascript")

    @app.route("/api/status", methods=["GET"])
    def get_status():
        payload = api.status_payload(engine, runtime="server")
        payload["included_backlog"] = _included_backlog_info()
        payload["auto_exit"] = app.config.get("MACROLIB_WATCHDOG") is not None
        payload["views_file"] = str(views_path.resolve())
        return jsonify(payload)

    # ---- open GUI tabs (the server stops when the last one closes, see lifecycle.py)
    @app.route("/api/heartbeat", methods=["GET", "POST"])
    def heartbeat():
        watchdog = app.config.get("MACROLIB_WATCHDOG")
        open_tabs = watchdog.heartbeat(request.args.get("client", "anonymous")) if watchdog else None
        return jsonify({"ok": True, "auto_exit": watchdog is not None, "open_tabs": open_tabs})

    @app.route("/api/goodbye", methods=["GET", "POST"])
    def goodbye():
        watchdog = app.config.get("MACROLIB_WATCHDOG")
        open_tabs = watchdog.goodbye(request.args.get("client", "anonymous")) if watchdog else None
        return jsonify({"ok": True, "open_tabs": open_tabs})

    # ---- saved combinations
    @app.route("/api/views", methods=["GET"])
    def get_views():
        return jsonify({"views": load_views(views_path), "file": str(views_path.resolve())})

    @app.route("/api/views", methods=["POST"])
    def post_views():
        body = request.get_json(silent=True) or {}
        try:
            path = save_views(body.get("views"), views_path)
        except (ValueError, OSError) as e:
            return _error(f"Could not save the combinations: {e}", 400)
        return jsonify({"ok": True, "count": len(body.get("views") or []), "file": str(path.resolve())})

    # ---- the data_backlog.zip shipped in the project folder
    def _included_backlog_info():
        if not backlog_path.is_file():
            return None
        st = backlog_path.stat()
        return {
            "file": backlog_path.name,
            "size": st.st_size,
            "modified": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d"),
        }

    @app.route("/api/included_backlog", methods=["GET"])
    def included_backlog():
        if not backlog_path.is_file():
            return _error("No data_backlog.zip in the project folder.", 404)
        return send_file(backlog_path, mimetype="application/zip", as_attachment=False, download_name=backlog_path.name)

    @app.route("/api/catalog", methods=["GET"])
    def get_catalog():
        """All 124 indicators with categories for filtering and search."""
        return jsonify(api.catalog_payload(
            request.args.get("search"), request.args.get("domain"), request.args.get("category")
        ))

    @app.route("/api/indicator", methods=["GET"])
    def get_indicator():
        try:
            return jsonify(api.indicator_payload(
                engine, request.args.get("id"), request.args.get("start"), request.args.get("end")
            ))
        except api.ApiError as e:
            return _error(e.message, e.status)

    @app.route("/api/sgs", methods=["GET"])
    def get_sgs():
        try:
            return jsonify(api.sgs_payload(
                engine, request.args.get("code"), request.args.get("start"), request.args.get("end")
            ))
        except api.ApiError as e:
            return _error(e.message, e.status)

    @app.route("/api/fetch_url", methods=["GET"])
    def fetch_url():
        """Fetch a remote CSV/text on behalf of the browser (avoids CORS blocks)."""
        target = (request.args.get("url") or "").strip()
        if not target.startswith(("http://", "https://")):
            return _error("Invalid or missing URL.", 400)
        try:
            resp = requests.get(target, timeout=REQUEST_TIMEOUT, headers={"User-Agent": DEFAULT_USER_AGENT})
            resp.raise_for_status()
        except requests.RequestException as e:
            return _error(f"Could not download the URL: {e}", 502)
        resp.encoding = resp.encoding or "utf-8"
        return Response(resp.text, mimetype="text/plain")

    @app.route("/api/series", methods=["GET"])
    def get_series():
        """
        Up to 3 series aligned daily, rolling means, stats and the A minus B spread.
        Optional ``transform`` (none | rebased_100 | zscore | yoy_pct | accum_12m)
        and ``lags`` (publication-date alignment, default on). See api.series_payload.
        """
        a = request.args
        try:
            return jsonify(api.series_payload(
                engine, harmonizer, a.get("indicators", ""), a.get("start"), a.get("end"),
                a.get("window", "21"), a.get("diff_a", ""), a.get("diff_b", ""),
                a.get("transform", "none"), a.get("lags"),
            ))
        except api.ApiError as e:
            return _error(e.message, e.status)

    return app


# Module-level app kept for backward compatibility (`from macro_library.web import app`).
app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=True)
