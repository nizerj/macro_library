"""
Comparability transformations (RollingEngine + GUI parity), unit classification,
publication-date alignment (look-ahead prevention) and /api/series. Offline.
"""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from macro_library.data.cache import CacheManager
from macro_library.data.catalog import INDICATORS
from macro_library.indicators import rolling as R
from macro_library.indicators.inflation import InflationEngine
from macro_library.indicators.rolling import RollingEngine
from macro_library.timeseries.harmonizer import TimeSeriesHarmonizer
from macro_library.timeseries.publication import publication_dates, publication_lag_bd
from macro_library.web import api
from macro_library.web.server import create_app

STATIC_DIR = Path(__file__).resolve().parent.parent / "macro_library" / "web" / "static"


def _mixed_frame():
    daily = pd.DataFrame({"date": pd.date_range("2018-01-01", "2021-12-31", freq="B")})
    daily["IDX"] = 100 * 1.05 ** ((daily["date"] - daily["date"][0]).dt.days / 365.25)
    monthly = pd.DataFrame({"date": pd.date_range("2018-01-01", periods=48, freq="MS")})
    monthly["IPCA"] = 0.4 + np.random.default_rng(3).normal(0, 0.2, 48)
    return daily.merge(monthly, on="date", how="outer"), monthly


# ---------------------------------------------------------------------------
# RollingEngine transformations
# ---------------------------------------------------------------------------
def test_transformations_values():
    df, monthly = _mixed_frame()
    out = RollingEngine.rebased_100(df, ["IDX"])
    assert out["IDX_REBASED_100"].dropna().iloc[0] == pytest.approx(100.0)

    z = RollingEngine.zscore(df, ["IDX"])["IDX_ZSCORE"].dropna()
    assert z.mean() == pytest.approx(0.0, abs=1e-9) and z.std() == pytest.approx(1.0)
    assert "IDX_ZSCORE_21" in RollingEngine.zscore(df, ["IDX"], window=21).columns

    yoy = RollingEngine.yoy_pct(df, ["IDX"])["IDX_YOY_PCT"]
    assert yoy.dropna().iloc[-1] == pytest.approx(5.0, abs=0.05)
    assert yoy[df["date"] < "2018-12-31"].isna().all(), "no YoY before one year of history"

    acc = RollingEngine.accum_12m(df, ["IPCA"]).dropna(subset=["IPCA"])["IPCA_ACCUM_12M"].to_numpy()
    ref = InflationEngine.rolling_12m_cumulative(monthly["IPCA"]).to_numpy()
    assert np.isnan(acc[:11]).all() and np.allclose(acc[11:], ref[11:])


def test_transformations_keep_each_series_on_its_own_rows():
    df, _ = _mixed_frame()
    out = RollingEngine.yoy_pct(df, ["IPCA"])
    # IPCA rows only: the daily-only rows stay NaN (no forward-filled fake observations)
    assert out.loc[df["IPCA"].isna(), "IPCA_YOY_PCT"].isna().all()
    replaced = RollingEngine.apply_transform(df, "rebased_100", ["IDX"])
    assert replaced["IDX"].dropna().iloc[0] == pytest.approx(100.0)
    assert replaced["IPCA"].equals(df["IPCA"])
    with pytest.raises(ValueError):
        RollingEngine.apply_transform(df, "bogus", ["IDX"])


def test_transformations_polars_roundtrip():
    pl = pytest.importorskip("polars")
    df, _ = _mixed_frame()
    out = RollingEngine.yoy_pct(pl.from_pandas(df), ["IDX"], as_polars=True)
    assert isinstance(out, pl.DataFrame) and "IDX_YOY_PCT" in out.columns


def test_yoy_handles_leap_days_gaps_and_signs():
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 0.0, 5.0],
                  index=pd.to_datetime(["2019-02-28", "2020-02-28", "2020-02-29", "2021-02-28", "2022-02-28", "2023-02-28"]))
    out = R.yoy_pct_series(s)
    assert out["2020-02-28"] == pytest.approx(100.0)   # base: 2019-02-28
    assert out["2020-02-29"] == pytest.approx(200.0)   # Feb 29 - 1y = 2019-02-28 (value 1)
    assert out["2021-02-28"] == pytest.approx(100.0)   # base: 2020-02-28 (last obs on/before 2020-02-28)
    assert np.isnan(out["2023-02-28"])                  # base is 0
    neg = R.yoy_pct_series(pd.Series([-2.0, -1.0], index=pd.to_datetime(["2020-01-01", "2021-01-01"])))
    assert neg.iloc[-1] == pytest.approx(50.0)          # from -2 to -1 is a rise: divide by |base|


# ---------------------------------------------------------------------------
# Units
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("unit,kind,suggestion", [
    ("% monthly", "rate_monthly", "accum_12m"),
    ("% daily", "rate_daily", "accum_12m"),
    ("% a.a. (252 b.d.)", "rate_annual", "none"),
    ("% 12M", "rate_annual", "none"),
    ("%", "pct_level", "none"),
    ("% PIB", "pct_level", "none"),
    ("Percentage points", "pct_level", "none"),
    ("Index number", "level", "yoy_pct"),
    ("R$ (Millions)", "level", "yoy_pct"),
    ("", "unknown", "none"),
])
def test_unit_classification(unit, kind, suggestion):
    assert R.unit_kind(unit) == kind
    assert R.suggest_transform(unit) == suggestion


def test_unit_families_and_warnings():
    assert R.unit_family("% monthly", "accum_12m") == R.unit_family("% a.a.", "none") == "annual_pct"
    assert R.unit_family("% monthly", "none") != R.unit_family("% a.a.", "none")
    assert R.unit_family("Index number", "none") != R.unit_family("USD per barrel", "none")
    assert R.transform_warning("% a.a.", "accum_12m") and R.transform_warning("% monthly", "yoy_pct")
    assert R.transform_warning("% monthly", "accum_12m") is None
    assert R.transform_warning("Index number", "yoy_pct") is None


# ---------------------------------------------------------------------------
# Publication dates / harmonizer
# ---------------------------------------------------------------------------
def test_publication_dates_and_lags():
    assert publication_lag_bd("IPCA") == 10 and publication_lag_bd("SELIC_OVER") is None
    assert publication_lag_bd("US_CPI") == 0  # monthly, no specific lag: end of the month
    got = publication_dates(pd.to_datetime(["2024-01-01", "2024-03-01"]), "M", 10)
    assert [d.strftime("%Y-%m-%d") for d in got] == ["2024-02-14", "2024-04-15"]
    q = publication_dates(pd.to_datetime(["2024-01-01"]), "Q", 0)
    assert q[0] == pd.Timestamp("2024-04-01")  # Q1 ends Sun 2024-03-31 -> next business day


def test_harmonizer_never_uses_unpublished_values():
    ipca = pd.DataFrame({"date": pd.to_datetime(["2024-01-01", "2024-02-01"]), "IPCA": [0.42, 0.83]})
    selic = pd.DataFrame({"date": pd.date_range("2024-01-02", "2024-04-30", freq="B"), "SELIC_OVER": 11.0})
    both = selic.merge(ipca, on="date", how="outer")
    lagged = TimeSeriesHarmonizer().align_to_daily(both).set_index("date")
    assert np.isnan(lagged.loc["2024-02-09", "IPCA"])
    assert lagged.loc["2024-02-14", "IPCA"] == 0.42
    assert lagged.loc["2024-03-13", "IPCA"] == 0.42  # February ends Thu 29th (leap year):
    assert lagged.loc["2024-03-14", "IPCA"] == 0.83  # its value is known 10 business days later
    raw = TimeSeriesHarmonizer().align_to_daily(both, apply_publication_lags=False).set_index("date")
    assert raw.loc["2024-02-09", "IPCA"] == 0.83     # the look-ahead the default now prevents


def test_harmonizer_snaps_publication_on_holiday_to_next_business_day():
    igp = pd.DataFrame({"date": pd.to_datetime(["2025-03-01"]), "IGP_M": [1.0]})
    grid = pd.DataFrame({"date": pd.date_range("2025-03-03", "2025-05-30", freq="B"), "SELIC_OVER": 14.0})
    out = TimeSeriesHarmonizer(publication_lags={"IGP_M": 15}).align_to_daily(grid.merge(igp, on="date", how="outer"))
    assert out.dropna(subset=["IGP_M"])["date"].iloc[0] == pd.Timestamp("2025-04-22")  # Apr 21 is Tiradentes


# ---------------------------------------------------------------------------
# /api/series
# ---------------------------------------------------------------------------
class _Engine:
    def __init__(self):
        self.cache = CacheManager(tempfile.mkdtemp())
        self.requested_start = None

    def fetch_multiple(self, keys, start_date=None, end_date=None, **kwargs):
        self.requested_start = start_date
        s = pd.DataFrame({"date": pd.date_range("2019-01-01", "2024-12-31", freq="B"), "SELIC_OVER": 10.0})
        m = pd.DataFrame({"date": pd.date_range("2019-01-01", "2024-12-01", freq="MS"), "IPCA": 0.5})
        out = s.merge(m, on="date", how="outer")
        return out[["date"] + [k for k in keys if k in out.columns]]


def _series(client, query):
    res = client.get(f"/api/series?indicators=SELIC_OVER,IPCA&start=2023-01-01&end=2023-06-30{query}")
    return res.status_code, res.get_json()


def test_api_series_transforms_and_warnings():
    engine = _Engine()
    client = create_app(engine).test_client()

    code, raw = _series(client, "")
    assert code == 200 and raw["publication_lags"] is True and raw["transforms"] == {"SELIC_OVER": "none", "IPCA": "none"}
    assert any("not on the same scale" in w for w in raw["warnings"])

    code, auto = _series(client, "&transform=auto")
    assert auto["transforms"] == {"SELIC_OVER": "none", "IPCA": "accum_12m"} and auto["warnings"] == []
    assert engine.requested_start == "2021-12-01", "12-month compounding needs a year of extra history"
    expected_ipca_12m = (1.005 ** 12 - 1) * 100
    assert auto["comparison"]["stats"]["latest"] == pytest.approx(10.0 - expected_ipca_12m, abs=1e-3)
    assert auto["units"]["IPCA"] == "% 12m compounded"

    code, per = _series(client, "&transform=IPCA:accum_12m")
    assert per["transforms"] == auto["transforms"]

    code, bad = _series(client, "&transform=accum_12m")
    assert any("12-month compounding is meant for" in w for w in bad["warnings"])  # Selic is annual

    code, z = _series(client, "&transform=zscore&lags=0")
    assert z["publication_lags"] is False and z["units"]["SELIC_OVER"] == "Z-score"

    assert _series(client, "&transform=bogus")[0] == 400
    assert client.get("/api/series?indicators=&start=2023-01-01").status_code == 400


def test_api_series_drops_values_not_yet_published():
    today = pd.Timestamp.today().normalize()

    class Recent(_Engine):
        def fetch_multiple(self, keys, start_date=None, end_date=None, **kwargs):
            s = pd.DataFrame({"date": pd.date_range(today - pd.DateOffset(months=6), today, freq="B"), "SELIC_OVER": 10.0})
            m = pd.DataFrame({"date": pd.date_range(today - pd.DateOffset(months=6), today, freq="MS"), "IPCA": 0.5})
            return s.merge(m, on="date", how="outer")

    client = create_app(Recent()).test_client()
    body = client.get("/api/series?indicators=SELIC_OVER,IPCA").get_json()
    assert max(body["dates"]) <= today.strftime("%Y-%m-%d")


def test_resolve_transforms():
    assert api.resolve_transforms("auto", ["IPCA", "US_CPI", "SELIC_OVER"]) == {
        "IPCA": "accum_12m", "US_CPI": "yoy_pct", "SELIC_OVER": "none"}
    assert api.resolve_transforms("IPCA:zscore", ["IPCA", "CDI"]) == {"IPCA": "zscore", "CDI": "none"}
    with pytest.raises(api.ApiError):
        api.resolve_transforms("IPCA:nope", ["IPCA"])


def test_catalog_exposes_publication_lags():
    items = {i["id"]: i for i in api.catalog_payload()["indicators"]}
    assert items["IPCA"]["publication_lag_bd"] == 10
    assert items["SELIC_OVER"]["publication_lag_bd"] is None


# ---------------------------------------------------------------------------
# GUI parity (static/transforms.js must compute exactly what Python computes)
# ---------------------------------------------------------------------------
_NODE = r"""
const fs = require('fs'); globalThis.window = globalThis;
eval(fs.readFileSync(process.argv[2], 'utf8'));
const T = window.MacrolibTransforms;
const fx = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const parse = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };
const iso = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
const out = { series: {}, units: {}, pub: [] };
for (const [name, rows] of Object.entries(fx.series)) {
  const pts = rows.map(([d, v]) => ({ date: parse(d), value: v })); const vals = pts.map(p => p.value);
  out.series[name] = { yoy: T.yoyPct(pts).map(p => p.value), accum: T.accum12m(pts).map(p => p.value),
                       rebased: T.rebased100(vals), zscore: T.zscore(vals) };
}
for (const u of fx.units) out.units[u] = { kind: T.unitKind(u), suggest: T.suggestTransform(u),
  fam: Object.fromEntries(T.TRANSFORMS.map(m => [m, T.unitFamily(u, m)])),
  warn: Object.fromEntries(T.TRANSFORMS.map(m => [m, T.transformWarning(u, m, 'X')])),
  tunit: Object.fromEntries(T.TRANSFORMS.map(m => [m, T.transformedUnit(u, m)])) };
for (const [d, f, lag] of fx.pub) out.pub.push(iso(T.publicationDate(parse(d), f, lag)));
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
@pytest.mark.parametrize("tz", ["UTC", "America/Sao_Paulo", "Pacific/Chatham"])
def test_gui_transforms_match_python(tmp_path, tz):
    import os

    rng = np.random.default_rng(7)
    m = pd.date_range("2015-01-01", "2021-06-01", freq="MS").delete([5, 6, 30])
    d = pd.date_range("2015-06-01", "2021-03-05", freq="B")
    fx = {
        "series": {
            "monthly": [[x.strftime("%Y-%m-%d"), float(v)] for x, v in zip(m, 0.4 + rng.normal(0, .4, len(m)))],
            "daily": [[x.strftime("%Y-%m-%d"), float(v)] for x, v in zip(d, 100 * np.exp(np.cumsum(rng.normal(0, .01, len(d)))))],
            "signed": [[x.strftime("%Y-%m-%d"), float(v)] for x, v in zip(m, rng.normal(0, 2, len(m)))],
        },
        "units": sorted({meta.primary_metric for meta in INDICATORS.values()} | {""}),
        "pub": [[a, f, lag] for a in ["2024-01-01", "2024-03-01", "2024-06-01", "2024-11-01"] for f in "MQ" for lag in (0, 10, 35)],
    }
    (tmp_path / "fx.json").write_text(json.dumps(fx))
    (tmp_path / "run.js").write_text(_NODE)
    env = {**os.environ, "TZ": tz}
    js = json.loads(subprocess.run(["node", str(tmp_path / "run.js"), str(STATIC_DIR / "transforms.js"), str(tmp_path / "fx.json")],
                                   capture_output=True, text=True, check=True, env=env, timeout=60).stdout)
    for name, rows in fx["series"].items():
        s = pd.Series([v for _, v in rows], index=pd.to_datetime([a for a, _ in rows]))
        py = {"yoy": R.yoy_pct_series(s), "accum": R.accum_12m_series(s), "rebased": R.rebased_100_series(s), "zscore": R.zscore_series(s)}
        for key, ser in py.items():
            ours = np.array([np.nan if v is None else v for v in js["series"][name][key]], dtype=float)
            assert np.array_equal(np.isnan(ours), np.isnan(ser.to_numpy())), (name, key)
            assert np.allclose(ours, ser.to_numpy(), rtol=1e-12, equal_nan=True), (name, key)
    for u in fx["units"]:
        assert js["units"][u] == {
            "kind": R.unit_kind(u), "suggest": R.suggest_transform(u),
            "fam": {t: R.unit_family(u, t) for t in R.TRANSFORMS},
            "warn": {t: R.transform_warning(u, t, "X") for t in R.TRANSFORMS},
            "tunit": {t: R.transformed_unit(u, t) for t in R.TRANSFORMS},
        }, u
    py_pub = [publication_dates(pd.to_datetime([a]), f, lag)[0].strftime("%Y-%m-%d") for a, f, lag in fx["pub"]]
    assert js["pub"] == py_pub
