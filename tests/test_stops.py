import numpy as np
import pandas as pd
import pytest

from lab.backtest.stops import NO_SLIP, STOP_SLIP, run_risk_stops


def frame(rows):
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="D", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float)


def run(b, direction, sigma=0.01, cost=0.0, cl=0.0, cs=0.0, stop_slip=NO_SLIP):
    """Hand-computed cases below use the frozen article 12 convention (stop fills exactly at the stop)."""
    d = pd.Series(direction, index=b.index, dtype=float)
    s = pd.Series(sigma, index=b.index, dtype=float)
    return run_risk_stops(b, d, s, cost, cl, cs, stop_slip=stop_slip)


def test_entry_stop_reentry_and_flip_hand_computed():
    b = frame([[100, 100, 100, 100], [100, 102, 99, 101], [101, 101, 96, 98], [98, 100, 97, 100], [99, 99, 99, 99]])
    res, tr = run(b, [1, 1, 1, -1, -1])
    q = (0.02 / 0.03) / 100                                          # 2% risk, stop 3 × 1%
    assert res.equity.iloc[1] == pytest.approx(1 + q * 1)
    assert res.equity.iloc[2] == pytest.approx(1 - 0.02)             # stopped at 97: exactly −1R
    assert tr.reason.iloc[0] == "stop" and tr.R.iloc[0] == pytest.approx(-1.0)
    assert tr.entry.iloc[1] == b.index[3]                            # re-entry the next open, not the stop day
    q2 = 0.02 * 0.98 / 0.03 / 98
    assert tr.reason.iloc[1] == "signal" and tr.exit_price.iloc[1] == 99
    assert tr.pnl.iloc[1] == pytest.approx(q2 * (99 - 98))
    assert tr.side.iloc[2] == -1 and tr.entry.iloc[2] == b.index[4]


def test_gap_through_stop_fills_at_open():
    b = frame([[100, 100, 100, 100], [100, 100, 100, 100], [95, 96, 94, 95]])
    _, tr = run(b, [1, 1, 1])
    assert tr.reason.iloc[0] == "stop" and tr.exit_price.iloc[0] == 95
    assert tr.R.iloc[0] == pytest.approx(-5 / 3)


def test_default_stop_slippage_on_gap_and_intraday_hand_computed():
    """Default (SPEC 4): fill = reference - max(0.02 % x price, 0.1 x bar range); slippage is a cost, not GROSS."""
    b = frame([[100, 100, 100, 100], [100, 100, 100, 100], [95, 96, 94, 95]])
    res, tr = run(b, [1, 1, 1], stop_slip=STOP_SLIP)
    assert tr.exit_price.iloc[0] == pytest.approx(95 - 0.1 * 2)                 # gap: open 95, range 2
    q = (0.02 / 0.03) / 100
    assert res.cost.iloc[2] == pytest.approx(q * 0.2)
    assert res.gross.iloc[2] == pytest.approx(q * (95 - 100))
    b = frame([[100, 100, 100, 100], [100, 100, 100, 100], [100, 100, 96.99, 99]])
    _, tr = run(b, [1, 1, 1], stop_slip=STOP_SLIP)
    assert tr.exit_price.iloc[0] == pytest.approx(97 - max(0.0002 * 97, 0.1 * 3.01))
    assert tr.R.iloc[0] < -1.0


def test_no_slip_reproduces_the_frozen_article12_fill():
    b = frame([[100, 100, 100, 100], [100, 100, 100, 100], [100, 100, 90, 99]])
    _, tr = run(b, [1, 1, 1], stop_slip=NO_SLIP)
    assert tr.exit_price.iloc[0] == pytest.approx(97.0) and tr.R.iloc[0] == pytest.approx(-1.0)


def test_size_cap_costs_and_carry():
    b = frame([[100, 100, 100, 100], [100, 100, 100, 100], [100, 100, 100, 100]])
    res, tr = run(b, [1, 1, 1], sigma=0.001, cost=0.001, cl=0.0005)
    assert tr.notional_x.iloc[0] == pytest.approx(3.0)              # 2% / 0.3% = 6.7× -> capped at 3×
    assert res.cost.iloc[1] == pytest.approx(0.003)
    assert res.carry.iloc[2] == pytest.approx(3 * 0.0005 / res.equity.iloc[1])   # fraction of the day's starting equity


def test_no_trade_without_forecast():
    b = frame([[100, 100, 100, 100]] * 3)
    res, tr = run(b, [1, 1, 1], sigma=np.nan)
    assert tr.empty and (res.equity == 1).all()


from lab.backtest.stops import split_funding                         # noqa: E402


def test_split_funding_into_overnight_and_intraday_by_execution_time():
    idx = pd.date_range("2024-01-01", periods=3, freq="D", tz="UTC")
    ft = pd.DatetimeIndex(["2024-01-02 00:00:00.003", "2024-01-02 08:00", "2024-01-02 16:00", "2024-01-03 00:00"],
                          tz="UTC")
    f = pd.DataFrame({"rate": [0.001, 0.002, 0.003, 0.004]}, index=ft)
    night, day = split_funding(f, idx)
    assert list(night) == [0.0, 0.001, 0.004] and list(day) == [0.0, 0.005, 0.0]


def test_position_closed_at_the_open_pays_only_the_overnight_funding():
    b = frame([[100, 100, 100, 100]] * 4)
    d = pd.Series([1, 0, 0, 0], index=b.index, dtype=float)          # entry open day 1; exit decided at close day 1 -> open day 2
    s = pd.Series(0.01, index=b.index)
    night = pd.Series([0, 0, 0.001, 0.0], index=b.index)
    day = pd.Series([0, 0, 0.002, 0.0], index=b.index)
    res, tr = run_risk_stops(b, d, s, 0.0, night, -night, carry_long_intraday=day, carry_short_intraday=-day)
    q = (0.02 / 0.03) / 100
    assert res.carry.iloc[2] * res.equity.iloc[1] == pytest.approx(q * 100 * 0.001)   # 08/16 not charged


def test_position_opened_at_the_open_pays_that_days_intraday_funding():
    b = frame([[100, 100, 100, 100]] * 3)
    d = pd.Series([1, 1, 1], index=b.index, dtype=float)             # entry at the open of day 1
    s = pd.Series(0.01, index=b.index)
    night = pd.Series([0, 0.001, 0.0], index=b.index)
    day = pd.Series([0, 0.002, 0.0], index=b.index)
    res, tr = run_risk_stops(b, d, s, 0.0, night, -night, carry_long_intraday=day, carry_short_intraday=-day)
    q = (0.02 / 0.03) / 100
    assert res.carry.iloc[1] * res.equity.iloc[0] == pytest.approx(q * 100 * 0.002)   # new position: intraday only
    assert tr.pnl.iloc[0] == pytest.approx(-q * 100 * 0.002)


def test_short_receives_intraday_funding():
    b = frame([[100, 100, 100, 100]] * 3)
    d = pd.Series([-1, -1, -1], index=b.index, dtype=float)
    s = pd.Series(0.01, index=b.index)
    day = pd.Series([0, 0.002, 0.002], index=b.index)
    res, _ = run_risk_stops(b, d, s, 0.0, 0.0, 0.0, carry_long_intraday=day, carry_short_intraday=-day)
    assert res.carry.iloc[1] < 0


def test_split_funding_delay_is_bounded():
    f = pd.DataFrame({"rate": [0.0001]}, index=pd.DatetimeIndex(["2024-01-02 00:00:00.010"], tz="UTC"))
    idx = pd.date_range("2024-01-01", periods=3, freq="D", tz="UTC")
    for bad in ("-1s", "8h"):
        with pytest.raises(ValueError):
            split_funding(f, idx, bad)
