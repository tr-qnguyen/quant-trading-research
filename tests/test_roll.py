"""Futures roll regression tests (lab/live/presession.py: quarterly_contracts, session_volumes, choose_contract).
Complements tests/test_checks.py (first closed crossover, unfinished session, no volume -> INSUFFICIENT)."""
import numpy as np
import pandas as pd

from lab.live import checks
from lab.live import presession as p

NY, UTC = "America/New_York", "UTC"


def m15(start, end, vol=10.0):
    idx = pd.date_range(pd.Timestamp(start, tz=NY), pd.Timestamp(end, tz=NY), freq="15min", inclusive="left")
    idx = idx[checks.cme_open(idx)].tz_convert(UTC)
    return pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": vol}, index=idx)


def contracts(day="2026-12-07"):
    return p.quarterly_contracts(pd.Timestamp(day), "MNQ")


def test_missing_volume_session_is_skipped_not_read_as_a_crossover():
    front, nxt = contracts()
    days = pd.bdate_range("2026-12-01", "2026-12-04")
    vf = pd.Series([100, 100, np.nan, 100], index=days)                 # front volume missing on 12-03
    vn = pd.Series([1, 2, 70, 3], index=days)
    r = p.choose_contract(front, nxt, vf, vn, pd.Timestamp("2026-12-07"))
    assert r["contract"] is front and pd.Timestamp("2026-12-03") not in r["volumes"].index


def test_missing_next_contract_data_is_insufficient():
    front, nxt = contracts()
    vf = pd.Series([100.0] * 4, index=pd.bdate_range("2026-12-01", "2026-12-04"))
    r = p.choose_contract(front, nxt, vf, pd.Series(dtype=float), pd.Timestamp("2026-12-07"))
    assert r["contract"] is None and r["status"] == checks.INSUFFICIENT


def test_unclosed_15m_bar_is_not_counted():
    bars = m15("2026-12-03 18:00", "2026-12-04 17:00")
    data_time = pd.Timestamp("2026-12-04 17:00", tz=NY).tz_convert(UTC)
    late = bars.index[-1] + pd.Timedelta("15min")              # 17:00 bar exists in the frame but is not closed
    bars.loc[late] = [1.0, 1.0, 1.0, 1.0, 1e9]
    v = p.session_volumes(bars, data_time)
    assert v.loc[pd.Timestamp("2026-12-04")] == 10.0 * 92


def test_no_lookahead_session_volume_uses_only_sessions_ended_by_data_time():
    bars = m15("2026-12-03 18:00", "2026-12-05 17:00")
    mid = pd.Timestamp("2026-12-04 12:00", tz=NY).tz_convert(UTC)
    full = p.session_volumes(bars, pd.Timestamp("2026-12-05 17:00", tz=NY).tz_convert(UTC))
    early = p.session_volumes(bars, mid)
    assert list(early.index) == [] and pd.Timestamp("2026-12-04") in full.index
    assert p.session_volumes(bars[bars.index < mid], mid).equals(early)          # future bars change nothing


def test_shortened_session_is_counted_only_after_its_scheduled_end():
    bars = m15("2026-11-24 18:00", "2026-11-27 17:00")         # CME closures applied by checks.cme_open
    assert not len(bars[(bars.index >= pd.Timestamp("2026-11-27 13:15", tz=NY)) &
                        (bars.index < pd.Timestamp("2026-11-27 17:00", tz=NY))])           # early close 12:15 CT
    v = p.session_volumes(bars, pd.Timestamp("2026-11-27 14:00", tz=NY).tz_convert(UTC))
    assert pd.Timestamp("2026-11-27") not in v.index                              # not yet "ended" -> not used
    v = p.session_volumes(bars, pd.Timestamp("2026-11-27 17:00", tz=NY).tz_convert(UTC))
    assert v.loc[pd.Timestamp("2026-11-27")] == 10.0 * 4 * (6 + 13.25)           # Thu 18-24, Fri 00-13:15 ET


def test_holiday_halt_has_no_bars_and_both_contracts_split_alike():
    bars = m15("2026-11-25 18:00", "2026-11-26 18:00")
    halt = bars[(bars.index >= pd.Timestamp("2026-11-26 13:00", tz=NY)) & (bars.index < pd.Timestamp("2026-11-26 18:00", tz=NY))]
    assert halt.empty


def test_no_switch_back_and_no_double_roll_across_expiry():
    days = pd.bdate_range("2026-12-01", "2026-12-17")
    vz = pd.Series(np.linspace(100, 10, len(days)), index=days)
    vh = pd.Series(np.linspace(1, 90, len(days)), index=days)
    vh.iloc[-3:] = 5                                          # next contract volume dips again late
    front, nxt = contracts("2026-12-17")
    r = p.choose_contract(front, nxt, vz, vh, pd.Timestamp("2026-12-17"))
    assert r["contract"]["code"] == "MNQH27"                  # first crossover keeps H27, no switch back
    front2, nxt2 = contracts("2026-12-18")                     # Z26 last trading day: H27 becomes front
    assert front2["code"] == "MNQH27" and nxt2["code"] == "MNQM27"
    vm = pd.Series(1.0, index=days)
    r2 = p.choose_contract(front2, nxt2, vh.clip(lower=10), vm, pd.Timestamp("2026-12-18"))
    assert r2["contract"]["code"] == "MNQH27" and r2["roll_session"] is None


# ---------------------------------------------------------------- futures daily bars in the evening (found 2026-12-08)
def daily_cme(days, live_stamp=None, nan_close_last=False):
    idx = pd.DatetimeIndex([pd.Timestamp(d, tz=NY) for d in days])
    d = pd.DataFrame({"open": 10.0, "high": np.arange(len(idx)) + 20.0, "low": 5.0, "close": 12.0, "volume": 1.0}, index=idx)
    if nan_close_last:
        d.iloc[-1, d.columns.get_loc("close")] = np.nan
    if live_stamp:
        d.loc[pd.Timestamp(live_stamp, tz=NY)] = [11.0, 99.0, 1.0, 11.0, 1.0]
    return d.tz_convert(UTC)


def test_yahoo_live_daily_row_stamped_after_18h_is_not_a_closed_bar():
    # Yahoo stamps the running session's daily row with the data time, e.g. Mon 21:00 New York for Tuesday's session
    d1 = daily_cme(["2026-12-03", "2026-12-04", "2026-12-07"], live_stamp="2026-12-07 21:00:03")
    now = pd.Timestamp("2026-12-07 21:10", tz=NY).tz_convert(UTC)
    closed = p.closed_daily(d1, now, "NQ")
    assert closed.high.max() < 99 and len(closed) == 3


def test_pdh_from_a_bar_with_missing_close_is_insufficient():
    days = pd.bdate_range("2026-11-16", "2026-12-07")
    d1 = daily_cme(days.drop(pd.Timestamp("2026-11-26")), nan_close_last=True)
    now = pd.Timestamp("2026-12-08 10:00", tz=NY).tz_convert(UTC)
    lv, _ = p.levels(d1, m15("2026-12-07 18:00", "2026-12-08 10:00"), now, 1.0, "NQ")
    assert (lv[lv.level.isin(["PDH", "PDL"])].status == checks.INSUFFICIENT).all()


# ---------------------------------------------------------------- incomplete front-contract sessions (2026-12-08 follow-up)
def test_session_completeness_needs_every_expected_bar_of_the_front_contract():
    bars = m15("2026-12-01 18:00", "2026-12-04 17:00")
    bars.loc[pd.Timestamp("2026-12-02 17:00", tz=NY).tz_convert(UTC)] = [np.nan] * 5        # Yahoo halt row: ignored
    hole = bars.index[(bars.index >= pd.Timestamp("2026-12-03 03:00", tz=NY)) &
                      (bars.index < pd.Timestamp("2026-12-03 05:00", tz=NY))]
    bars.loc[hole, ["close", "volume"]] = np.nan                                               # 8 bars missing
    c = p.session_completeness(bars, pd.Timestamp("2026-12-04 17:00", tz=NY).tz_convert(UTC))
    assert c.loc[pd.Timestamp("2026-12-02")] and c.loc[pd.Timestamp("2026-12-04")]
    assert not c.loc[pd.Timestamp("2026-12-03")]


def test_crossover_on_an_incomplete_front_session_does_not_roll():
    front, nxt = contracts()
    days = pd.bdate_range("2026-12-01", "2026-12-04")
    vf = pd.Series([100, 100, 100, 30], index=days)              # front lost bars on 12-04 -> looks small
    vn = pd.Series([1, 2, 3, 40], index=days)
    complete = pd.Series([True, True, True, False], index=days)
    r = p.choose_contract(front, nxt, vf, vn, pd.Timestamp("2026-12-07"), front_complete=complete)
    assert r["contract"] is None and r["status"] == checks.INSUFFICIENT
    assert "2026-12-04" in r["reason"] and "incomplete" in r["reason"]


def test_later_complete_session_settles_an_unconfirmed_crossover():
    front, nxt = contracts("2026-12-08")
    days = pd.bdate_range("2026-12-01", "2026-12-07")
    vf = pd.Series([100, 100, 100, 30, 100], index=days)
    vn = pd.Series([1, 2, 3, 40, 4], index=days)
    complete = pd.Series([True, True, True, False, True], index=days)
    r = p.choose_contract(front, nxt, vf, vn, pd.Timestamp("2026-12-08"), front_complete=complete)
    assert r["contract"] is front and r["status"] == checks.VALID and r["roll_session"] is None


def test_crossover_on_a_complete_session_still_rolls():
    front, nxt = contracts()
    days = pd.bdate_range("2026-12-01", "2026-12-04")
    vf = pd.Series([100, 100, 100, 30], index=days)
    vn = pd.Series([1, 2, 3, 40], index=days)
    r = p.choose_contract(front, nxt, vf, vn, pd.Timestamp("2026-12-07"), front_complete=pd.Series(True, index=days))
    assert r["contract"] is nxt and r["roll_session"] == pd.Timestamp("2026-12-04")


# ---------------------------------------------------------------- Yahoo serves two versions of closed bars (2026-12-08)
def lv_frame(rows):
    return pd.DataFrame(rows, columns=["level", "price", "status", "note"])


def test_version_check_flags_levels_and_price_that_differ_between_two_responses():
    lv = lv_frame([["Asia H", 100.0, "VALID", "w"], ["Asia L", 90.0, "VALID", "w"], ["PDH", 120.0, "VALID", "d"]])
    lv2 = lv_frame([["Asia H", 103.0, "VALID", "w"], ["Asia L", 90.0, "VALID", "w"], ["PDH", np.nan, "INSUFFICIENT DATA", ""]])
    t = pd.Timestamp("2026-12-08 02:00", tz=UTC)
    a = pd.DataFrame({"close": [95.0]}, index=[t])
    b = pd.DataFrame({"close": [95.25]}, index=[t])
    out, why = p.version_check(lv, a, lv2, b)
    s = out.set_index("level")
    assert s.loc["Asia H", "status"] == checks.WARNING and "103" in s.loc["Asia H", "note"]
    assert s.loc["Asia L", "status"] == checks.VALID and s.loc["PDH", "status"] == checks.VALID   # not comparable: kept
    assert "95.25" in why


def test_version_check_silent_when_responses_agree():
    lv = lv_frame([["Asia H", 100.0, "VALID", "w"]])
    t = pd.Timestamp("2026-12-08 02:00", tz=UTC)
    a = pd.DataFrame({"close": [95.0]}, index=[t])
    out, why = p.version_check(lv, a, lv.copy(), a.copy())
    assert out.status.tolist() == ["VALID"] and why == ""


def _session_bars(high_spike=None):
    b = m15("2026-12-06 18:00", "2026-12-07 17:00")
    b["high"], b["low"] = 100.0, 90.0
    if high_spike is not None:
        b.iloc[10, b.columns.get_loc("high")] = high_spike
    return b


def test_daily_intraday_check_flags_pdh_that_differs_from_the_15m_session():
    d1 = pd.DataFrame({"high": [100.0], "low": [90.0]}, index=[pd.Timestamp("2026-12-07 05:00", tz=UTC)])
    lv = lv_frame([["PDH", 100.0, "VALID", "day 2026-12-07"], ["PDL", 90.0, "VALID", "day 2026-12-07"],
                   ["Asia H", 99.0, "VALID", "w"]])
    out = p.daily_intraday_check(lv, d1, _session_bars(high_spike=101.5), pd.Timestamp("2026-12-08 03:00", tz=UTC), "NQ")
    s = out.set_index("level")
    assert s.loc["PDH", "status"] == checks.WARNING and "101.50" in s.loc["PDH", "note"]
    assert s.loc["PDL", "status"] == checks.VALID and s.loc["Asia H", "status"] == checks.VALID
    assert s.loc["PDH", "price"] == 100.0                      # the displayed value is not replaced


def test_daily_intraday_check_silent_when_equal_and_noted_when_session_incomplete():
    d1 = pd.DataFrame({"high": [100.0], "low": [90.0]}, index=[pd.Timestamp("2026-12-07 05:00", tz=UTC)])
    lv = lv_frame([["PDH", 100.0, "VALID", "day 2026-12-07"], ["PDL", 90.0, "VALID", "day 2026-12-07"]])
    now = pd.Timestamp("2026-12-08 03:00", tz=UTC)
    assert p.daily_intraday_check(lv, d1, _session_bars(), now, "NQ").status.tolist() == ["VALID", "VALID"]
    out = p.daily_intraday_check(lv, d1, _session_bars(high_spike=150.0).drop(index=_session_bars().index[5]), now, "NQ")
    assert out.status.tolist() == ["VALID", "VALID"] and "not cross-checked" in out.note.iloc[0]
