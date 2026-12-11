"""
Command-Line Interface (CLI) for macro_library.

    macro-lib catalog            list / search the catalog
    macro-lib fetch A,B          fetch up to 3 series, print aligned data + spread,
                                 and save them into ./data_backlog_python
    macro-lib backlog            download every series into ./data_backlog_python (+ .zip)
    macro-lib gui                start the web GUI
    macro-lib selftest           offline self-test on synthetic data
    macro-lib build-web          regenerate the GUI's macrolib_bundle.js
    macro-lib vendor-web         save Chart.js / PapaParse for offline GUI use

Add ``--demo`` to fetch / backlog / gui to use built-in synthetic data (no internet).
"""

import argparse
import pandas as pd
from macro_library.data.catalog import DataCatalog
from macro_library.data.engine import DataEngine
from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer
from macro_library.indicators.rolling import RollingEngine, TRANSFORM_CHOICES

DEMO_NOTE = "[DEMO] Using built-in synthetic data (not real!): no internet needed."


def _engine(demo: bool):
    if demo:
        from macro_library.demo import DemoEngine
        print(DEMO_NOTE)
        return DemoEngine()
    return DataEngine()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="macro-lib",
        description="Macro Library - Local Macroeconomic Time-Series Ingestion & Rolling Indicators",
    )
    subparsers = parser.add_subparsers(dest="command", help="Subcommands")

    # catalog
    cat_p = subparsers.add_parser("catalog", help="List or search the 124 macroeconomic series")
    cat_p.add_argument("--domain", choices=["national", "international", "all"], default="all")
    cat_p.add_argument("--category", type=str, default=None)
    cat_p.add_argument("--search", type=str, default=None)

    # fetch
    fetch_p = subparsers.add_parser(
        "fetch",
        help="Fetch up to 3 series, print them aligned (+ rolling stats and A-B spread) "
             "and save them into ./data_backlog_python",
    )
    fetch_p.add_argument("indicators", type=str, help="Comma-separated indicator IDs (e.g. SELIC_OVER,CDI)")
    fetch_p.add_argument("--start", type=str, default="2023-01-01")
    fetch_p.add_argument("--end", type=str, default=None)
    fetch_p.add_argument("--window", type=int, default=21)
    fetch_p.add_argument("--rows", type=int, default=10)
    fetch_p.add_argument(
        "--transform", type=str, default="none",
        help=f"One of {', '.join(TRANSFORM_CHOICES)} for all series, or per series "
             "(e.g. IPCA:accum_12m,SELIC_OVER:none). 'auto' makes units comparable.",
    )
    fetch_p.add_argument("--no-lags", action="store_true",
                         help="Do not move monthly/quarterly series to their publication dates")
    fetch_p.add_argument("--no-backlog", action="store_true", help="Do not save into data_backlog_python")
    fetch_p.add_argument("--all-columns", action="store_true",
                         help="Print every rolling-statistics column (default: date, series and spread)")
    fetch_p.add_argument("--demo", action="store_true", help="Use built-in synthetic data (no internet)")

    # gui
    gui_p = subparsers.add_parser("gui", help="Start the local HTML+JS Web GUI (MacroSeries Studio)")
    gui_p.add_argument("--host", type=str, default="127.0.0.1")
    gui_p.add_argument("--port", type=int, default=5050,
                       help="Preferred port; the next 9 ports are tried if it is busy")
    gui_p.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")
    gui_p.add_argument("--demo", action="store_true", help="Serve built-in synthetic data (no internet)")
    gui_p.add_argument("--keep-running", action="store_true",
                       help="Do not stop the server when the last GUI tab is closed (stop with Ctrl+C)")

    # backlog
    bl_p = subparsers.add_parser(
        "backlog",
        help="Download every catalog series into ./data_backlog_python and pack it as "
             "data_backlog_python.zip (for offline use in the GUI)",
    )
    bl_p.add_argument("--start", type=str, default="2001-01-01", help="First date (default 2001-01-01)")
    bl_p.add_argument("--end", type=str, default=None, help="Last date (default: today)")
    bl_p.add_argument("--format", choices=["zip", "tar.gz", "dir"], default="zip",
                      help="Archive to create next to the folder ('dir' = folder only)")
    bl_p.add_argument("--out", type=str, default=None,
                      help="Folder that will contain data_backlog_python (default: current folder)")
    bl_p.add_argument("--ids", type=str, default=None, help="Comma-separated subset of indicator IDs")
    bl_p.add_argument("--demo", action="store_true", help="Use built-in synthetic data (no internet)")

    # selftest
    st_p = subparsers.add_parser("selftest", help="Run the offline self-test (synthetic data, no internet)")
    st_p.add_argument("--keep", action="store_true", help="Keep the temporary folder with the test outputs")

    # build-web
    subparsers.add_parser(
        "build-web",
        help="Regenerate web/static/macrolib_bundle.js (needed for the GUI's file:// and in-browser Python modes)",
    )

    # vendor-web
    vendor_p = subparsers.add_parser(
        "vendor-web",
        help="Save Chart.js / PapaParse next to the GUI so it works without internet",
    )
    vendor_p.add_argument("--force", action="store_true", help="Download again even if present")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.command in (None, "catalog"):
        dom = None if getattr(args, "domain", "all") == "all" else args.domain.capitalize()
        cat = getattr(args, "category", None)
        q = getattr(args, "search", None)
        if q:
            items = DataCatalog.search(q)
            df = pd.DataFrame([
                {
                    "ID": m.id,
                    "Name": m.name,
                    "Domain": m.domain.value,
                    "Category": m.category.value,
                    "Code": m.code,
                    "Provider": m.provider.value,
                }
                for m in items
            ])
        else:
            df = DataCatalog.to_dataframe(domain=dom, category=cat)
        print(f"\n=== MACRO LIBRARY CATALOG ({len(df)} series) ===")
        if len(df) > 0:
            print(df.to_string(index=False))
        else:
            print("No matching series found.")
        return 0

    if args.command == "fetch":
        return _cmd_fetch(args)
    if args.command == "backlog":
        return _cmd_backlog(args)
    if args.command == "selftest":
        from macro_library.selftest import main as selftest_main
        return selftest_main(keep=args.keep)

    if args.command == "gui":
        from macro_library.web.server import create_app
        port = _find_free_port(args.host, args.port)
        if port is None:
            print(f"[ERROR] No free port between {args.port} and {args.port + 9}.")
            raise SystemExit(1)
        url = f"http://{args.host}:{port}"
        app = create_app(_engine(args.demo))
        _vendor_in_background()
        print(f"Starting Macro Library GUI at {url} ... (Ctrl+C to stop)")
        if not args.keep_running:
            print("The server stops by itself when you close the GUI's browser tab.")
        if not args.no_browser:
            import threading
            import webbrowser
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()
        from macro_library.web.lifecycle import run_gui_server
        run_gui_server(app, args.host, port, auto_exit=not args.keep_running)
        return 0

    if args.command == "build-web":
        from macro_library.web.bundle import write_bundle
        path = write_bundle()
        print(f"Wrote {path}")
        return 0

    if args.command == "vendor-web":
        from macro_library.web.vendor import VENDOR_DIR, download_vendor
        for name, status in download_vendor(force=args.force).items():
            print(f"  {name}: {status}")
        print(f"Vendor directory: {VENDOR_DIR}")
        return 0
    return 0


def _cmd_fetch(args) -> int:
    from macro_library.backlog import default_python_backlog_dir, update_backlog_dir
    from macro_library.web.api import ApiError, build_series_frame, parse_date, resolve_transforms

    keys = [k.strip().upper() for k in args.indicators.split(",") if k.strip()][:3]
    if not keys:
        print("[ERROR] Give at least one indicator ID, e.g. macro-lib fetch SELIC_OVER,CDI")
        return 2
    try:
        methods = resolve_transforms(args.transform, keys)
        start_ts, end_ts = parse_date(args.start), parse_date(args.end)
    except ApiError as e:
        print(f"[ERROR] {e.message}")
        return 2

    engine = _engine(args.demo)
    df_raw, df, avail = build_series_frame(
        engine, TimeSeriesHarmonizer(), keys, start_ts, end_ts, methods, use_lags=not args.no_lags
    )
    if df is None:
        print("No data could be downloaded for: " + ", ".join(keys))
    else:
        df = RollingEngine.rolling_stats(df, columns=avail, window=args.window)
        spread_cols = []
        if len(avail) >= 2:
            spread = f"{avail[0]}_MINUS_{avail[1]}"
            df = RollingEngine.compute_difference(df, avail[0], avail[1], output_col=spread, rolling_window=args.window)
            spread_cols = [spread, f"{spread}_SMA_{args.window}"]
        shown = df if args.all_columns else df[["date"] + avail + [f"{k}_SMA_{args.window}" for k in avail] + spread_cols]
        transformed = {k: m for k, m in methods.items() if m != "none"}
        if transformed:
            print("Transformations: " + ", ".join(f"{k}={m}" for k, m in transformed.items()))
        if not args.no_lags:
            print("Monthly/quarterly series are shown from their publication dates (use --no-lags to disable).")
        print(shown.tail(args.rows).to_string(index=False))

    if not args.no_backlog:
        data = {}
        if df_raw is not None and "date" in df_raw.columns:
            data = {k: df_raw[["date", k]].dropna() for k in keys if k in df_raw.columns}
        failed = {k: {"id": k, "status": "error", "error": "download failed"} for k in keys if k not in data}
        target = default_python_backlog_dir(demo=args.demo)
        update_backlog_dir(target, data, entries=failed, generator="macro-lib fetch",
                           start=args.start, end=args.end)
        print(f"\nSaved {len(data)} series (raw observations) into {target.resolve()}")
    return 0 if df is not None else 1


def _cmd_backlog(args) -> int:
    from pathlib import Path
    from macro_library.backlog import (
        DEMO_SUFFIX, PYTHON_BACKLOG_DIRNAME, default_python_backlog_dir, pack_backlog_dir, run_backlog,
        update_backlog_dir,
    )

    engine = _engine(args.demo)
    ids = [i.strip() for i in args.ids.split(",") if i.strip()] if args.ids else None

    def _progress(n, total, sid, entry):
        detail = f"{entry['count']} obs" if entry["status"] == "ok" else (entry.get("error") or entry["status"])
        print(f"[{n:>3}/{total}] {sid:<28} {entry['status']:<6} {detail}", flush=True)

    manifest, data = run_backlog(engine, start=args.start, end=args.end, ids=ids, progress=_progress,
                                 generator="macro-lib backlog")
    if args.out:
        target = Path(args.out) / (PYTHON_BACKLOG_DIRNAME + (DEMO_SUFFIX if args.demo else ""))
    else:
        target = default_python_backlog_dir(demo=args.demo)
    entries = {e["id"]: e for e in manifest["series"]}
    merged = update_backlog_dir(target, data, entries=entries, generator="macro-lib backlog",
                                start=args.start, end=args.end)
    ok = sum(1 for e in manifest["series"] if e["status"] == "ok")
    print(f"\nDownloaded {ok}/{len(manifest['series'])} series this run.")
    total_ok = sum(1 for e in merged["series"] if e.get("status") == "ok")
    print(f"Backlog folder: {target.resolve()} ({total_ok} series with data)")
    if args.format != "dir":
        archive = pack_backlog_dir(target, args.format)
        print(f"Archive for the GUI ('Import backlog'): {archive.resolve()}")
    return 0


def _vendor_in_background():
    """Best effort: cache Chart.js / PapaParse locally the first time the GUI runs online."""
    from macro_library.web.vendor import download_vendor, missing_vendor_files
    if not missing_vendor_files():
        return
    import threading
    threading.Thread(target=lambda: download_vendor(), daemon=True).start()


def _find_free_port(host: str, start_port: int, attempts: int = 10):
    """First bindable port in [start_port, start_port + attempts)."""
    import socket
    for port in range(start_port, start_port + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    return None


if __name__ == "__main__":
    raise SystemExit(main())
