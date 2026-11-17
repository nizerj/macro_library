"""
Tests for the 124-series catalog, providers, rolling indicators, and simple HTML+JS web GUI.
"""

import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import polars as pl
import pytest

from macro_library.data.catalog import DataCatalog, INDICATORS, Indicator, Domain, Category
from macro_library.data.cache import CacheManager
from macro_library.indicators.inflation import InflationEngine
from macro_library.indicators.interest_rate import InterestRateEngine
from macro_library.indicators.rolling import RollingEngine
from macro_library.web.server import create_app


def test_complete_124_series_catalog():
    assert len(INDICATORS) == 124
    nat = DataCatalog.list_national()
    intl = DataCatalog.list_international()
    assert len(nat) == 73
    assert len(intl) == 51

    # Verify category counts match specification
    assert len(DataCatalog.list_by_category(Category.MONETARY_POLICY)) == 15
    assert len(DataCatalog.list_by_category(Category.INFLATION_PRICES)) == 16
    assert len(DataCatalog.list_by_category(Category.ECONOMIC_ACTIVITY)) == 14
    assert len(DataCatalog.list_by_category(Category.LABOR_MARKET)) == 6
    assert len(DataCatalog.list_by_category(Category.FISCAL_DEBT)) == 5
    assert len(DataCatalog.list_by_category(Category.CREDIT_BANKING)) == 7
    assert len(DataCatalog.list_by_category(Category.EXTERNAL_SECTOR)) == 10

    assert len(DataCatalog.list_by_category(Category.GLOBAL_RATES)) == 12
    assert len(DataCatalog.list_by_category(Category.GLOBAL_INFLATION)) == 6
    assert len(DataCatalog.list_by_category(Category.GLOBAL_ACTIVITY)) == 10
    assert len(DataCatalog.list_by_category(Category.GLOBAL_RISK_FX)) == 13
    assert len(DataCatalog.list_by_category(Category.COMMODITIES)) == 10


def test_pandas_and_polars_rolling_and_difference():
    dates = pd.date_range("2024-01-01", periods=30, freq="B")
    df = pd.DataFrame({
        "date": dates,
        "SELIC_OVER": np.linspace(13.75, 11.25, 30),
        "CDI": np.linspace(13.65, 11.15, 30),
    })

    # Rolling stats in Pandas
    rolled_pd = RollingEngine.rolling_stats(df, columns=["SELIC_OVER", "CDI"], window=5)
    assert "SELIC_OVER_SMA_5" in rolled_pd.columns
    assert "CDI_ZSCORE_5" in rolled_pd.columns

    # Rolling stats in Polars
    rolled_pl = RollingEngine.rolling_stats(pl.from_pandas(df), columns=["SELIC_OVER"], window=5, as_polars=True)
    assert isinstance(rolled_pl, pl.DataFrame)
    assert "SELIC_OVER_SMA_5" in rolled_pl.columns

    # Difference (A minus B)
    diff_df = RollingEngine.compute_difference(df, "SELIC_OVER", "CDI", output_col="SPREAD", rolling_window=5)
    assert "SPREAD" in diff_df.columns
    assert pytest.approx(diff_df["SPREAD"].iloc[-1], 1e-6) == 0.10


def test_inflation_and_interest_indicators():
    df = pd.DataFrame({
        "IPCA": [0.5] * 15,
        "SELIC_OVER": [12.0] * 15,
        "CDI": [11.9] * 15,
    })
    df_inf = InflationEngine.compute_all(df)
    assert "IPCA_12M" in df_inf.columns
    df_rates = InterestRateEngine.compute_all(df_inf)
    assert "REAL_SELIC_EX_POST" in df_rates.columns
    assert "SELIC_CDI_SPREAD_BPS" in df_rates.columns


def test_web_gui_endpoints():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as client:
        # Index HTML
        res_html = client.get("/")
        assert res_html.status_code == 200
        assert b"Macro Library" in res_html.data
        assert b"Series A minus Series B" in res_html.data

        # Catalog API
        res_cat = client.get("/api/catalog")
        assert res_cat.status_code == 200
        cat_json = res_cat.get_json()
        assert cat_json["total"] == 124
        assert len(cat_json["indicators"]) == 124

        # Series & Difference API (using cached SELIC_OVER, CDI, USD_BRL)
        res_ser = client.get(
            "/api/series?indicators=SELIC_OVER,CDI,USD_BRL&start=2024-01-01&end=2024-03-01&window=5&diff_a=SELIC_OVER&diff_b=CDI"
        )
        assert res_ser.status_code == 200
        ser_json = res_ser.get_json()
        assert len(ser_json["selected"]) == 3
        assert "comparison" in ser_json
        if ser_json["comparison"] is not None:
            assert ser_json["comparison"]["series_a"] == "SELIC_OVER"
            assert ser_json["comparison"]["series_b"] == "CDI"
            assert "difference" in ser_json["comparison"]
