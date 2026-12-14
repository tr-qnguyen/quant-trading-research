import numpy as np
import pandas as pd

from research.foundation.sample_size import acf, bear_markets, episodes, n_needed, n_two_rates, sweep_days


def test_acf_of_alternating_series_is_minus_one_then_one():
    a = acf(np.tile([1.0, -1.0], 50), (1, 2))
    assert np.allclose(a, [-1.0, 1.0], atol=0.03)


def test_episodes_merges_runs_closer_than_min_gap():
    flag = [0, 1, 1, 0, 1, 0, 0, 0, 1]
    assert episodes(flag) == [(1, 2), (4, 4), (8, 8)]
    assert episodes(flag, min_gap=2) == [(1, 4), (8, 8)]


def test_bear_needs_twenty_percent_fall_and_ends_after_twenty_percent_rally():
    path = np.array([100, 110, 85, 88, 80, 100, 120, 70.0])  # peak 110 -> trough 80 (-27%), rally to 100 ends it
    bears = bear_markets(path)
    assert [(p, t) for p, t, _ in bears] == [(1, 4), (6, 7)]
    assert np.isclose(bears[0][2], 80 / 110 - 1)


def test_sweep_requires_trade_beyond_previous_high_and_close_back_inside():
    bars = pd.DataFrame({"open": [10, 10, 10, 10], "high": [12, 11, 13, 12.5],
                         "low": [9, 9.5, 10, 10], "close": [10, 10, 11, 12.4]})
    session = np.array([1, 1, 2, 2])
    window = np.array([True, True, True, False])
    ev = sweep_days(bars, session, window)
    assert list(ev.index) == [2] and bool(ev.loc[2, "hi"]) and not bool(ev.loc[2, "lo"])


def test_power_formulas_match_textbook_values():
    assert round(n_needed(0.1)) == 785  # ((1.96 + 0.84) / 0.1)^2
    assert 780 < n_two_rates(0.01, 0.02) < 800


def test_bear_count_uses_price_levels_so_excluded_returns_cannot_create_a_bear():
    # price falls 18.5 % (no bear); a return-cumulated index that zeroes the +5 % roll-day move would show -22 %
    prices = np.array([100, 95, 99.75, 90, 81.5, 85.0])
    assert bear_markets(prices) == []
