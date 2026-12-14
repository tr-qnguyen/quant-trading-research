"""Funding must be charged at the position actually held at each fundingTime (SPEC section 4).

Timing convention under test: the weight decided at the close of day d-1 is executed at the open of day d, which in
reality happens after the 00:00 UTC close is known (data latency 1-8 s, plus order time). A funding event before
open + exec_delay is therefore paid by the OLD position; one at or after it by the NEW position.
"""
import numpy as np
import pandas as pd
import pytest

from lab.backtest import daily

IDX = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
FLAT = pd.DataFrame({"open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0}, index=IDX)
W = pd.Series([1.0, 0.5, -1.0, -1.0], index=IDX)          # held on day 1: 1.0, day 2: 0.5, day 3: -1.0
T = pd.Timedelta


def run(times, rates, weights=W, start=IDX[1]):
    fund = pd.DataFrame({"rate": rates}, index=pd.DatetimeIndex(times))
    return daily.run_daily(FLAT, weights, fund, start)


def test_funding_at_the_rebalance_timestamp_is_paid_by_the_old_position():
    out = run([IDX[2]], [0.001])                          # 00:00 of day 2 = nominal open of day 2
    assert out.funding.loc[IDX[2]] == pytest.approx(1.0 * 0.001)


def test_funding_a_few_ms_after_midnight_is_still_before_execution():
    out = run([IDX[2] + T("3ms")], [0.001])               # Binance fundingTime is often off by a few ms
    assert out.funding.loc[IDX[2]] == pytest.approx(1.0 * 0.001)


def test_funding_immediately_before_the_rebalance_is_paid_by_the_old_position():
    out = run([IDX[2] - T("1s")], [0.001])                # 23:59:59 of day 1
    assert out.funding.loc[IDX[1]] == pytest.approx(1.0 * 0.001)


def test_funding_after_the_rebalance_is_paid_by_the_new_position():
    out = run([IDX[2] + T("8h"), IDX[2] + pd.Timedelta(daily.CFG["exec_delay"])], [0.001, 0.002])
    assert out.funding.loc[IDX[2]] == pytest.approx(0.5 * 0.001 + 0.5 * 0.002)


def test_short_position_receives_and_the_switch_long_to_short_uses_the_right_side():
    out = run([IDX[3], IDX[3] + T("8h")], [0.001, 0.001])  # day 3: old 0.5 long at 00:00, new -1.0 short at 08:00
    assert out.funding.loc[IDX[3]] == pytest.approx(0.5 * 0.001 - 1.0 * 0.001)


def test_unchanged_position_pays_the_same_before_and_after_the_rebalance():
    flat_w = pd.Series([0.5, 0.5, 0.5, 0.5], index=IDX)
    a = run([IDX[2]], [0.001], weights=flat_w).funding.loc[IDX[2]]
    b = run([IDX[2] + T("8h")], [0.001], weights=flat_w).funding.loc[IDX[2]]
    assert a == b == pytest.approx(0.5 * 0.001)


def test_position_increase_and_decrease():
    up = pd.Series([0.2, 0.9, 0.9, 0.9], index=IDX)        # day 2 increases 0.2 -> 0.9
    assert run([IDX[2]], [0.001], weights=up).funding.loc[IDX[2]] == pytest.approx(0.2 * 0.001)
    down = pd.Series([0.9, 0.2, 0.2, 0.2], index=IDX)      # day 2 decreases 0.9 -> 0.2
    assert run([IDX[2]], [0.001], weights=down).funding.loc[IDX[2]] == pytest.approx(0.9 * 0.001)


def test_no_position_before_the_start_day_pays_no_funding():
    out = run([IDX[1]], [0.001])                          # 00:00 of the first day: nothing was held before it
    assert out.funding.loc[IDX[1]] == 0.0


def test_missing_funding_is_visible_and_not_filled():
    out = run([IDX[1] + T("8h"), IDX[3] + T("8h")], [0.001, 0.001])
    assert list(out.funding_events) == [1, 0, 1]          # day 2 has no event in the input: counted, not invented
    assert out.funding.loc[IDX[2]] == 0.0


def test_multiple_events_in_one_day_are_each_charged_at_their_own_position():
    out = run([IDX[2], IDX[2] + T("8h"), IDX[2] + T("16h")], [0.001, 0.002, 0.003])
    assert out.funding.loc[IDX[2]] == pytest.approx(1.0 * 0.001 + 0.5 * (0.002 + 0.003))
    assert out.funding_events.loc[IDX[2]] == 3


def test_later_decisions_do_not_change_earlier_days():
    fund = [IDX[2], IDX[3], IDX[3] + T("8h")]
    a = run(fund, [0.001] * 3)
    w2 = W.copy()
    w2.iloc[3] = 7.0                                      # decided at the close of day 3: used only from day 4
    b = run(fund, [0.001] * 3, weights=w2)
    pd.testing.assert_frame_equal(a, b)
    assert np.isfinite(a.net).all()


def test_event_one_ms_before_execution_uses_the_old_position():
    t = IDX[2] + pd.Timedelta(daily.CFG["exec_delay"]) - T("1ms")
    assert run([t], [0.001]).funding.loc[IDX[2]] == pytest.approx(1.0 * 0.001)


def test_events_outside_the_simulated_days_are_ignored():
    out = run([IDX[0] + T("8h"), IDX[3] + T("1D") + T("8h")], [0.5, 0.5])
    assert out.funding.sum() == 0.0 and out.funding_events.sum() == 0


@pytest.mark.parametrize("bad", [
    pd.DataFrame({"rate": [0.001, 0.001]}, index=pd.DatetimeIndex([IDX[2], IDX[2]])),               # duplicate
    pd.DataFrame({"rate": [np.nan]}, index=pd.DatetimeIndex([IDX[2]])),                              # NaN rate
    pd.DataFrame({"rate": [0.001]}, index=pd.DatetimeIndex([IDX[2]]).tz_convert("Asia/Ho_Chi_Minh")),  # not UTC
])
def test_bad_funding_input_raises_instead_of_being_charged_silently(bad):
    with pytest.raises(ValueError):
        daily.run_daily(FLAT, W, bad, IDX[1])


def test_exec_delay_must_be_shorter_than_one_funding_interval():
    fund = pd.DataFrame({"rate": [0.001]}, index=pd.DatetimeIndex([IDX[2] + T("8h")]))
    with pytest.raises(ValueError):
        daily.run_daily(FLAT, W, fund, IDX[1], dict(daily.CFG, exec_delay="8h"))


def test_a_missing_daily_bar_raises():
    gap = FLAT.drop(IDX[2])
    fund = pd.DataFrame({"rate": [0.001]}, index=pd.DatetimeIndex([IDX[3]]))
    with pytest.raises(ValueError):
        daily.run_daily(gap, W, fund, IDX[1])
