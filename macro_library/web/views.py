"""
Saved combinations ("views") of the GUI, persisted on disk by the local server.

A view is what the user saved from the chart, e.g. *Real Interest Rate* =
Selic Over minus 12-month IPCA: the series, their colours / axes /
transformations, the chart settings and a snapshot of the plotted values.
The browser keeps a copy in its own storage; when the GUI runs through
``macro-lib gui`` the list is also kept in a JSON file, so it survives a
port change, another browser, or opening index.html from disk while the
server runs.

File: ``macrolib_saved_views.json`` in the folder where the GUI was started
(``MACRO_LIB_VIEWS_FILE`` overrides it).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List

VIEWS_FORMAT = "macro_library.saved_views"
VIEWS_FILENAME = "macrolib_saved_views.json"
MAX_BYTES = 25 * 1024 * 1024


def default_views_file() -> Path:
    return Path(os.environ.get("MACRO_LIB_VIEWS_FILE", VIEWS_FILENAME))


def validate_views(views) -> List[dict]:
    if not isinstance(views, list):
        raise ValueError("'views' must be a list.")
    clean = []
    for v in views:
        if not isinstance(v, dict) or not str(v.get("id", "")).strip() or not str(v.get("name", "")).strip():
            raise ValueError("Every saved combination needs an 'id' and a 'name'.")
        clean.append(v)
    return clean


def load_views(path: Path | str | None = None) -> List[dict]:
    path = Path(path) if path else default_views_file()
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    views = payload.get("views") if isinstance(payload, dict) else payload
    try:
        return validate_views(views or [])
    except ValueError:
        return []


def save_views(views, path: Path | str | None = None) -> Path:
    path = Path(path) if path else default_views_file()
    views = validate_views(views)
    text = json.dumps({"format": VIEWS_FORMAT, "format_version": 1, "views": views}, ensure_ascii=False, indent=1)
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("The saved combinations are too large (over 25 MB).")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    return path
