"""
Publication-date alignment (look-ahead bias prevention).

Monthly and quarterly series are dated at the *start* of their reference
period (BCB, FRED: IPCA for January 2024 is dated 2024-01-01) but only become
known after the period ends — IPCA for January is published around Feb 10.
Comparing them on their reference dates with daily data (e.g. the Selic rate)
therefore uses information that was not yet available ("look-ahead").

Rule used here: an observation becomes available ``lag`` business days
(Mon-Fri) after the *end* of its reference period. Daily series are not
shifted. Lags are approximations of the usual release calendars; series
without a specific lag get 0 (available at the end of the reference period).

The GUI (static/transforms.js) implements the same rule.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from macro_library.data.catalog import INDICATORS

# Business days after the end of the reference period until publication.
PUBLICATION_LAG_BD = {
    "IPCA": 10,             # ~10th-12th of the following month
    "IPCA_12M": 10,
    "IPCA_15": 15,          # conservative (IPCA-15 is released late in the reference month)
    "IPCA_15_12M": 15,
    "IGP_M": 1,             # end of month / first business day of the next
    "IBC_BR": 35,           # ~6-7 weeks after the reference month
    "CURRENT_ACCOUNT": 25,  # late in the following month
}

_PERIODIC = {"Monthly": "M", "Quarterly": "Q"}


def frequency_code(indicator_id: str) -> Optional[str]:
    """'M' / 'Q' for monthly / quarterly catalog series, None otherwise."""
    meta = INDICATORS.get(str(indicator_id).upper())
    return _PERIODIC.get(meta.frequency.value) if meta else None


def publication_lag_bd(indicator_id: str) -> Optional[int]:
    """Lag in business days after period end, or None for series that are not shifted (daily/unknown)."""
    if frequency_code(indicator_id) is None:
        return None
    return PUBLICATION_LAG_BD.get(str(indicator_id).upper(), 0)


def period_end(dates: pd.DatetimeIndex | pd.Series, freq: str) -> pd.DatetimeIndex:
    """Last calendar day of the month ('M') or quarter ('Q') containing each date."""
    idx = pd.DatetimeIndex(pd.to_datetime(dates)).normalize()
    periods = idx.to_period("Q" if freq == "Q" else "M")
    return periods.to_timestamp(how="end").normalize()


def publication_dates(dates, freq: str, lag_bd: int) -> pd.DatetimeIndex:
    """Date each observation becomes known: period end, then ``lag_bd`` Mon-Fri business days later."""
    ends = period_end(dates, freq)
    # roll the period end forward to a business day (counts as day 0), then add the lag
    shifted = np.busday_offset(ends.values.astype("datetime64[D]"), int(lag_bd), roll="forward")
    return pd.DatetimeIndex(shifted)


def to_publication_dates(
    df: pd.DataFrame,
    col: str,
    indicator_id: Optional[str] = None,
    lag_bd: Optional[int] = None,
) -> pd.DataFrame:
    """
    Return ``date`` + ``col`` with each observation moved to its publication
    date (unchanged for daily / unknown series). ``lag_bd`` overrides the
    default lag for this series.
    """
    key = indicator_id or col
    freq = frequency_code(key)
    out = df[["date", col]].dropna().copy()
    if freq is None or out.empty:
        return out
    lag = publication_lag_bd(key) if lag_bd is None else lag_bd
    out["date"] = publication_dates(out["date"], freq, lag)
    return out.drop_duplicates(subset="date", keep="last").sort_values("date").reset_index(drop=True)
