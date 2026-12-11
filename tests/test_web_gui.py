"""
Tests for the web GUI (MacroSeries Studio) backend: shared API, Flask routes,
BCB long-range chunking, the static bundle, and the in-browser (Pyodide)
bootstrap. All offline: data comes from synthetic engines / fake HTTP.
"""

import json
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from macro_library.data.bcb import BCBProvider
from macro_library.data.cache import CacheManager
from macro_library.data.catalog import INDICATORS
from macro_library.web import api
from macro_library.web.bundle import BUNDLE_FILENAME, STATIC_DIR, build_bundle
from macro_library.web.server import create_app


# ---------------------------------------------------------------------------
# Synthetic engine (same interface the API uses from DataEngine)
# ---------------------------------------------------------------------------
def _synthetic(col, start, end, freq="MS", seed=0):
    idx = pd.date_range(pd.Timestamp(start or "2020-01-01"), pd.Timestamp(end or "2021-12-31"), freq=freq)
    return pd.DataFrame({"date": idx, col: 10 + seed + np.sin(np.arange(len(idx)))})


class _FakeBCB:
    def __init__(self):
        self.calls = []

    def fetch_series(self, code, start_date=None, end_date=None, **kwargs):
        self.calls.append((code, start_date, end_date))
        return _synthetic(f"SGS_{code}", start_date, end_date)


class FakeEngine:
    def __init__(self, cache_dir):
        self.cache = CacheManager(cache_dir)
        self.bcb = _FakeBCB()
        self.calls = []

    def fetch_indicator(self, key, start_date=None, end_date=None, **kwargs):
        self.calls.append((key, start_date, end_date))
        if INDICATORS[key].provider.value == "yahoo":
            raise ImportError("yfinance is required for YahooProvider.")
        if key == "US_CPI":
            raise ConnectionError("HTTP 503")
        df = _synthetic(key, start_date, end_date, seed=len(key))
        df.loc[1, key] = np.nan  # gaps must be dropped
        return df

    def fetch_multiple(self, keys, start_date=None, end_date=None, **kwargs):
        out = None
        for k in keys:
            d = self.fetch_indicator(k, start_date, end_date)
            out = d if out is None else out.merge(d, on="date", how="outer")
        return out


# ---------------------------------------------------------------------------
# Shared API
# ---------------------------------------------------------------------------
def test_parse_date_accepts_gui_formats_day_first():
    assert api.parse_date("2001-02-03") == pd.Timestamp(2001, 2, 3)
    assert api.parse_date("01/02/2001") == pd.Timestamp(2001, 2, 1)  # DD/MM, not MM/DD
    assert api.parse_date("03/2010") == pd.Timestamp(2010, 3, 1)
    assert api.parse_date("2010") == pd.Timestamp(2010, 1, 1)
    assert api.parse_date("") is None and api.parse_date(None) is None
    with pytest.raises(api.ApiError):
        api.parse_date("31/02/2020")


def test_catalog_payload_filters():
    full = api.catalog_payload()
    assert full["total"] == 124 and len(full["indicators"]) == 124
    assert set(full["domains"]) == {"National", "International"}
    assert api.catalog_payload(domain="National")["total"] == 73
    assert api.catalog_payload(domain="International", category="Commodities")["total"] == 10
    ids = {i["id"] for i in api.catalog_payload(search="selic")["indicators"]}
    assert {"SELIC_OVER", "SELIC_META"} <= ids


def test_indicator_payload_records_and_errors(tmp_path):
    engine = FakeEngine(tmp_path)
    body = api.indicator_payload(engine, "selic_over", "01/01/2020", "2020-06-30")
    assert body["id"] == "SELIC_OVER"
    assert body["metadata"]["provider"] == "bcb"
    assert engine.calls[-1] == ("SELIC_OVER", "2020-01-01", "2020-06-30")
    assert body["count"] == len(body["data"]) == 5  # 6 months minus the NaN gap
    assert body["data"][0] == {"date": "2020-01-01", "value": pytest.approx(10 + len("SELIC_OVER"))}

    for bad_id, status in (("NOPE", 404), ("", 400), ("IBOVESPA", 501), ("US_CPI", 502)):
        with pytest.raises(api.ApiError) as exc:
            api.indicator_payload(engine, bad_id)
        assert exc.value.status == status


def test_sgs_payload_uses_catalog_then_preset_names(tmp_path):
    engine = FakeEngine(tmp_path)
    assert api.sgs_payload(engine, "432", "2020-01-01", "2020-03-01")["metadata"]["id"] == "SELIC_META"
    assert api.sgs_payload(engine, 25053, "2020-01-01")["metadata"]["name"].startswith("Custo Médio da DPF")
    assert api.sgs_payload(engine, "99999", "2020-01-01")["metadata"]["name"] == "SGS series 99999"
    assert engine.bcb.calls[0] == ("432", "2020-01-01", "2020-03-01")
    with pytest.raises(api.ApiError):
        api.sgs_payload(engine, "abc")


def test_dispatch_routes_and_errors(tmp_path):
    engine = FakeEngine(tmp_path)
    providers = {"bcb": True, "yahoo": False}
    st = api.dispatch(engine, "/api/status", runtime="pyodide", providers=providers)
    assert st["status"] == 200 and st["body"]["runtime"] == "pyodide" and st["body"]["providers"] == providers
    assert api.dispatch(engine, "/api/catalog", {"search": "ipca"})["body"]["total"] > 0
    assert api.dispatch(engine, "/api/indicator", {"id": "CDI", "start": "2020-01-01"})["status"] == 200
    assert api.dispatch(engine, "/api/indicator", {"id": "XXX"})["status"] == 404
    assert api.dispatch(engine, "/api/unknown")["status"] == 404


# ---------------------------------------------------------------------------
# Flask server
# ---------------------------------------------------------------------------
def test_flask_serves_new_gui_and_api(tmp_path):
    app = create_app(FakeEngine(tmp_path))
    app.config["TESTING"] = True
    with app.test_client() as client:
        html = client.get("/")
        assert html.status_code == 200
        for marker in (b"MacroSeries Studio", b"catalogSearch", b"catalogDomain", b"catalogCategory",
                       b"btnStartPyodide", b"displayMode", b"csvFileInput", b"macrolib_bundle.js",
                       b"btnRunBacklog", b"backlogFileInput", b"diffNote", b"vendor/chart.umd.min.js",
                       b"btnToggleSidebar", b"btnTheme", b"sidebarRail", b"toastContainer"):
            assert marker in html.data, marker
        for asset in ("/app.js", "/style.css", "/fallbacks.js", "/archive.js", "/transforms.js", "/ui.js",
                      "/vendor/chart.umd.min.js", "/vendor/papaparse.min.js"):
            assert client.get(asset).status_code == 200
        bundle = client.get(f"/{BUNDLE_FILENAME}")
        assert bundle.status_code == 200 and bundle.data.decode() == build_bundle()

        status = client.get("/api/status")
        assert status.headers["Access-Control-Allow-Origin"] == "*"
        assert status.get_json()["runtime"] == "server"
        assert status.get_json()["app"] == "MacroSeries Studio"  # the GUI's port scan checks this
        assert isinstance(status.get_json()["provider_notes"], dict)

        assert client.get("/api/catalog?domain=National").get_json()["total"] == 73

        ind = client.get("/api/indicator?id=CDI&start=2020-01-01&end=2020-12-31").get_json()
        assert ind["id"] == "CDI" and ind["count"] == 11
        assert client.get("/api/indicator?id=NOPE").status_code == 404
        err = client.get("/api/indicator?id=IBOVESPA")
        assert err.status_code == 501 and "yfinance" in err.get_json()["error"]

        sgs = client.get("/api/sgs?code=433&start=01/01/2021&end=2021-03-01").get_json()
        assert sgs["code"] == 433 and sgs["count"] == 3
        assert client.get("/api/sgs?code=x").status_code == 400
        assert client.get("/api/fetch_url?url=ftp://example.com/a.csv").status_code == 400


def test_legacy_series_endpoint_still_works(tmp_path):
    """The original GUI's /api/series (3 series, rolling mean, A-B spread) is kept for API users."""
    app = create_app(FakeEngine(tmp_path))
    app.config["TESTING"] = True
    with app.test_client() as client:
        res_cat = client.get("/api/catalog")
        assert res_cat.status_code == 200
        assert res_cat.get_json()["total"] == 124

        res_ser = client.get(
            "/api/series?indicators=SELIC_OVER,CDI,USD_BRL&start=2020-01-01&end=2020-12-31"
            "&window=5&diff_a=SELIC_OVER&diff_b=CDI"
        )
        assert res_ser.status_code == 200
        ser_json = res_ser.get_json()
        assert len(ser_json["selected"]) == 3
        assert ser_json["comparison"]["series_a"] == "SELIC_OVER"
        assert ser_json["comparison"]["series_b"] == "CDI"
        assert "difference" in ser_json["comparison"]


# ---------------------------------------------------------------------------
# BCB long-range chunking
# ---------------------------------------------------------------------------
class _Resp:
    def __init__(self, status, payload):
        self.status_code, self._payload = status, payload

    def json(self):
        return self._payload


class _RecordingSession:
    """Returns 404 before 2006 (series not started), two observations per window afterwards."""

    def __init__(self):
        self.params = []

    def get(self, url, params=None, timeout=None):
        self.params.append(dict(params))
        start = pd.to_datetime(params.get("dataInicial", "01/01/2020"), format="%d/%m/%Y")
        if start.year < 2006:
            return _Resp(404, None)
        return _Resp(200, [
            {"data": start.strftime("%d/%m/%Y"), "valor": "1.5"},
            {"data": (start + pd.Timedelta(days=31)).strftime("%d/%m/%Y"), "valor": "2,25"},
        ])


def _provider():
    p = BCBProvider(cache_manager=CacheManager(Path(tempfile.mkdtemp())))
    p.session = _RecordingSession()
    p.chunk_pause = 0
    return p


def test_bcb_short_range_is_a_single_unchanged_request():
    p = _provider()
    df = p.fetch_series("432", start_date="2020-01-01", end_date="2023-12-31", use_cache=False)
    assert p.session.params == [{"formato": "json", "dataInicial": "01/01/2020", "dataFinal": "31/12/2023"}]
    assert list(df.columns) == ["date", "SELIC_META"] and len(df) == 2


def test_bcb_long_range_is_split_into_five_year_windows():
    p = _provider()
    df = p.fetch_series("432", start_date="2001-01-01", end_date="2020-06-30", use_cache=False)
    windows = [(q["dataInicial"], q["dataFinal"]) for q in p.session.params]
    assert windows == [
        ("01/01/2001", "31/12/2005"),
        ("01/01/2006", "31/12/2010"),
        ("01/01/2011", "31/12/2015"),
        ("01/01/2016", "30/06/2020"),
    ]
    # 404 window (no data yet) skipped; comma decimals parsed; sorted
    assert len(df) == 6
    assert df["date"].is_monotonic_increasing
    assert df["SELIC_META"].tolist()[:2] == [1.5, 2.25]


def test_bcb_single_request_404_still_raises():
    p = _provider()
    with pytest.raises(ConnectionError, match="HTTP 404"):
        p.fetch_series("432", start_date="2001-01-01", end_date="2003-01-01", use_cache=False)


# ---------------------------------------------------------------------------
# Bundle + in-browser runtime
# ---------------------------------------------------------------------------
def test_static_bundle_is_up_to_date():
    on_disk = (STATIC_DIR / BUNDLE_FILENAME).read_text(encoding="utf-8")
    assert on_disk == build_bundle(), "Run `macro-lib build-web` to regenerate static/macrolib_bundle.js"


_PYODIDE_SIM = textwrap.dedent(r'''
    import json, os, sys, tempfile, types
    # What a bare Pyodide + pandas runtime lacks:
    for m in ("polars", "requests", "flask", "pyarrow", "yfinance", "pyield"):
        sys.modules[m] = None

    urls = []
    class FakeXHR:  # stands in for the browser's XMLHttpRequest
        @classmethod
        def new(cls):
            return cls()
        def open(self, method, url, is_async):
            assert method == "GET" and is_async is False
            self.url = url
        def send(self, *args):
            urls.append(self.url)
            if "api.bcb.gov.br" not in self.url:
                raise RuntimeError("NetworkError (CORS)")
            self.status = 200
            self.responseText = json.dumps([{"data": "15/06/2020", "valor": "13,75"}])
    sys.modules["js"] = types.ModuleType("js")
    sys.modules["js"].XMLHttpRequest = FakeXHR

    text = open(sys.argv[1], encoding="utf-8").read()
    bundle = json.loads(text[text.index("{"): text.rindex("}") + 1])
    root = tempfile.mkdtemp()
    for rel, src in bundle["sources"].items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
    sys.path.insert(0, root)

    ns = {"__name__": "__main__"}
    exec(compile(bundle["sources"][bundle["bootstrap"]], "bootstrap", "exec"), ns)
    import macro_library
    handle = ns["macrolib_handle"]
    print(json.dumps({
        "loaded_from_bundle": macro_library.__file__.startswith(root),
        "status": json.loads(handle("/api/status")),
        "indicator": json.loads(handle("/api/indicator", json.dumps({"id": "SELIC_META", "start": "2020-01-01", "end": "2020-12-31"}))),
        "cached": json.loads(handle("/api/indicator", json.dumps({"id": "SELIC_META", "start": "2020-01-01", "end": "2020-12-31"}))),
        "fred": json.loads(handle("/api/indicator", json.dumps({"id": "US_CPI"}))),
        "urls": urls,
    }))
''')


def test_pyodide_bootstrap_runs_library_from_bundle_without_optional_packages(tmp_path):
    script = tmp_path / "sim.py"
    script.write_text(_PYODIDE_SIM, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}  # library must come from the bundle
    env.update(HOME=str(tmp_path), USERPROFILE=str(tmp_path))
    proc = subprocess.run(
        [sys.executable, str(script), str(STATIC_DIR / BUNDLE_FILENAME)],
        capture_output=True, text=True, timeout=120, cwd=tmp_path, env=env,
    )
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout.strip().splitlines()[-1])

    assert out["loaded_from_bundle"]
    assert out["status"]["body"]["runtime"] == "pyodide"
    assert out["status"]["body"]["providers"]["yahoo"] is False
    assert out["status"]["body"]["providers"]["fred"] is False  # FRED sends no CORS headers
    assert "CORS" in out["status"]["body"]["provider_notes"]["fred"]
    ind = out["indicator"]
    assert ind["status"] == 200 and ind["body"]["data"] == [{"date": "2020-06-15", "value": 13.75}]
    assert out["cached"]["body"]["count"] == 1
    assert out["fred"]["status"] == 502 and "CORS" in out["fred"]["body"]["error"]
    # one BCB call (second request served from the in-memory cache), then the FRED attempts
    assert sum("api.bcb.gov.br" in u for u in out["urls"]) == 1
