"""Momentum lookback study helpers (research/momentum_lookback/lib.py), synthetic data only."""
import numpy as np
import pandas as pd
import pytest

from research.momentum_lookback import lib


def series(values):
    return pd.Series(np.asarray(values, float), index=pd.date_range("2024-01-01", periods=len(values), freq="D", tz="UTC"))


def test_fwd_skips_one_day_and_mom_uses_the_past():
    c = series([100, 110, 121, 133.1, 146.41])
    assert lib.fwd(c, 2).iloc[0] == pytest.approx(np.log(133.1 / 110))
    assert np.isnan(lib.fwd(c, 2).iloc[2])
    assert lib.mom(c, 2).iloc[2] == pytest.approx(np.log(121 / 100)) and np.isnan(lib.mom(c, 2).iloc[1])


def test_sigma_next_uses_returns_up_to_t_only():
    rng = np.random.default_rng(0)
    c = series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 80))))
    s = lib.sigma_next(c)
    bumped = c.copy()
    bumped.iloc[60:] *= 1.3                                # a jump at t = 60
    s2 = lib.sigma_next(bumped)
    assert s.iloc[:59].equals(s2.iloc[:59]) and s2.iloc[60] > s.iloc[60]


def test_path_extremes():
    c = series([100, 100, 90, 120, 110, 100])
    dd, ru = lib.path_extremes(c, 3)
    assert dd.iloc[0] == pytest.approx(np.log(0.9)) and ru.iloc[0] == pytest.approx(np.log(1.2))
    assert np.isnan(dd.iloc[2])


def test_sign_slope_recovers_the_spread_and_its_sign():
    rng = np.random.default_rng(1)
    s = pd.Series(rng.choice([-1.0, 1.0], 4000))
    y = 0.01 * s + rng.normal(0, 0.02, 4000)               # spread +2 %
    r = lib.sign_slope(s, y, lag=0)
    assert r["spread"] == pytest.approx(0.02, abs=0.002) and r["t"] > 20
    noise = lib.sign_slope(s, pd.Series(rng.normal(0, 0.02, 4000)), lag=0)
    assert abs(noise["t"]) < 3


def test_newey_west_widens_for_overlapping_outcomes():
    rng = np.random.default_rng(2)
    x = pd.Series(rng.normal(0, 1, 3000)).rolling(20).sum().dropna()
    assert lib.nw_se_mean(x, 19) > 2 * lib.nw_se_mean(x, 0)


def test_cross_up_events_need_a_downtrend_and_are_declustered():
    short = series([-1, 1, -1, 1, -1, -1, 1, -1, 1, 1, 1, 1, -1, 1])
    long = series([-1] * 10 + [1] * 4)
    ev = lib.cross_up_events(short, long, gap=5)
    assert list(ev) == [short.index[1], short.index[6]]    # day 3 too close; day 8 too close; day 13 long > 0


def test_classify_and_new_low():
    c = series([100, 95, 90, 92, 95, 97, 89, 99, 100, 101, 102, 103])
    lab = lib.classify(series([0.05, -0.05, 0.0]), series([0.01, 0.01, 0.01]), h=4)
    assert list(lab) == ["UP", "DOWN", "FLAT"]
    nl = lib.new_low_within(c, h=4, back=2)
    assert nl.iloc[2] == True                              # low of days 0-2 is 90; day 6 closes at 89
    assert nl.iloc[7] == False                             # low of days 5-7 is 89; days 8-11 stay above
    assert np.isnan(nl.iloc[1]) and np.isnan(nl.iloc[-1])  # not enough history / future
