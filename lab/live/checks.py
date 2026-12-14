"""Live data validation for the pre-session dashboard (research/asset_data_model_review.md section G, rules V1-V11).
Pure functions: they report, never repair. A block whose checks fail is shown as a status with its reason, not as a
number (fail-closed). Nothing is forward-filled or set to zero.

Venue schedules:
- Binance USD-M perps: 24/7 (scheduled maintenance is not modelled; a gap is reported as missing bars).
- CME Globex equity index futures: Sunday 18:00 -> Friday 17:00 New York, daily halt 17:00-18:00, minus the holiday
  closures and early closes CME published for 2026-2027 (lab/data/cme_calendar.py, read 2026-12-08; entries after
  2026-12-22 are PROVISIONAL per CME). Outside that table the holiday schedule is NOT_VALIDATED and missing bars are
  reported, never assumed away.
- NYSE cash indices: weekdays minus `lab.data.us_calendar.NYSE_HOLIDAYS` (covers 2026-2027 only).
"""
import numpy as np
import pandas as pd

from lab.data import cme_calendar
from lab.data.quality import check_candles
from lab.data.us_calendar import NYSE_HOLIDAYS

NY = "America/New_York"
VALID, WARNING, INCOMPLETE, STALE, CLOSED, INSUFFICIENT = (
    "VALID", "WARNING", "INCOMPLETE CANDLE", "STALE DATA", "MARKET CLOSED", "INSUFFICIENT DATA")
FAILED = {INCOMPLETE, STALE, INSUFFICIENT}          # numbers of a block in one of these states are not shown
SEVERITY = [VALID, WARNING, CLOSED, INCOMPLETE, STALE, INSUFFICIENT]
DELAY_WARN_MIN, DELAY_FAIL_MIN = 15, 60


def worst(statuses):
    return max(statuses, key=SEVERITY.index) if statuses else VALID


def frame_problems(df, freq=None, warn_since=None):
    """V1/V8: time index (UTC, unique, increasing), on-grid opens, NaN, non-positive or inconsistent OHLC.
    Returns (fatal problems, warnings). Outliers (|r| > 10 robust z) are warnings only, because real crashes trigger
    them, and only those at or after warn_since (the bars that feed the displayed number) are reported."""
    iss = check_candles(df, freq)
    if freq:
        iss = iss[iss.check != "gap"]                  # gaps are judged against the venue schedule, see missing_bars
    fatal = iss[~iss.check.isin(["outlier"])]
    warn = iss[iss.check == "outlier"]
    if warn_since is not None:
        warn = warn[pd.to_datetime(warn.time, utc=True) >= warn_since]
    return ([f"{c}: {n}" for c, n in fatal.check.value_counts().items()],
            [f"{c}: {n}" for c, n in warn.check.value_counts().items()])


def drop_live_row(df, data_time, freq):
    """Yahoo appends the live, partial bar stamped at its data time (off the grid). Remove that one row; any other
    off-grid row is left in place so that frame_problems reports it (suspected time-zone shift)."""
    off = df.index != df.index.floor(freq)
    live = off & (df.index == data_time)
    return df[~live], int(live.sum())


def closed_bars(df, freq, data_time):
    """V3: a bar is closed only if open + freq <= the provider's data time (not the local clock: Yahoo lags)."""
    keep = df.index + pd.Timedelta(freq) <= data_time
    return df[keep], df[~keep]


def cme_open(t):
    """Globex schedule: regular hours minus the CME-published holiday closures and early closes of
    lab.data.cme_calendar (2025-12-30 .. 2028-01-02; outside that range only the regular schedule). t: tz-aware."""
    ny = pd.DatetimeIndex(np.atleast_1d(t)).tz_convert(NY)
    h = ny.hour + ny.minute / 60
    wd = ny.day_of_week
    closed = (wd == 5) | ((wd == 6) & (h < 18)) | ((wd == 4) & (h >= 17)) | ((h >= 17) & (h < 18))
    return ~(np.asarray(closed) | cme_calendar.in_closure(ny))


def expected_opens(start, end, freq, venue):
    """Open times of every bar the venue should print in [start, end) (bar open inside trading hours)."""
    grid = pd.date_range(pd.Timestamp(start).ceil(freq), pd.Timestamp(end), freq=freq, inclusive="left")
    if venue == "binance":
        return grid
    return grid[cme_open(grid)]


def missing_bars(index, start, end, freq, venue):
    exp = expected_opens(start, end, freq, venue)
    return exp.difference(index)


def nyse_sessions(first, last):
    """NYSE session dates (naive) between two dates, from NYSE_HOLIDAYS. Raises if a year is not covered."""
    years = set(range(pd.Timestamp(first).year, pd.Timestamp(last).year + 1))
    covered = {d.year for d in NYSE_HOLIDAYS}
    if not years <= covered:
        raise ValueError(f"NYSE holidays not known for {sorted(years - covered)}")
    days = pd.bdate_range(first, last)
    return days[~pd.Index(days.date).isin(list(NYSE_HOLIDAYS))]


def daily_window_gaps(dates, n, venue):
    """V7 for daily series: sessions missing among the last n bars' date span.
    dates: naive session dates of the closed bars. venue: 'binance' (every calendar day) or 'nyse'.
    Returns (missing dates, note). For NYSE before 2026 the holiday list is unknown -> note, no claim."""
    window = pd.DatetimeIndex(dates[-n:])
    if venue == "binance":
        exp = pd.date_range(window[0], window[-1], freq="D")
        return exp.difference(window), ""
    try:
        exp = nyse_sessions(window[0], window[-1])
    except ValueError as e:
        return pd.DatetimeIndex([]), f"gap check not possible: {e}"
    return exp.difference(window), ""


def expected_last_daily(session_day, venue):
    """Date of the last daily bar that should be closed before the current session date (naive)."""
    d = pd.Timestamp(session_day) - pd.Timedelta(days=1)
    if venue == "binance":
        return d
    while d.day_of_week >= 5 or d.date() in NYSE_HOLIDAYS:
        d -= pd.Timedelta(days=1)
    return d


def freshness(now, data_time, last_close, market_open, stale_min):
    """V4/V5: provider delay and age of the last closed bar. Returns (status, detail)."""
    delay = (now - data_time).total_seconds() / 60
    age = (data_time - last_close).total_seconds() / 60
    detail = f"provider data time {data_time:%Y-%m-%d %H:%M:%S} UTC, delay {delay:.1f} min, last closed bar ended {age:.1f} min before it"
    if not market_open:
        return CLOSED, detail
    if delay > DELAY_FAIL_MIN or age > stale_min:
        return STALE, detail
    if delay > DELAY_WARN_MIN:
        return WARNING, detail
    return VALID, detail


def basis_check(fut_close, cash_close, tol=0.005, n=20):
    """V10: futures / cash close ratio on the last common date vs the median of the n dates before it. Both series are
    indexed by naive session date. A jump beyond tol flags a contract switch or a bad print (WARNING only)."""
    ratio = (fut_close / cash_close).dropna()
    if len(ratio) < n + 1:
        return WARNING, f"basis check: only {len(ratio)} common dates"
    dev = ratio.iloc[-1] / ratio.iloc[-n - 1:-1].median() - 1
    detail = f"futures/cash ratio on {ratio.index[-1]:%Y-%m-%d} is {dev:+.2%} from its {n}-day median"
    return (WARNING if abs(dev) > tol else VALID), detail
