"""
Lightweight Flask server for Macro Library HTML+JS GUI.
Allows selecting up to 3 time-series, filtering by category/search,
selecting a date range, computing rolling indicators, and comparing
two series juxtaposed along with their difference (A minus B).
"""

from pathlib import Path
import numpy as np
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory
from macro_library.data.catalog import DataCatalog, INDICATORS, Category
from macro_library.data.engine import DataEngine
from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer
from macro_library.indicators.rolling import RollingEngine

STATIC_DIR = Path(__file__).parent / "static"

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
engine = DataEngine()
harmonizer = TimeSeriesHarmonizer()


@app.route("/")
def index():
    return send_from_directory(str(STATIC_DIR), "index.html")


@app.route("/api/catalog", methods=["GET"])
def get_catalog():
    """Return all 124 indicators with categories for easy filtering and search."""
    domain_filter = request.args.get("domain")
    category_filter = request.args.get("category")
    search_q = request.args.get("search")

    if search_q:
        items = DataCatalog.search(search_q)
    else:
        items = DataCatalog.list_all()

    if domain_filter and domain_filter.lower() != "all":
        items = [m for m in items if m.domain.value.lower() == domain_filter.lower()]
    if category_filter and category_filter.lower() != "all":
        items = [m for m in items if m.category.value.lower() == category_filter.lower()]

    categories = [c.value for c in Category]
    result = [
        {
            "id": m.id,
            "name": m.name,
            "domain": m.domain.value,
            "category": m.category.value,
            "frequency": m.frequency.value,
            "source_entity": m.source_entity,
            "primary_metric": m.primary_metric,
            "code": m.code,
            "provider": m.provider.value,
            "description": m.description,
        }
        for m in items
    ]
    return jsonify({
        "total": len(result),
        "categories": categories,
        "indicators": result,
    })


@app.route("/api/series", methods=["GET"])
def get_series():
    """
    Fetch up to 3 temporal series, align to daily timeline, compute rolling indicators,
    and optionally compute the difference between two chosen series (diff_a minus diff_b).
    """
    indicators_param = request.args.get("indicators", "")
    start_date = request.args.get("start")
    end_date = request.args.get("end")
    rolling_window = int(request.args.get("window", "21"))
    diff_a = request.args.get("diff_a", "").strip().upper()
    diff_b = request.args.get("diff_b", "").strip().upper()

    if not indicators_param:
        return jsonify({"error": "Please select at least 1 series."}), 400

    keys = []
    for k in indicators_param.split(","):
        k_clean = k.strip().upper()
        if k_clean and k_clean not in keys:
            keys.append(k_clean)

    # Enforce maximum of 3 series
    keys = keys[:3]
    if not keys:
        return jsonify({"error": "No valid series identifiers provided."}), 400

    df_raw = engine.fetch_multiple(keys, start_date=start_date, end_date=end_date)
    if df_raw.empty or "date" not in df_raw.columns:
        return jsonify({
            "dates": [],
            "series": {},
            "rolling_mean": {},
            "stats": {},
            "comparison": None,
        })

    df = harmonizer.align_to_daily(df_raw, apply_publication_lags=False, ffill=True)
    if start_date:
        df = df[df["date"] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df["date"] <= pd.to_datetime(end_date)]
    df = df.sort_values("date").reset_index(drop=True)

    # Compute rolling statistics
    df_rolled = RollingEngine.rolling_stats(df, columns=keys, window=rolling_window)

    dates = df_rolled["date"].dt.strftime("%Y-%m-%d").tolist()
    series_out = {}
    rolling_mean_out = {}
    stats_out = {}

    for k in keys:
        if k in df_rolled.columns:
            s = pd.to_numeric(df_rolled[k], errors="coerce")
            sma_col = f"{k}_SMA_{rolling_window}"
            s_sma = pd.to_numeric(df_rolled[sma_col], errors="coerce") if sma_col in df_rolled.columns else s

            series_out[k] = [round(float(v), 6) if pd.notna(v) else None for v in s]
            rolling_mean_out[k] = [round(float(v), 6) if pd.notna(v) else None for v in s_sma]

            valid = s.dropna()
            if len(valid) > 0:
                first_v = float(valid.iloc[0])
                last_v = float(valid.iloc[-1])
                meta = INDICATORS.get(k)
                stats_out[k] = {
                    "id": k,
                    "name": meta.name if meta else k,
                    "category": meta.category.value if meta else "",
                    "unit": meta.primary_metric if meta else "",
                    "source": meta.source_entity if meta else "",
                    "latest": round(last_v, 4),
                    "first": round(first_v, 4),
                    "change": round(last_v - first_v, 4),
                    "min": round(float(valid.min()), 4),
                    "max": round(float(valid.max()), 4),
                    "mean": round(float(valid.mean()), 4),
                    "std": round(float(valid.std()), 4) if len(valid) > 1 else 0.0,
                    "count": int(len(valid)),
                }

    # Determine comparison pair (two juxtaposed series and their difference A - B)
    comparison = None
    avail_keys = [k for k in keys if k in df_rolled.columns]
    if len(avail_keys) >= 2:
        pair_a = diff_a if diff_a in avail_keys else avail_keys[0]
        pair_b = diff_b if (diff_b in avail_keys and diff_b != pair_a) else (
            avail_keys[1] if avail_keys[0] == pair_a else avail_keys[0]
        )
        df_diff = RollingEngine.compute_difference(
            df_rolled, pair_a, pair_b, output_col="PAIR_DIFF", rolling_window=rolling_window
        )
        diff_s = pd.to_numeric(df_diff["PAIR_DIFF"], errors="coerce")
        diff_sma = pd.to_numeric(df_diff[f"PAIR_DIFF_SMA_{rolling_window}"], errors="coerce")
        valid_diff = diff_s.dropna()

        meta_a = INDICATORS.get(pair_a)
        meta_b = INDICATORS.get(pair_b)
        comparison = {
            "series_a": pair_a,
            "series_b": pair_b,
            "name_a": meta_a.name if meta_a else pair_a,
            "name_b": meta_b.name if meta_b else pair_b,
            "label": f"{pair_a} minus {pair_b}",
            "difference": [round(float(v), 6) if pd.notna(v) else None for v in diff_s],
            "difference_rolling": [round(float(v), 6) if pd.notna(v) else None for v in diff_sma],
            "stats": {
                "latest": round(float(valid_diff.iloc[-1]), 4) if len(valid_diff) > 0 else None,
                "mean": round(float(valid_diff.mean()), 4) if len(valid_diff) > 0 else None,
                "min": round(float(valid_diff.min()), 4) if len(valid_diff) > 0 else None,
                "max": round(float(valid_diff.max()), 4) if len(valid_diff) > 0 else None,
            },
        }

    return jsonify({
        "selected": keys,
        "rolling_window": rolling_window,
        "dates": dates,
        "series": series_out,
        "rolling_mean": rolling_mean_out,
        "stats": stats_out,
        "comparison": comparison,
    })


def create_app() -> Flask:
    return app


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=True)
