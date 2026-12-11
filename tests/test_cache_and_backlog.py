"""
Cache coverage / freshness / offline fallback, the data backlog (script +
archive format, incl. cross-checks with the GUI's JavaScript archive code),
and the vendor downloader. All offline.
"""

import datetime
import json
import shutil
import subprocess
import tarfile
import warnings
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from macro_library.backlog import (
    BACKLOG_DIRNAME,
    backlog_indicator_ids,
    read_backlog,
    records_to_csv,
    run_backlog,
    write_backlog,
)
from macro_library.data.bcb import BCBProvider
from macro_library.data.cache import CacheManager, StaleCacheWarning
from macro_library.data.catalog import INDICATORS
from macro_library.data.fred import FREDProvider
from macro_library.web import api
from macro_library.web.vendor import VENDOR_FILES, download_vendor, missing_vendor_files

STATIC_DIR = Path(__file__).resolve().parent.parent / "macro_library" / "web" / "static"


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class _Resp:
    def __init__(self, status, payload=None, text=""):
        self.status_code, self._payload, self.text = status, payload, text

    def json(self):
        return self._payload


class _SgsSession:
    """Monthly observations for any requested window; can simulate being offline."""

    def __init__(self):
        self.calls = []
        self.offline = False

    def get(self, url, params=None, timeout=None):
        if self.offline:
            raise ConnectionError("offline")
        self.calls.append(dict(params))
        start = pd.to_datetime(params["dataInicial"], format="%d/%m/%Y")
        end = (pd.to_datetime(params["dataFinal"], format="%d/%m/%Y")
               if params.get("dataFinal") else pd.Timestamp.today())
        rows = [{"data": d.strftime("%d/%m/%Y"), "valor": "1.0"} for d in pd.date_range(start, end, freq="MS")]
        return _Resp(200, rows)


def _bcb(tmp_path):
    p = BCBProvider(cache_manager=CacheManager(tmp_path))
    p.session = _SgsSession()
    p.chunk_pause = 0
    return p


def _age_cache_entry(cache, key, days):
    meta_path = cache._meta_path(key)
    meta = json.loads(meta_path.read_text())
    meta["fetched_at"] = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).isoformat()
    meta_path.write_text(json.dumps(meta))


# ---------------------------------------------------------------------------
# Cache coverage & freshness
# ---------------------------------------------------------------------------
def test_cache_refetches_when_cached_range_does_not_cover_request(tmp_path):
    p = _bcb(tmp_path)
    first = p.fetch_series("432", start_date="2023-01-01")  # e.g. the CLI's default start
    assert first["date"].min() == pd.Timestamp("2023-01-01")

    df = p.fetch_series("432", start_date="2001-01-01")  # used to return only 2023+
    assert df["date"].min() == pd.Timestamp("2001-01-01")
    assert p.cache.coverage("bcb_sgs_432")["start"] == "2001-01-01"

    n_calls = len(p.session.calls)
    sub = p.fetch_series("432", start_date="2010-01-01", end_date="2015-12-31")
    assert len(p.session.calls) == n_calls, "covered sub-range must come from the cache"
    assert sub["date"].min() == pd.Timestamp("2010-01-01") and sub["date"].max() == pd.Timestamp("2015-12-01")


def test_cache_merges_overlapping_fetches(tmp_path):
    cache = CacheManager(tmp_path)
    a = pd.DataFrame({"date": pd.date_range("2020-01-01", "2020-06-01", freq="MS"), "X": 1.0})
    b = pd.DataFrame({"date": pd.date_range("2020-05-01", "2020-12-01", freq="MS"), "X": 2.0})
    cache.put("k", a, covers=("2020-01-01", "2020-06-30"))
    cache.put("k", b, covers=("2020-05-01", "2020-12-31"))
    merged = cache.get("k")
    assert len(merged) == 12 and merged.set_index("date").loc["2020-05-01", "X"] == 2.0  # newer wins
    assert cache.coverage("k")["start"] == "2020-01-01" and cache.coverage("k")["end"] == "2020-12-31"
    assert cache.covers("k", "2020-02-01", "2020-11-30")
    assert not cache.covers("k", "2019-12-01", "2020-11-30")


def test_open_ended_requests_refresh_after_max_age(tmp_path):
    p = _bcb(tmp_path)
    p.fetch_series("432", start_date="2020-01-01")
    assert p.cache.covers("bcb_sgs_432", "2020-01-01", None)
    _age_cache_entry(p.cache, "bcb_sgs_432", days=2)
    assert not p.cache.covers("bcb_sgs_432", "2020-01-01", None), "stale for 'up to today'"
    assert p.cache.covers("bcb_sgs_432", "2020-01-01", "2021-12-31"), "history stays valid"

    n_calls = len(p.session.calls)
    p.fetch_series("432", start_date="2020-01-01")
    assert len(p.session.calls) > n_calls  # refreshed


def test_offline_refresh_falls_back_to_cache_with_warning(tmp_path):
    p = _bcb(tmp_path)
    p.fetch_series("432", start_date="2020-01-01")
    _age_cache_entry(p.cache, "bcb_sgs_432", days=5)
    p.session.offline = True
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        df = p.fetch_series("432", start_date="2020-01-01")
    assert len(df) > 0
    assert any(issubclass(w.category, StaleCacheWarning) for w in caught)

    with pytest.raises(ConnectionError):  # nothing cached -> the error surfaces
        p.fetch_series("433", start_date="2020-01-01")


def test_legacy_cache_entries_without_coverage_are_refetched(tmp_path):
    p = _bcb(tmp_path)
    legacy = pd.DataFrame({"date": pd.date_range("2024-01-01", periods=3, freq="MS"), "IPCA": 1.0})
    p.cache.put("bcb_sgs_433", legacy)  # old-style put: no coverage metadata
    assert p.cache.coverage("bcb_sgs_433") is None
    df = p.fetch_series("433", start_date="2001-01-01")
    assert df["date"].min() == pd.Timestamp("2001-01-01")


def test_fred_full_history_covers_any_start(tmp_path):
    csv = "observation_date,FEDFUNDS\n1990-01-01,8.2\n2000-01-01,5.5\n2020-01-01,1.5\n"
    calls = []

    class Session:
        def get(self, url, timeout=None):
            calls.append(url)
            return _Resp(200, text=csv)

    fred = FREDProvider(cache_manager=CacheManager(tmp_path))
    fred.session = Session()
    assert len(fred.fetch_series("US_FEDFUNDS", start_date="2010-01-01")) == 1
    assert len(fred.fetch_series("US_FEDFUNDS", start_date="1980-01-01")) == 3
    assert len(calls) == 1, "full history was cached on the first call"


# ---------------------------------------------------------------------------
# API flags
# ---------------------------------------------------------------------------
class _Engine:
    def __init__(self, cache_dir):
        self.cache = CacheManager(cache_dir)

    def fetch_indicator(self, key, start_date=None, end_date=None, **kwargs):
        meta = INDICATORS[key]
        if meta.provider.value == "yahoo":
            raise ImportError("yfinance is required")
        if key == "CDI":
            warnings.warn("CDI: refresh failed (offline); using cached data", StaleCacheWarning)
        idx = pd.date_range(start_date or "2020-01-01", "2020-12-01", freq="MS")
        return pd.DataFrame({"date": idx, key: np.arange(len(idx), dtype=float)})


def test_api_hides_non_timeseries_and_reports_stale_cache(tmp_path):
    cat = api.catalog_payload()
    di = next(i for i in cat["indicators"] if i["id"] == "DI_FUTURES")
    assert di["timeseries"] is False
    assert sum(i["timeseries"] for i in cat["indicators"]) == 123
    with pytest.raises(api.ApiError) as exc:
        api.indicator_payload(_Engine(tmp_path), "DI_FUTURES")
    assert exc.value.status == 422

    body = api.indicator_payload(_Engine(tmp_path), "CDI", "2020-01-01")
    assert body["warnings"] and "offline" in body["warnings"][0]
    assert api.indicator_payload(_Engine(tmp_path), "SELIC_OVER", "2020-01-01")["warnings"] == []


# ---------------------------------------------------------------------------
# Data backlog (script + format)
# ---------------------------------------------------------------------------
def test_run_backlog_covers_every_timeseries_and_records_failures(tmp_path):
    seen = []
    manifest, data = run_backlog(_Engine(tmp_path), start="2020-01-01",
                                 progress=lambda n, total, sid, entry: seen.append((n, total, sid)))
    ids = [e["id"] for e in manifest["series"]]
    assert ids == backlog_indicator_ids() and len(ids) == 123 and "DI_FUTURES" not in ids
    assert seen[-1] == (123, 123, ids[-1])
    by_id = {e["id"]: e for e in manifest["series"]}
    assert by_id["SELIC_OVER"]["status"] == "ok" and by_id["SELIC_OVER"]["file"] == "series/SELIC_OVER.csv"
    assert by_id["SELIC_OVER"]["count"] == 12 and by_id["SELIC_OVER"]["first"] == "2020-01-01"
    assert by_id["IBOVESPA"]["status"] == "error" and "yfinance" in by_id["IBOVESPA"]["error"]
    assert by_id["CDI"]["warnings"]
    assert manifest["format"] == "macro_library.data_backlog" and manifest["start"] == "2020-01-01"


@pytest.mark.parametrize("fmt", ["zip", "tar.gz", "dir"])
def test_backlog_write_read_roundtrip(tmp_path, fmt):
    manifest, data = run_backlog(_Engine(tmp_path), start="2020-01-01", ids=["SELIC_OVER", "US_CPI", "IBOVESPA"])
    path = write_backlog(manifest, data, tmp_path / "out", fmt=fmt)
    assert path.name == (BACKLOG_DIRNAME if fmt == "dir" else f"{BACKLOG_DIRNAME}.{fmt}")

    if fmt == "zip":
        names = zipfile.ZipFile(path).namelist()
    elif fmt == "tar.gz":
        names = tarfile.open(path).getnames()
    else:
        names = [p.relative_to(path.parent).as_posix() for p in path.rglob("*")]
    assert f"{BACKLOG_DIRNAME}/manifest.json" in names
    assert f"{BACKLOG_DIRNAME}/series/SELIC_OVER.csv" in names
    assert all(n.startswith(BACKLOG_DIRNAME) for n in names)

    m2, frames = read_backlog(path)
    assert m2 == json.loads(json.dumps(manifest))
    assert set(frames) == {"SELIC_OVER", "US_CPI"}
    assert frames["SELIC_OVER"]["value"].tolist() == [float(i) for i in range(12)]

    with pytest.raises(FileExistsError):
        write_backlog(manifest, data, tmp_path / "out", fmt=fmt)
    write_backlog(manifest, data, tmp_path / "out", fmt=fmt, overwrite=True)


_NODE_SCRIPT = r"""
const fs = require('fs');
globalThis.window = globalThis;
eval(fs.readFileSync(process.argv[2], 'utf8'));            // static/archive.js
const A = window.MacrolibArchive;
(async () => {
  const [mode, a, b] = process.argv.slice(3);
  if (mode === 'write') {
    const files = [
      { name: 'data_backlog/' }, { name: 'data_backlog/series/' },
      { name: 'data_backlog/manifest.json', data: JSON.stringify({ format: 'macro_library.data_backlog', format_version: 1,
        series: [{ id: 'X', file: 'series/X.csv', status: 'ok' }] }) },
      { name: 'data_backlog/series/X.csv', data: 'date,value\n' + Array.from({length: 300}, (_, i) => `2000-01-${String(i % 28 + 1).padStart(2, '0')},${i}.5`).join('\n') + '\n' },
      { name: 'data_backlog/series/' + 'Ç'.repeat(60) + '_long_name_for_ustar_prefix_handling_abcdefghijklmnopqrstuvwxyz.csv', data: 'date,value\n' },
    ];
    fs.writeFileSync(a, await A.buildZip(files));
    fs.writeFileSync(b, await A.buildTarGz(files));
  } else {
    const out = {};
    for (const path of [a, b]) {
      const m = await A.readArchive(new Uint8Array(fs.readFileSync(path)));
      out[path] = Object.fromEntries([...m].map(([k, v]) => [k, A.decode(v).length]));
    }
    console.log(JSON.stringify(out));
  }
})().catch(e => { console.error(e); process.exit(1); });
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_gui_archive_code_interoperates_with_python(tmp_path):
    """static/archive.js (used by the GUI) must write archives Python reads, and read Python's."""
    script = tmp_path / "archive_check.js"
    script.write_text(_NODE_SCRIPT, encoding="utf-8")
    archive_js = str(STATIC_DIR / "archive.js")

    # JS writes -> Python reads
    js_zip, js_tgz = tmp_path / "js.zip", tmp_path / "js.tar.gz"
    subprocess.run(["node", str(script), archive_js, "write", str(js_zip), str(js_tgz)], check=True, timeout=60)
    for path in (js_zip, js_tgz):
        manifest, frames = read_backlog(path)
        assert manifest["series"][0]["id"] == "X"
        assert len(frames["X"]) == 300 and frames["X"]["value"].iloc[-1] == 299.5
    assert zipfile.ZipFile(js_zip).testzip() is None  # CRCs valid
    assert any("_long_name_for_ustar" in n for n in tarfile.open(js_tgz).getnames())

    # Python writes -> JS reads
    manifest, data = run_backlog(_Engine(tmp_path), start="2020-01-01", ids=["SELIC_OVER", "CDI"])
    py_zip = write_backlog(manifest, data, tmp_path / "py", fmt="zip")
    py_tgz = write_backlog(manifest, data, tmp_path / "py", fmt="tar.gz")
    out = subprocess.run(["node", str(script), archive_js, "read", str(py_zip), str(py_tgz)],
                         check=True, timeout=60, capture_output=True, text=True).stdout
    result = json.loads(out)
    for path in (str(py_zip), str(py_tgz)):
        names = result[path]
        assert {"data_backlog/manifest.json", "data_backlog/series/SELIC_OVER.csv", "data_backlog/series/CDI.csv"} <= set(names)
        assert names["data_backlog/series/CDI.csv"] == len(records_to_csv(data["CDI"]))


# ---------------------------------------------------------------------------
# Vendor files (offline GUI)
# ---------------------------------------------------------------------------
def test_download_vendor(tmp_path):
    payload = b"/* js */" + b"x" * 2000
    fetched = []
    result = download_vendor(vendor_dir=tmp_path, fetch=lambda url: fetched.append(url) or payload)
    assert set(result.values()) == {"downloaded"} and len(fetched) == len(VENDOR_FILES)
    assert missing_vendor_files(tmp_path) == []
    assert set(download_vendor(vendor_dir=tmp_path, fetch=lambda url: payload).values()) == {"present"}

    def offline(url):
        raise OSError("no internet")
    bad = download_vendor(force=True, vendor_dir=tmp_path, fetch=offline)
    assert all(v.startswith("failed") for v in bad.values())
    assert (tmp_path / "chart.umd.min.js").read_bytes() == payload, "failed refresh keeps the old copy"
    html = download_vendor(force=True, vendor_dir=tmp_path / "v2", fetch=lambda url: b"<html>captive portal</html>" * 100)
    assert all(v.startswith("failed") for v in html.values())
