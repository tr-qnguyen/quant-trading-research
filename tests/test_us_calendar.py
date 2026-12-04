import pandas as pd
import pytest

from lab.data.us_calendar import us_session


def at(*times):
    return us_session(pd.DatetimeIndex(times, tz="UTC")).tolist()


def test_winter_regular_day():
    # 2026-01-12 Monday, winter time: NY = UTC-5 -> 9:30 NY = 14:30 UTC, 16:00 NY = 21:00 UTC
    assert at("2026-01-12 14:00", "2026-01-12 14:30", "2026-01-12 20:59", "2026-01-12 21:00") == \
        [False, True, True, False]


def test_summer_regular_day():
    # 2026-07-06 Monday, summer time: NY = UTC-4 -> 9:30 NY = 13:30 UTC, 16:00 NY = 20:00 UTC
    assert at("2026-07-06 13:29", "2026-07-06 13:30", "2026-07-06 19:59", "2026-07-06 20:00") == \
        [False, True, True, False]


def test_holiday_and_weekend():
    assert at("2026-01-19 15:00", "2026-01-17 15:00", "2027-12-24 15:00") == [False, False, False]


def test_early_close():
    # 2026-11-27 (after Thanksgiving) closes 13:00 NY = 18:00 UTC
    assert at("2026-11-27 17:59", "2026-11-27 18:00") == [True, False]


def test_hourly_candle_counts_by_open_time():
    # 1h bar opening 13:00 UTC in summer = 9:00 NY -> before session; 14:00 UTC bar = 10:00 NY -> in session
    assert at("2026-07-06 13:00", "2026-07-06 14:00") == [False, True]


def test_year_outside_calendar_raises():
    with pytest.raises(ValueError):
        at("2028-03-01 15:00")
