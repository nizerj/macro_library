"""
Terminal commands on the offline mock-up (``--demo``), the data_backlog_python
store, and the self-test. No internet needed.
"""

import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path

import pandas as pd
import pytest

from macro_library.backlog import (
    default_python_backlog_dir,
    pack_backlog_dir,
    read_backlog,
    update_backlog_dir,
)
from macro_library.cli import main


@contextmanager
def _backlog_parent(path):
    """Point data_backlog_python at ``path`` (MACRO_LIB_BACKLOG_DIR) for the duration."""
    old = os.environ.get("MACRO_LIB_BACKLOG_DIR")
    os.environ["MACRO_LIB_BACKLOG_DIR"] = str(path)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("MACRO_LIB_BACKLOG_DIR", None)
        else:
            os.environ["MACRO_LIB_BACKLOG_DIR"] = old


def _run(argv):
    buf = StringIO()
    with redirect_stdout(buf):
        rc = main(argv)
    return rc, buf.getvalue()


def test_fetch_prints_and_saves_data_backlog_python(tmp_path):
    with _backlog_parent(tmp_path):
        rc, out = _run(["fetch", "SELIC_OVER,IPCA", "--demo", "--start", "2022-01-01", "--transform", "auto"])
        assert rc == 0
        assert "[DEMO]" in out and "Transformations: IPCA=accum_12m" in out
        assert "SELIC_OVER_MINUS_IPCA" in out
        folder = default_python_backlog_dir(demo=True)
        assert folder == tmp_path / "data_backlog_python_demo"
        manifest, frames = read_backlog(folder)
        assert set(frames) == {"SELIC_OVER", "IPCA"}
        assert manifest["generator"].startswith("macro-lib fetch")

        # a later run with an earlier start merges, series not fetched again are kept
        rc, _ = _run(["fetch", "SELIC_OVER", "--demo", "--start", "2015-01-01"])
        _, frames2 = read_backlog(folder)
        assert len(frames2["SELIC_OVER"]) > len(frames["SELIC_OVER"])
        assert len(frames2["IPCA"]) == len(frames["IPCA"])

        rc, _ = _run(["fetch", "CDI", "--demo", "--no-backlog"])
        assert "CDI" not in read_backlog(folder)[1]


def test_demo_never_writes_the_real_backlog(tmp_path):
    with _backlog_parent(tmp_path):
        _run(["fetch", "CDI", "--demo", "--start", "2024-01-01"])
    assert (tmp_path / "data_backlog_python_demo").is_dir()
    assert not (tmp_path / "data_backlog_python").exists()


def test_backlog_command_subset_and_archive(tmp_path):
    rc, out = _run(["backlog", "--demo", "--ids", "SELIC_OVER,US_CPI,IBOVESPA,DI_FUTURES",
                    "--start", "2020-01-01", "--out", str(tmp_path), "--format", "tar.gz"])
    assert rc == 0
    archive = tmp_path / "data_backlog_python_demo.tar.gz"
    assert archive.is_file()
    manifest, frames = read_backlog(archive)
    assert set(frames) == {"SELIC_OVER", "US_CPI", "IBOVESPA"}
    di = next(e for e in manifest["series"] if e["id"] == "DI_FUTURES")
    assert di["status"] == "error" and "term structure" in di["error"]


def test_update_backlog_dir_keeps_data_when_a_download_fails(tmp_path):
    folder = tmp_path / "data_backlog_python"
    first = {"IPCA": pd.DataFrame({"date": pd.date_range("2020-01-01", periods=3, freq="MS"), "IPCA": [0.1, 0.2, 0.3]})}
    update_backlog_dir(folder, first, start="2020-01-01")
    update_backlog_dir(folder, {}, entries={"IPCA": {"id": "IPCA", "status": "error", "error": "offline"}})
    manifest, frames = read_backlog(folder)
    entry = next(e for e in manifest["series"] if e["id"] == "IPCA")
    assert entry["status"] == "ok" and entry["last_error"] == "offline"
    assert frames["IPCA"]["value"].tolist() == [0.1, 0.2, 0.3]

    newer = {"IPCA": [{"date": "2020-03-01", "value": 0.35}, {"date": "2020-04-01", "value": 0.4}]}
    manifest = update_backlog_dir(folder, newer)
    _, frames = read_backlog(folder)
    assert frames["IPCA"]["value"].tolist() == [0.1, 0.2, 0.35, 0.4]  # same date: new value wins
    assert next(e for e in manifest["series"] if e["id"] == "IPCA").get("last_error") is None

    archive = pack_backlog_dir(folder, "zip")
    assert archive.name == "data_backlog_python.zip" and len(read_backlog(archive)[1]["IPCA"]) == 4


def test_update_backlog_dir_refuses_foreign_folders(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({"format": "something-else"}))
    with pytest.raises(ValueError):
        update_backlog_dir(tmp_path, {})


def test_selftest_passes():
    from macro_library.selftest import run_all

    buf = StringIO()
    passed, failed = run_all(stream=buf)
    assert failed == 0, buf.getvalue()
    assert passed >= 12


@pytest.mark.skipif(sys.platform.startswith("win"), reason="start_gui.sh is the macOS / Linux launcher")
def test_start_gui_without_setup_opens_the_browser_version(tmp_path):
    project = Path(__file__).resolve().parent.parent
    shutil.copy(project / "start_gui.sh", tmp_path / "start_gui.sh")
    (tmp_path / "macro_library" / "web" / "static").mkdir(parents=True)
    (tmp_path / "macro_library" / "web" / "static" / "index.html").write_text("<html></html>")
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    env["PATH"] = "/usr/bin:/bin"  # no browser opener is needed for this check
    proc = subprocess.run(["bash", str(tmp_path / "start_gui.sh"), "--demo"], capture_output=True, text=True,
                          timeout=30, env=env)
    assert proc.returncode == 0
    assert "browser-only version" in proc.stdout
    assert "./setup.sh" in proc.stdout                       # explains how to get the full version
    assert "file://" in proc.stdout and "index.html" in proc.stdout
    assert "--demo" in proc.stdout                           # says the option was ignored
