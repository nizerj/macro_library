"""
Local disk caching layer for time-series data using Parquet files.

Each time series entry can carry *coverage* metadata (``<key>.meta.json``):
the date range that was requested from the provider and when it was fetched.
Providers read with ``check_coverage=True`` so that a cache entry is only used
when it really covers the requested range and, for open-ended requests
("up to today"), is recent enough. Otherwise they refetch, and the new data is
merged with what was already cached.

If a refetch fails (e.g. no internet), providers fall back to whatever is
cached and emit a ``StaleCacheWarning`` instead of failing.
"""

from pathlib import Path
from typing import Optional, Tuple
import datetime
import json
import warnings
import pandas as pd
import polars as pl
from macro_library.config import get_cache_dir, CACHE_MAX_AGE_HOURS


class StaleCacheWarning(UserWarning):
    """Cached data was returned because refreshing it from the provider failed."""


def _to_day(value) -> Optional[pd.Timestamp]:
    if value is None or value == "":
        return None
    return pd.Timestamp(pd.to_datetime(value)).normalize()


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class CacheManager:
    """Manages persistent Parquet caching of time-series series."""

    def __init__(self, cache_dir: Optional[Path] = None, max_age_hours: Optional[float] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else get_cache_dir()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        hours = CACHE_MAX_AGE_HOURS if max_age_hours is None else max_age_hours
        self.max_age = datetime.timedelta(hours=float(hours))

    # ------------------------------------------------------------------
    # Storage primitives (overridden by the in-browser memory cache)
    # ------------------------------------------------------------------
    def _get_path(self, key: str) -> Path:
        clean_key = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in key)
        return self.cache_dir / f"{clean_key}.parquet"

    def _meta_path(self, key: str) -> Path:
        return self._get_path(key).with_suffix(".meta.json")

    def _read_frame(self, key: str) -> Optional[pd.DataFrame]:
        path = self._get_path(key)
        if not path.is_file():
            return None
        return pd.read_parquet(path)

    def _write_frame(self, key: str, df: pd.DataFrame) -> None:
        df.to_parquet(self._get_path(key), index=False)

    def _read_meta(self, key: str) -> Optional[dict]:
        path = self._meta_path(key)
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _write_meta(self, key: str, meta: Optional[dict]) -> None:
        path = self._meta_path(key)
        if meta is None:
            if path.is_file():
                path.unlink()
        else:
            path.write_text(json.dumps(meta), encoding="utf-8")

    def _delete(self, key: str) -> None:
        for path in (self._get_path(key), self._meta_path(key)):
            if path.is_file():
                path.unlink()

    # ------------------------------------------------------------------
    # Coverage
    # ------------------------------------------------------------------
    def coverage(self, key: str) -> Optional[dict]:
        """``{"start": "YYYY-MM-DD"|None, "end": "YYYY-MM-DD", "fetched_at": ISO}`` or None."""
        return self._read_meta(key)

    def covers(
        self,
        key: str,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
    ) -> bool:
        """
        True when the cached entry covers [start_date, end_date]:

        * start: the entry was fetched from the series beginning (start None)
          or from a date on/before ``start_date``;
        * end: ``end_date`` is on/before the covered end, or — for open-ended
          requests or ones beyond the covered end — the entry was fetched less
          than ``max_age`` ago (newer observations may have been published).
        """
        meta = self._read_meta(key)
        if not meta:
            return False
        try:
            cov_start = _to_day(meta.get("start"))
            cov_end = _to_day(meta.get("end"))
            fetched_at = datetime.datetime.fromisoformat(meta["fetched_at"])
        except (KeyError, TypeError, ValueError):
            return False

        req_start = _to_day(start_date)
        if cov_start is not None and (req_start is None or req_start < cov_start):
            return False

        req_end = _to_day(end_date)
        if req_end is not None and cov_end is not None and req_end <= cov_end:
            return True
        return _utcnow() - fetched_at <= self.max_age

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def has(self, key: str) -> bool:
        return self._read_frame(key) is not None

    def get(
        self,
        key: str,
        start_date: Optional[str | datetime.date] = None,
        end_date: Optional[str | datetime.date] = None,
        as_polars: bool = False,
        check_coverage: bool = False,
    ) -> Optional[pd.DataFrame | pl.DataFrame]:
        """
        Retrieve cached data filtered to [start_date, end_date].

        With ``check_coverage=True`` returns None unless the entry covers the
        requested range and is fresh enough (see ``covers``). Without it, any
        cached data is returned (legacy behaviour, used as offline fallback).
        """
        if check_coverage and not self.covers(key, start_date, end_date):
            return None
        try:
            df = self._read_frame(key)
            if df is None:
                return None
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"])
                df = df.sort_values("date")
            elif not isinstance(df.index, pd.DatetimeIndex):
                # Check if index is date
                try:
                    df.index = pd.to_datetime(df.index)
                    df = df.sort_index()
                except Exception:
                    pass

            if start_date or end_date:
                if "date" in df.columns:
                    if start_date:
                        df = df[df["date"] >= pd.to_datetime(start_date)]
                    if end_date:
                        df = df[df["date"] <= pd.to_datetime(end_date)]
                elif isinstance(df.index, pd.DatetimeIndex):
                    if start_date:
                        df = df[df.index >= pd.to_datetime(start_date)]
                    if end_date:
                        df = df[df.index <= pd.to_datetime(end_date)]

            if as_polars:
                return pl.from_pandas(df.reset_index() if isinstance(df.index, pd.DatetimeIndex) else df)
            return df
        except Exception:
            return None

    def put(
        self,
        key: str,
        data: pd.DataFrame | pl.DataFrame,
        covers: Optional[Tuple[Optional[str | datetime.date], Optional[str | datetime.date]]] = None,
    ) -> None:
        """
        Save series to the cache.

        ``covers=(start, end)`` is the range that was *requested* from the
        provider (None start = from the series beginning, None end = up to
        today). When given, the data is merged with an overlapping cached
        range and coverage metadata is recorded. Without it, the entry is
        overwritten and carries no coverage (legacy behaviour).
        """
        if isinstance(data, pl.DataFrame):
            df_new = data.to_pandas()
        else:
            df_new = data.copy()

        # If data is indexed by DatetimeIndex, move to column or keep
        if isinstance(df_new.index, pd.DatetimeIndex) and "date" not in df_new.columns:
            df_new = df_new.reset_index().rename(columns={"index": "date"})

        if covers is None:
            self._write_frame(key, df_new)
            self._write_meta(key, None)
            return

        today = pd.Timestamp.today().normalize()
        new_start = _to_day(covers[0])
        new_end = _to_day(covers[1])
        new_end = today if new_end is None or new_end > today else new_end
        now = _utcnow()
        meta = {"start": new_start, "end": new_end, "fetched_at": now}

        old_meta = self._read_meta(key)
        old_df = self._read_frame(key) if old_meta else None
        if old_meta and old_df is not None and "date" in old_df.columns and "date" in df_new.columns:
            try:
                old_start = _to_day(old_meta.get("start"))
                old_end = _to_day(old_meta.get("end"))
                old_fetched = datetime.datetime.fromisoformat(old_meta["fetched_at"])
            except (KeyError, TypeError, ValueError):
                old_start = old_end = old_fetched = None

            one_day = pd.Timedelta(days=1)
            overlaps = (
                old_end is not None
                and (new_start is None or new_start <= old_end + one_day)
                and (old_start is None or old_start <= new_end + one_day)
            )
            if overlaps:
                old_df = old_df.copy()
                old_df["date"] = pd.to_datetime(old_df["date"])
                df_new["date"] = pd.to_datetime(df_new["date"])
                df_new = (
                    pd.concat([old_df, df_new], ignore_index=True)
                    .drop_duplicates(subset="date", keep="last")
                    .sort_values("date")
                    .reset_index(drop=True)
                )
                meta["start"] = None if (old_start is None or new_start is None) else min(old_start, new_start)
                if old_end > new_end:
                    # The newest part of the data still dates from the older fetch
                    meta["end"], meta["fetched_at"] = old_end, old_fetched

        self._write_frame(key, df_new)
        self._write_meta(key, {
            "start": meta["start"].strftime("%Y-%m-%d") if meta["start"] is not None else None,
            "end": meta["end"].strftime("%Y-%m-%d"),
            "fetched_at": meta["fetched_at"].isoformat(),
        })

    def stale_fallback(
        self,
        key: str,
        start_date,
        end_date,
        as_polars: bool,
        error: Exception,
        label: str,
    ):
        """
        Called by providers when a refresh failed: return any cached data for
        the range (with a StaleCacheWarning) or re-raise ``error``.
        """
        stale = self.get(key, start_date=start_date, end_date=end_date, as_polars=as_polars)
        if stale is not None and len(stale) > 0:
            warnings.warn(
                f"{label}: refresh failed ({error}); using cached data, which may be incomplete or outdated.",
                StaleCacheWarning,
                stacklevel=3,
            )
            return stale
        raise error

    def clear(self, key: Optional[str] = None) -> None:
        """Clear cache for a specific key or all keys."""
        if key:
            self._delete(key)
        else:
            for p in self.cache_dir.glob("*.parquet"):
                p.unlink()
            for p in self.cache_dir.glob("*.meta.json"):
                p.unlink()
