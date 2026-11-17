"""
Command-Line Interface (CLI) for macro_library.
"""

import argparse
import pandas as pd
from macro_library.data.catalog import DataCatalog
from macro_library.data.engine import DataEngine
from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer
from macro_library.indicators.rolling import RollingEngine


def main():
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
    fetch_p = subparsers.add_parser("fetch", help="Fetch up to 3 series and compute rolling indicators")
    fetch_p.add_argument("indicators", type=str, help="Comma-separated indicator IDs (e.g. SELIC_OVER,CDI)")
    fetch_p.add_argument("--start", type=str, default="2023-01-01")
    fetch_p.add_argument("--end", type=str, default=None)
    fetch_p.add_argument("--window", type=int, default=21)
    fetch_p.add_argument("--rows", type=int, default=10)

    # gui
    gui_p = subparsers.add_parser("gui", help="Start the local HTML+JS Web GUI")
    gui_p.add_argument("--host", type=str, default="127.0.0.1")
    gui_p.add_argument("--port", type=int, default=5050)

    args = parser.parse_args()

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
        return

    if args.command == "fetch":
        keys = [k.strip().upper() for k in args.indicators.split(",") if k.strip()][:3]
        engine = DataEngine()
        harmonizer = TimeSeriesHarmonizer()
        df_raw = engine.fetch_multiple(keys, start_date=args.start, end_date=args.end)
        df = harmonizer.align_to_daily(df_raw, apply_publication_lags=False, ffill=True)
        df = RollingEngine.rolling_stats(df, columns=keys, window=args.window)
        if len(keys) >= 2:
            df = RollingEngine.compute_difference(df, keys[0], keys[1], rolling_window=args.window)
        print(df.tail(args.rows).to_string(index=False))
        return

    if args.command == "gui":
        from macro_library.web.server import create_app
        app = create_app()
        print(f"Starting Macro Library GUI at http://{args.host}:{args.port} ...")
        app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
