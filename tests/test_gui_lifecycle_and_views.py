"""
GUI server lifecycle (stops when the last browser tab closes), saved
combinations storage, the included data backlog, and first_start.sh.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from macro_library.demo import DemoEngine
from macro_library.web.lifecycle import BrowserWatchdog
from macro_library.web.server import create_app
from macro_library.web.views import load_views, save_views

PROJECT = Path(__file__).resolve().parent.parent


class _Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _watchdog(grace=8, timeout=180):
    clock, stopped = _Clock(), []
    return BrowserWatchdog(lambda: stopped.append(clock.t), grace=grace, timeout=timeout, clock=clock), clock, stopped


def test_watchdog_waits_for_a_first_tab():
    w, clock, stopped = _watchdog()
    clock.t = 1000
    assert not w.check() and not stopped


def test_watchdog_survives_reload_and_waits_for_the_last_tab():
    w, clock, stopped = _watchdog()
    w.heartbeat("a"); clock.t = 5; w.goodbye("a"); clock.t = 6; w.check()
    clock.t = 7; w.heartbeat("a2")                           # page reloaded within the grace period
    clock.t = 30; assert not w.check()
    w.heartbeat("b"); w.goodbye("a2"); clock.t = 60
    assert not w.check(), "another tab is still open"
    w.goodbye("b"); clock.t = 61; w.check(); clock.t = 65
    assert not w.check(), "grace period not over"
    clock.t = 70
    assert w.check() and stopped == [70]
    assert not w.check() and stopped == [70], "fires only once"


def test_watchdog_drops_tabs_that_stop_sending_heartbeats():
    w, clock, stopped = _watchdog(timeout=180)
    w.heartbeat("crashed")
    clock.t = 100; assert not w.check()
    clock.t = 181; w.check()                                 # timed out -> no tabs -> grace starts
    clock.t = 190; assert w.check() and stopped


def test_views_endpoints_and_file(tmp_path):
    views_file = tmp_path / "views.json"
    app = create_app(DemoEngine(cache_dir=str(tmp_path / "cache")), views_file=views_file, included_backlog=tmp_path / "none.zip")
    with app.test_client() as c:
        assert c.get("/api/views").get_json()["views"] == []
        views = [{"id": "v1", "name": "Real Interest Rate", "settings": {"displayMode": "difference"}}]
        assert c.post("/api/views", json={"views": views}).status_code == 200
        assert c.get("/api/views").get_json()["views"] == views
        assert json.loads(views_file.read_text())["format"] == "macro_library.saved_views"
        assert c.post("/api/views", json={"views": "nope"}).status_code == 400
        assert c.post("/api/views", data="not json").status_code == 400
        status = c.get("/api/status").get_json()
        assert status["included_backlog"] is None and status["auto_exit"] is False
        assert c.get("/api/included_backlog").status_code == 404
        assert c.get("/api/heartbeat?client=x").get_json()["auto_exit"] is False


def test_load_views_tolerates_broken_files(tmp_path):
    f = tmp_path / "v.json"
    f.write_text("{broken")
    assert load_views(f) == []
    save_views([{"id": "a", "name": "A"}], f)
    assert load_views(f) == [{"id": "a", "name": "A"}]


def test_included_backlog_is_served(tmp_path):
    included = PROJECT / "data_backlog.zip"
    if not included.is_file():
        pytest.skip("no data_backlog.zip in the project folder")
    app = create_app(DemoEngine(cache_dir=str(tmp_path / "cache")), views_file=tmp_path / "v.json")
    with app.test_client() as c:
        info = c.get("/api/status").get_json()["included_backlog"]
        assert info["file"] == "data_backlog.zip" and info["size"] == included.stat().st_size
        res = c.get("/api/included_backlog")
        assert res.status_code == 200 and res.data[:2] == b"PK" and len(res.data) == info["size"]


def _get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read())


def test_gui_command_stops_when_the_last_tab_says_goodbye(tmp_path):
    env = {**os.environ, "MACRO_LIB_GUI_IDLE_GRACE": "1", "MACRO_LIB_VIEWS_FILE": str(tmp_path / "v.json")}
    proc = subprocess.Popen([sys.executable, "-m", "macro_library.cli", "gui", "--demo", "--no-browser", "--port", "5090"],
                            cwd=tmp_path, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        url = None
        for line in proc.stdout:
            m = re.search(r"GUI at (http://\S+)", line)
            if m:
                url = m.group(1)
                break
        assert url, "the GUI did not start"
        for _ in range(50):
            try:
                assert _get(f"{url}/api/status")["auto_exit"] is True
                break
            except OSError:
                time.sleep(0.2)
        assert _get(f"{url}/api/heartbeat?client=tab1")["open_tabs"] == 1
        time.sleep(2.5)
        assert proc.poll() is None, "must keep running while a tab is open"
        assert _get(f"{url}/api/goodbye?client=tab1")["open_tabs"] == 0
        proc.wait(timeout=20)
        output = proc.stdout.read()
        assert proc.returncode == 0
        assert "tab was closed" in output and "heartbeat" not in output
    finally:
        if proc.poll() is None:
            proc.kill()


@pytest.mark.skipif(sys.platform.startswith("win"), reason="first_start.sh is the macOS / Linux launcher")
def test_first_start_sh_help_and_unknown_options():
    script = PROJECT / "first_start.sh"
    ok = subprocess.run(["bash", str(script), "--help"], capture_output=True, text=True, timeout=30)
    assert ok.returncode == 0 and "creates .venv" in ok.stdout and "--skip-tests" in ok.stdout
    bad = subprocess.run(["bash", str(script), "--bogus"], capture_output=True, text=True, timeout=30,
                         stdin=subprocess.DEVNULL)
    assert bad.returncode == 2 and "Unknown option: --bogus" in bad.stdout


@pytest.mark.skipif(sys.platform.startswith("win"), reason="first_start.sh is the macOS / Linux launcher")
def test_first_start_sh_falls_back_to_browser_only_without_python(tmp_path):
    """No usable Python: it explains what to install and opens the browser-only version."""
    for name in ("first_start.sh", "start_gui.sh"):
        (tmp_path / name).write_bytes((PROJECT / name).read_bytes())
    (tmp_path / "macro_library" / "web" / "static").mkdir(parents=True)
    (tmp_path / "macro_library" / "web" / "static" / "index.html").write_text("<html></html>")
    # a PATH with the basic tools the scripts use, but no Python at all
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    for tool in ("dirname", "sed", "date", "uname", "cat"):
        found = shutil.which(tool)
        if found:
            (fake_bin / tool).symlink_to(found)
    env = {"PATH": str(fake_bin), "HOME": str(tmp_path)}
    proc = subprocess.run([shutil.which("bash"), str(tmp_path / "first_start.sh"), "--skip-tests"], capture_output=True, text=True,
                          timeout=60, env=env, stdin=subprocess.DEVNULL)
    assert proc.returncode == 1
    assert "Python 3.10 or newer was not found" in proc.stdout
    assert "browser-only version" in proc.stdout and "index.html" in proc.stdout
