"""
Data backlog: a portable snapshot of catalog time series, for offline use.

Layout (identical whether produced by the terminal commands or by the GUI's
"Run and save" button; only the folder name differs)::

    data_backlog_python/       # terminal (macro-lib fetch / backlog); the GUI writes data_backlog/
        manifest.json          # format, dates, one entry per series
        README.txt             # short description
        series/<ID>.csv        # "date,value" rows, ISO dates, '.' decimals

The terminal commands keep ``data_backlog_python/`` up to date: every
``macro-lib fetch`` / ``macro-lib backlog`` merges what it downloaded into it.
``macro-lib backlog`` also packs it as ``data_backlog_python.zip`` (or
``.tar.gz``). The GUI imports the archive or the folder (no internet or Python
needed) and serves the series from it.
"""

from __future__ import annotations

import datetime
import io
import json
import os
import tarfile
import zipfile
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from macro_library import __version__
from macro_library.data.catalog import INDICATORS

BACKLOG_DIRNAME = "data_backlog"                 # written by the GUI
PYTHON_BACKLOG_DIRNAME = "data_backlog_python"   # written by the terminal commands
DEMO_SUFFIX = "_demo"                            # demo (synthetic) data never mixes with real data
MANIFEST_NAME = "manifest.json"
README_NAME = "README.txt"
FORMAT_NAME = "macro_library.data_backlog"
FORMAT_VERSION = 1
ARCHIVE_FORMATS = ("zip", "tar.gz")

README_TEXT = """\
Data backlog - time series exported by macro_library / MacroSeries Studio

manifest.json   list of series: id, name, source, unit, status, date range and file
series/*.csv    one series per file: columns date (YYYY-MM-DD) and value (dot decimal)

To use it without internet: open the GUI (index.html or `macro-lib gui`) and click
"Import backlog" (choose the .zip / .tar.gz) or "Import folder" (choose this folder).
"""


def backlog_indicator_ids() -> List[str]:
    """Catalog ids that are single time series (what a backlog contains)."""
    from macro_library.web.api import NON_TIMESERIES

    return [k for k in INDICATORS if k not in NON_TIMESERIES]


def series_filename(series_id: str) -> str:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in series_id)
    return f"series/{safe}.csv"


def records_to_csv(records: Iterable[dict]) -> str:
    lines = ["date,value"]
    for r in records:
        lines.append(f"{r['date']},{float(r['value'])!r}")
    return "\n".join(lines) + "\n"


def run_backlog(
    engine,
    start: Optional[str] = None,
    end: Optional[str] = None,
    ids: Optional[Iterable[str]] = None,
    progress: Optional[Callable[[int, int, str, dict], None]] = None,
    generator: str = "macro-lib backlog (CLI)",
) -> Tuple[dict, Dict[str, List[dict]]]:
    """
    Download every series (or ``ids``) through the library's ``DataEngine``.

    Returns ``(manifest, {id: records})``; failures are recorded per series in
    the manifest (``status`` = ok | empty | error) instead of aborting the run.
    """
    from macro_library.web.api import ApiError, indicator_payload, indicator_to_dict

    targets = [str(i).upper() for i in ids] if ids else backlog_indicator_ids()
    entries, data = [], {}
    for n, sid in enumerate(targets, start=1):
        entry = {"id": sid, "file": None, "status": "error", "count": 0, "first": None, "last": None, "error": None}
        meta = INDICATORS.get(sid)
        entry["metadata"] = indicator_to_dict(meta) if meta else {"id": sid, "name": sid}
        try:
            body = indicator_payload(engine, sid, start, end)
            records = body["data"]
            if records:
                entry.update(status="ok", file=series_filename(sid), count=len(records),
                             first=records[0]["date"], last=records[-1]["date"])
                data[sid] = records
            else:
                entry["status"] = "empty"
            if body.get("warnings"):
                entry["warnings"] = body["warnings"]
        except ApiError as e:
            entry["error"] = e.message
        except Exception as e:  # keep going: one bad series must not abort the backlog
            entry["error"] = str(e)
        entries.append(entry)
        if progress:
            progress(n, len(targets), sid, entry)

    manifest = {
        "format": FORMAT_NAME,
        "format_version": FORMAT_VERSION,
        "created_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        "generator": f"{generator} / macro_library {__version__}",
        "start": start,
        "end": end,
        "series": entries,
    }
    return manifest, data


def _members(manifest: dict, data: Dict[str, List[dict]], root: str = BACKLOG_DIRNAME) -> List[Tuple[str, bytes]]:
    members = [
        (f"{root}/{MANIFEST_NAME}", json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8")),
        (f"{root}/{README_NAME}", README_TEXT.encode("utf-8")),
    ]
    for entry in manifest["series"]:
        if entry.get("file") and entry["id"] in data:
            members.append((f"{root}/{entry['file']}", records_to_csv(data[entry["id"]]).encode("utf-8")))
    return members


def write_backlog(
    manifest: dict,
    data: Dict[str, List[dict]],
    out_dir: str | Path = ".",
    fmt: str = "zip",
    overwrite: bool = False,
    root: str = BACKLOG_DIRNAME,
) -> Path:
    """
    Write ``<root>.zip`` / ``<root>.tar.gz`` (fmt "zip" / "tar.gz") or the plain
    ``<root>/`` folder (fmt "dir") into ``out_dir``. ``root`` defaults to data_backlog.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    members = _members(manifest, data, root)

    if fmt == "dir":
        target = out_dir / root
        if target.exists() and any(target.iterdir()) and not overwrite:
            raise FileExistsError(f"{target} already exists and is not empty (use overwrite=True / --force).")
        for name, payload in members:
            path = out_dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        return target

    if fmt not in ARCHIVE_FORMATS:
        raise ValueError(f"Unknown backlog format '{fmt}'. Use one of: zip, tar.gz, dir.")
    target = out_dir / f"{root}.{fmt}"
    if target.exists() and not overwrite:
        raise FileExistsError(f"{target} already exists (use overwrite=True / --force).")
    _pack(members, target, fmt, root)
    return target


def _pack(members: List[Tuple[str, bytes]], target: Path, fmt: str, root: str) -> None:
    tmp = target.with_name(target.name + ".part")
    if fmt == "zip":
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{root}/", b"")
            zf.writestr(f"{root}/series/", b"")
            for name, payload in members:
                zf.writestr(name, payload)
    else:
        with tarfile.open(tmp, "w:gz") as tf:
            for dirname in (root, f"{root}/series"):
                info = tarfile.TarInfo(dirname)
                info.type, info.mode = tarfile.DIRTYPE, 0o755
                tf.addfile(info)
            for name, payload in members:
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(payload), 0o644
                tf.addfile(info, io.BytesIO(payload))
    tmp.replace(target)


# ---------------------------------------------------------------------------
# data_backlog_python: the persistent backlog kept by the terminal commands
# ---------------------------------------------------------------------------
def default_python_backlog_dir(demo: bool = False) -> Path:
    """
    ``data_backlog_python`` in the current folder (``MACRO_LIB_BACKLOG_DIR``
    overrides the parent folder). Demo runs use ``data_backlog_python_demo``.
    """
    parent = Path(os.environ.get("MACRO_LIB_BACKLOG_DIR", "."))
    return parent / (PYTHON_BACKLOG_DIRNAME + (DEMO_SUFFIX if demo else ""))


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _as_frame(values) -> pd.DataFrame:
    """records [{date, value}] or a DataFrame (date + one value column) -> DataFrame[date, value]."""
    if isinstance(values, pd.DataFrame):
        cols = [c for c in values.columns if c != "date"]
        df = pd.DataFrame({"date": pd.to_datetime(values["date"]), "value": pd.to_numeric(values[cols[0]], errors="coerce")})
    else:
        df = pd.DataFrame(list(values), columns=["date", "value"])
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna().drop_duplicates(subset="date", keep="last").sort_values("date").reset_index(drop=True)


def _frame_to_records(df: pd.DataFrame) -> List[dict]:
    return [{"date": d.strftime("%Y-%m-%d"), "value": float(v)} for d, v in zip(df["date"], df["value"])]


def update_backlog_dir(
    target_dir: str | Path,
    data: Dict[str, object],
    entries: Optional[Dict[str, dict]] = None,
    generator: str = "macro-lib (terminal)",
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> dict:
    """
    Merge downloaded series into a backlog folder (created if missing).

    ``data``: ``{id: records or DataFrame}``; new observations are merged with
    the CSV already there (same date: the new value wins). ``entries``: manifest
    entries from ``run_backlog`` (failures included); a failed download never
    removes data that is already in the folder (it is noted as ``last_error``).
    Returns the updated manifest.
    """
    from macro_library.web.api import indicator_to_dict

    target = Path(target_dir)
    (target / "series").mkdir(parents=True, exist_ok=True)
    manifest_path = target / MANIFEST_NAME
    manifest = None
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except ValueError:
            manifest = None
        if manifest is not None and manifest.get("format") != FORMAT_NAME:
            raise ValueError(f"{target} exists but is not a data backlog folder ({MANIFEST_NAME} has another format).")
    if manifest is None:
        manifest = {"format": FORMAT_NAME, "format_version": FORMAT_VERSION, "created_at": _utc_now(),
                    "start": start, "end": end, "series": []}

    now = _utc_now()
    by_id = {e["id"]: e for e in manifest.get("series", [])}
    for sid, values in data.items():
        new = _as_frame(values)
        if new.empty:
            continue
        path = target / series_filename(sid)
        if path.is_file():
            old = pd.read_csv(path, parse_dates=["date"])
            new = (pd.concat([old, new], ignore_index=True)
                   .drop_duplicates(subset="date", keep="last").sort_values("date").reset_index(drop=True))
        tmp = path.with_name(path.name + ".part")
        tmp.write_text(records_to_csv(_frame_to_records(new)), encoding="utf-8")
        tmp.replace(path)
        entry = by_id.get(sid, {"id": sid})
        meta = INDICATORS.get(sid)
        extra = (entries or {}).get(sid, {})
        entry.update({
            "file": series_filename(sid), "status": "ok", "count": int(len(new)),
            "first": new["date"].iloc[0].strftime("%Y-%m-%d"), "last": new["date"].iloc[-1].strftime("%Y-%m-%d"),
            "error": None, "updated_at": now,
            "metadata": extra.get("metadata") or (indicator_to_dict(meta) if meta else entry.get("metadata", {"id": sid, "name": sid})),
        })
        entry.pop("last_error", None)
        if extra.get("warnings"):
            entry["warnings"] = extra["warnings"]
        by_id[sid] = entry

    for sid, extra in (entries or {}).items():
        if sid in data and by_id.get(sid, {}).get("updated_at") == now:
            continue
        existing = by_id.get(sid)
        if existing and existing.get("status") == "ok":
            existing["last_error"] = extra.get("error") or extra.get("status")
            existing["last_attempt"] = now
        else:
            by_id[sid] = {**extra, "last_attempt": now}

    order = {k: i for i, k in enumerate(INDICATORS)}
    manifest["series"] = sorted(by_id.values(), key=lambda e: (order.get(e["id"], len(order)), e["id"]))
    manifest["updated_at"] = now
    manifest["generator"] = f"{generator} / macro_library {__version__}"
    if start and (not manifest.get("start") or start < manifest["start"]):
        manifest["start"] = start

    tmp = manifest_path.with_name(MANIFEST_NAME + ".part")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(manifest_path)
    (target / README_NAME).write_text(README_TEXT, encoding="utf-8")
    return manifest


def pack_backlog_dir(backlog_dir: str | Path, fmt: str = "zip") -> Path:
    """Pack a backlog folder as ``<folder>.zip`` / ``<folder>.tar.gz`` next to it (replacing an old one)."""
    if fmt not in ARCHIVE_FORMATS:
        raise ValueError(f"Unknown archive format '{fmt}'. Use zip or tar.gz.")
    src = Path(backlog_dir)
    root = src.name
    members = [(f"{root}/{f.relative_to(src).as_posix()}", f.read_bytes())
               for f in sorted(src.rglob("*")) if f.is_file() and not f.name.endswith(".part")]
    target = src.parent / f"{root}.{fmt}"
    _pack(members, target, fmt, root)
    return target


def read_backlog(path: str | Path) -> Tuple[dict, Dict[str, pd.DataFrame]]:
    """Read a backlog (.zip, .tar.gz/.tgz or folder) into ``(manifest, {id: DataFrame[date, value]})``."""
    path = Path(path)
    files: Dict[str, bytes] = {}
    if path.is_dir():
        for f in path.rglob("*"):
            if f.is_file():
                files[f.relative_to(path.parent).as_posix()] = f.read_bytes()
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            files = {n: zf.read(n) for n in zf.namelist() if not n.endswith("/")}
    else:
        with tarfile.open(path, "r:*") as tf:
            for m in tf.getmembers():
                if m.isfile():
                    files[m.name] = tf.extractfile(m).read()

    manifest_name = next((n for n in files if n.rsplit("/", 1)[-1] == MANIFEST_NAME), None)
    if manifest_name is None:
        raise ValueError(f"{path} is not a data backlog (no {MANIFEST_NAME}).")
    base = manifest_name[: -len(MANIFEST_NAME)]
    manifest = json.loads(files[manifest_name].decode("utf-8"))

    frames = {}
    for entry in manifest.get("series", []):
        name = base + entry["file"] if entry.get("file") else None
        if name and name in files:
            frames[entry["id"]] = pd.read_csv(io.BytesIO(files[name]), parse_dates=["date"])
    return manifest, frames
