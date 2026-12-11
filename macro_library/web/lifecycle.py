"""
Lifecycle of the GUI server started by ``macro-lib gui``: it stops by itself
when the last browser tab showing the GUI is closed.

How it works
------------
Every GUI tab connected to the server sends

* ``/api/heartbeat?client=<id>`` when it opens and then every ~20 s, and
* ``/api/goodbye?client=<id>`` when it is closed or reloaded (``pagehide``).

``BrowserWatchdog`` keeps the set of open tabs. When none is left it waits a
short grace period (a reload says goodbye and hello again within ~1 s) and then
stops the server. Tabs that vanish without saying goodbye (browser crash,
computer asleep) are dropped after ``timeout`` seconds without a heartbeat;
this is generous because browsers slow timers in background tabs to about
once a minute.

The watchdog only acts after a first tab has connected, so a server started
with ``--no-browser`` for API use keeps running until Ctrl+C.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Callable, Dict, Optional

DEFAULT_GRACE = float(os.environ.get("MACRO_LIB_GUI_IDLE_GRACE", "8"))
DEFAULT_TIMEOUT = float(os.environ.get("MACRO_LIB_GUI_IDLE_TIMEOUT", "180"))


class BrowserWatchdog:
    def __init__(
        self,
        on_idle: Callable[[], None],
        grace: float = DEFAULT_GRACE,
        timeout: float = DEFAULT_TIMEOUT,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.on_idle = on_idle
        self.grace = grace
        self.timeout = timeout
        self.clock = clock
        self.clients: Dict[str, float] = {}
        self.ever_connected = False
        self.idle_since: Optional[float] = None
        self.fired = False
        self._lock = threading.Lock()
        self._stop = threading.Event()

    # -- events from the browser ------------------------------------------
    def heartbeat(self, client_id: str) -> int:
        with self._lock:
            self.clients[str(client_id)[:64]] = self.clock()
            self.ever_connected = True
            self.idle_since = None
            return len(self.clients)

    def goodbye(self, client_id: str) -> int:
        with self._lock:
            self.clients.pop(str(client_id)[:64], None)
            return len(self.clients)

    # -- periodic check --------------------------------------------------
    def check(self) -> bool:
        """Drop silent tabs; returns True (and calls on_idle once) when it is time to stop."""
        with self._lock:
            now = self.clock()
            for cid, seen in list(self.clients.items()):
                if now - seen > self.timeout:
                    del self.clients[cid]
            if not self.ever_connected or self.clients or self.fired:
                self.idle_since = None if self.clients else self.idle_since
                return False
            if self.idle_since is None:
                self.idle_since = now
                return False
            if now - self.idle_since < self.grace:
                return False
            self.fired = True
        self.on_idle()
        return True

    def start(self, interval: float = 1.0) -> threading.Thread:
        def loop():
            while not self._stop.wait(interval):
                if self.check():
                    return
        thread = threading.Thread(target=loop, name="macrolib-browser-watchdog", daemon=True)
        thread.start()
        return thread

    def stop(self):
        self._stop.set()


def run_gui_server(app, host: str, port: int, auto_exit: bool = True, grace: float = DEFAULT_GRACE,
                   timeout: float = DEFAULT_TIMEOUT) -> None:
    """
    Serve ``app`` until Ctrl+C or, with ``auto_exit``, until the last GUI tab is
    closed. Heartbeat requests are not written to the terminal log.
    """
    from werkzeug.serving import WSGIRequestHandler, make_server

    class QuietHandler(WSGIRequestHandler):
        def log_request(self, code="-", size="-"):
            if "/api/heartbeat" in self.path or "/api/goodbye" in self.path:
                return
            super().log_request(code, size)

    server = make_server(host, port, app, threaded=True, request_handler=QuietHandler)
    watchdog = None
    if auto_exit:
        def _stop():
            print("\nThe GUI tab was closed: stopping the server. (Use --keep-running to keep it alive.)", flush=True)
            threading.Thread(target=server.shutdown, daemon=True).start()

        watchdog = BrowserWatchdog(_stop, grace=grace, timeout=timeout)
        app.config["MACROLIB_WATCHDOG"] = watchdog
        watchdog.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        if watchdog:
            watchdog.stop()
        server.server_close()
