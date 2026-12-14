"""Exact funding valuation used by the precision audit (research/h1r/funding_precision.py)."""
import pytest

from research.h1r.funding_precision import exact_fraction


def test_event_after_the_open_scales_with_mark_over_open():
    # 1 BTC bought at 100 with equity 100 (w = 1); funding 0.01 % at mark 110 costs 0.011 = 0.011 % of equity
    assert exact_fraction(1.0, 0.0001, 110.0, 100.0, 0.0) == pytest.approx(0.0001 * 1.1)


def test_midnight_event_counts_the_previous_day_move_once():
    # w = 0.5, equity 100 at open_{d-1} = 100 -> q = 0.5 BTC; price 100 -> 120 by 00:00 (r = 20 %)
    # equity at 00:00 = 100 + 0.5*20 = 110; cost = 0.5 * 120 * rate = 60 rate; fraction = 60/110 rate
    rate = 0.0001
    assert exact_fraction(0.5, rate, 120.0, 100.0, 0.5 * 0.20) == pytest.approx(rate * 60 / 110)
