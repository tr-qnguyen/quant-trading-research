"""US exchange (NYSE) trading session for the us_session column.

Source: https://www.nyse.com/markets/hours-calendars (checked 2026-12-03).
shortcut: only covers 2026–2027, extend by hand after 2027 (out of range -> raises, never guesses).
"""
from datetime import date
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")
COVERED_YEARS = {2026, 2027}

NYSE_HOLIDAYS = {
    date(2026, 1, 1): "New Year's Day",
    date(2026, 1, 19): "Martin Luther King Jr. Day",
    date(2026, 2, 16): "Washington's Birthday",
    date(2026, 4, 3): "Good Friday",
    date(2026, 5, 25): "Memorial Day",
    date(2026, 6, 19): "Juneteenth",
    date(2026, 7, 3): "Independence Day (observed)",
    date(2026, 9, 7): "Labor Day",
    date(2026, 11, 26): "Thanksgiving Day",
    date(2026, 12, 25): "Christmas Day",
    date(2027, 1, 1): "New Year's Day",
    date(2027, 1, 18): "Martin Luther King Jr. Day",
    date(2027, 2, 15): "Washington's Birthday",
    date(2027, 3, 26): "Good Friday",
    date(2027, 5, 31): "Memorial Day",
    date(2027, 6, 18): "Juneteenth (observed)",
    date(2027, 7, 5): "Independence Day (observed)",
    date(2027, 9, 6): "Labor Day",
    date(2027, 11, 25): "Thanksgiving Day",
    date(2027, 12, 24): "Christmas Day (observed)",
}

# Early-close days at 13:00 New York
NYSE_EARLY_CLOSES = {
    date(2026, 11, 27): "Day after Thanksgiving",
    date(2026, 12, 24): "Christmas Eve",
    date(2027, 11, 26): "Day after Thanksgiving",
}

OPEN_MIN = 9 * 60 + 30


def us_session(index):
    """True when the (UTC) time falls within the NYSE session 9:30–16:00 New York (13:00 on early-close days).

    For bars, pass the bar OPEN time: a bar counts as "in session" only if the session was open when the bar started.
    """
    local = pd.DatetimeIndex(index).tz_convert(NY)
    outside = set(local.year) - COVERED_YEARS
    if outside:
        raise ValueError(f"NYSE calendar has no data for years {sorted(outside)} — add them to us_calendar.py")
    days = pd.Index(local.date)
    minutes = local.hour * 60 + local.minute
    close_min = np.where(days.isin(list(NYSE_EARLY_CLOSES)), 13 * 60, 16 * 60)
    ok = (local.day_of_week < 5) & ~days.isin(list(NYSE_HOLIDAYS)) & (minutes >= OPEN_MIN) & (minutes < close_min)
    return pd.Series(np.asarray(ok), index=index, name="us_session")


def next_ny_open(times):
    """First 09:30 New York wall-clock time strictly after each UTC time (any weekday; DST from the time zone)."""
    out = []
    for t in pd.DatetimeIndex(times).tz_convert(NY):
        c = pd.Timestamp(f"{t.date()} 09:30", tz=NY)
        out.append(c if c > t else pd.Timestamp(f"{(t + pd.Timedelta('1D')).date()} 09:30", tz=NY))
    return pd.DatetimeIndex(out).tz_convert("UTC")
