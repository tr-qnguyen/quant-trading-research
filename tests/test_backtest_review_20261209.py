"""Findings of the 2026-12-09 backtest review (research/notes/backtest_summary_20261209.md, section 4).

Each test documents a confirmed deviation from SPEC section 4 and is expected to FAIL until the engine is fixed.
strict=True: if the engine is changed so that the test passes, pytest reports XPASS as a failure, so the marker
must then be removed on purpose. Engine code is not changed by the review.
"""
import pandas as pd
import pytest

from lab.backtest.stops import run_risk_stops


def frame(rows):
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="D", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float)


def stopped_trade_r(stop_day_low):
    """Long entered at 100 on day 2 (stop 97 = 3 x 1% sigma), stopped intraday on day 3; zero fees and carry."""
    b = frame([[100, 100, 100, 100], [100, 100, 100, 100], [100, 100, stop_day_low, 99]])
    d = pd.Series(1.0, index=b.index)
    s = pd.Series(0.01, index=b.index)
    _, tr = run_risk_stops(b, d, s, 0.0, 0.0, 0.0)
    assert tr.reason.iloc[0] == "stop"
    return tr.R.iloc[0], tr.exit_price.iloc[0]


# Fixed 2026-12-14: stops.STOP_SLIP is the default (xfail marker removed on purpose).
def test_intraday_stop_fill_includes_volatility_scaled_slippage():
    r_narrow, fill_narrow = stopped_trade_r(96.9)       # bar just touches the stop
    r_wide, fill_wide = stopped_trade_r(80.0)           # same stop, much wider bar
    assert fill_narrow < 97.0                           # fill worse than the trigger price
    assert r_narrow < -1.0
    assert r_wide < r_narrow                            # more slippage on the wider bar
