"""CME calendar facts (lab/data/cme_calendar.py) and how the dashboard uses them (lab/live/checks.py, presession.py).
Expected values are copied from the raw CME responses in data/raw/cme/ (retrieved 2026-12-08)."""
import pandas as pd

from lab.data import cme_calendar as cme
from lab.data.us_calendar import NYSE_HOLIDAYS
from lab.live import checks
from lab.live import presession as p

CT, NY = "America/Chicago", "America/New_York"


def ct(s):
    return pd.Timestamp(s, tz=CT)


def is_open(s):
    return bool(checks.cme_open(ct(s))[0])


# ---------------------------------------------------------------- expiry
def test_expiry_on_a_holiday_uses_cme_last_trade_day_not_third_friday():
    # third Friday of June 2027 is 18 Jun = Juneteenth (observed); CME lists last trade 17 Jun 2027
    assert p.third_friday(2027, 6) == pd.Timestamp("2027-06-18")
    assert cme.LAST_TRADE["M27"] == pd.Timestamp("2027-06-17")
    c = p.quarterly_contracts(pd.Timestamp("2027-06-17"), "MNQ")
    assert [x["code"] for x in c] == ["MNQU27", "MNQZ27"]          # M27 is not used on its last trading day
    c = p.quarterly_contracts(pd.Timestamp("2027-06-16"), "MES")
    assert c[0]["code"] == "MESM27" and c[0]["expiry"] == pd.Timestamp("2027-06-17")
    assert c[0]["expiry_source"].startswith("CME")


def test_regular_expiry_and_fallback_rule_is_labelled():
    c = p.quarterly_contracts(pd.Timestamp("2026-12-17"), "MNQ")
    assert c[0]["code"] == "MNQZ26" and c[0]["expiry"] == pd.Timestamp("2026-12-18")
    assert [x["code"] for x in p.quarterly_contracts(pd.Timestamp("2026-12-18"), "MNQ")] == ["MNQH27", "MNQM27"]
    far = p.quarterly_contracts(pd.Timestamp("2028-04-01"), "MNQ")       # beyond the CME table
    assert far[0]["code"] == "MNQM28" and "NOT_VALIDATED" in far[0]["expiry_source"]


def test_last_trade_days_are_cme_business_days():
    for code, d in cme.LAST_TRADE.items():
        assert d.day_of_week < 5 and d.date() not in NYSE_HOLIDAYS, code


# ---------------------------------------------------------------- sessions
def test_regular_schedule_unchanged():
    assert is_open("2026-12-07 15:59") and not is_open("2026-12-07 16:30") and is_open("2026-12-07 17:00")
    assert not is_open("2026-12-11 16:00") and not is_open("2026-12-12 10:00") and is_open("2026-12-13 17:00")


def test_shortened_session_christmas_eve_2026():
    assert is_open("2026-12-24 12:00") and not is_open("2026-12-24 12:15")
    assert not is_open("2026-12-24 17:30") and not is_open("2026-12-25 10:00")      # no evening reopen, Christmas
    assert is_open("2026-12-27 17:00")                                             # Sunday reopen


def test_thanksgiving_2026_halt_and_early_close():
    assert is_open("2026-11-26 11:45") and not is_open("2026-11-26 12:00") and is_open("2026-11-26 17:00")
    assert is_open("2026-11-27 12:00") and not is_open("2026-11-27 12:15")


def test_monday_holiday_halt_and_full_day_closures():
    assert is_open("2027-01-18 11:00") and not is_open("2027-01-18 13:00") and is_open("2027-01-18 17:00")
    assert not is_open("2026-12-31 17:30") and not is_open("2027-01-01 09:00")      # New Year 2027
    assert not is_open("2027-03-25 18:00") and not is_open("2027-03-26 09:00")      # Good Friday 2027
    assert is_open("2027-03-28 17:00")


def test_holiday_bars_are_not_expected_and_freshness_is_market_closed():
    start, end = pd.Timestamp("2026-12-24 11:00", tz=CT), pd.Timestamp("2026-12-24 14:00", tz=CT)
    assert len(checks.expected_opens(start, end, "15min", "cme")) == 5              # 11:00 .. 12:00 opens
    now = pd.Timestamp("2026-12-24 13:30", tz=CT).tz_convert("UTC")
    st, _ = checks.freshness(now, now - pd.Timedelta("10min"), ct("2026-12-24 12:15").tz_convert("UTC"),
                             bool(checks.cme_open(now)[0]), 45)
    assert st == checks.CLOSED


def test_trade_dates_without_session_match_nyse_holidays_2027():
    assert {d.date() for d in cme.NO_TRADE_DATES if d.year == 2027} == {d for d in NYSE_HOLIDAYS if d.year == 2027}


def test_unpublished_period_is_flagged_not_assumed():
    assert cme.coverage_note(pd.Timestamp("2027-06-01", tz="UTC")) == ""
    assert "NOT_VALIDATED" in cme.coverage_note(pd.Timestamp("2028-02-01", tz="UTC"))
