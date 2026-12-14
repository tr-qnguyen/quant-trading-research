"""Market State Board math (lab/live/state.py, research/article17/design.md)."""
import math

import numpy as np
import pandas as pd
import pytest

from lab.live import state


def synth(days=500, seed=0, london_mult=2.0, sigma=0.002):
    """15m bars whose return sd doubles (variance x london_mult^2) 07:00-13:00 UTC on weekdays."""
    idx = pd.date_range("2022-01-01", periods=days * 96, freq="15min", tz="UTC")
    sd = np.full(len(idx), sigma)
    london = (idx.hour >= 7) & (idx.hour < 13) & (idx.day_of_week < 5)
    sd[london] *= london_mult
    r = np.random.default_rng(seed).normal(0, 1, len(idx)) * sd
    c = 100 * np.exp(np.cumsum(r))
    return pd.DataFrame({"open": c, "high": c * 1.0005, "low": c * 0.9995, "close": c}, index=idx)


def model(bars):
    r = state.returns_15m(bars)
    tables = state.monthly_tables(r)
    p = state.bar_profile(r.index, tables)
    v = state.seasonal_variance(r, p)
    return r, tables, p, v


def test_profile_recovers_session_variance_ratio():
    bars = synth(days=400)
    t = state.profile_table(state.returns_15m(bars))
    mon = t[:96]
    assert mon[7 * 4:13 * 4].mean() / mon[:7 * 4].mean() == pytest.approx(4.0, rel=0.1)
    assert t[5 * 96:6 * 96].std() / t[5 * 96:6 * 96].mean() < 0.2           # weekend: no session pattern


def test_forward_and_backward_sums_match_brute_force_with_wrap():
    t = np.arange(state.WEEK, dtype=float)
    for s, n in [(0, 5), (670, 10), (100, 1500)]:
        assert state.forward_sum(t, s, n) == pytest.approx(sum(t[(s + j) % state.WEEK] for j in range(n)))
        assert state.backward_sum(t, s, n) == pytest.approx(sum(t[(s - 1 - j) % state.WEEK] for j in range(n)))


def test_seasonal_variance_and_profile_use_no_future_data():
    bars = synth(days=450)
    r, tables, p, v = model(bars)
    cut = bars.index[420 * 96]
    r2, tables2, p2, v2 = model(bars[bars.index < cut])
    common = v2.index[:-1]
    assert np.allclose(v.reindex(common).dropna(), v2.reindex(common).dropna())
    assert np.allclose(np.nan_to_num(p[: len(p2)]), np.nan_to_num(p2))


def test_targets_hand_computed_and_gap_window_is_nan():
    idx = pd.date_range("2024-01-01", periods=6, freq="15min", tz="UTC")
    c = pd.Series([100, 101, 103, 102, 104, 105.0], index=idx)
    bars = pd.DataFrame({"open": c, "high": c, "low": c, "close": c})
    R, RV = state.targets(bars, idx[[2]], 2)                 # window = bars 2, 3; origin close = bar 1
    assert R[0] == pytest.approx(math.log(102 / 101))
    assert RV[0] == pytest.approx(math.log(103 / 101) ** 2 + math.log(102 / 103) ** 2)
    gap = bars.drop(idx[3])
    R2, _ = state.targets(gap, idx[[2]], 2)
    assert np.isnan(R2[0])


def test_calibration_uses_only_windows_ended_before_the_origin():
    o = pd.date_range("2022-01-01", periods=24 * 400, freq="h", tz="UTC")
    ratio = np.ones(len(o))
    c1 = state.calibration(o, ratio, pd.Timedelta("24h"))
    ratio2 = ratio.copy()
    ratio2[-30:] = 50.0                                      # outcomes of the last 30 origins
    c2 = state.calibration(o, ratio2, pd.Timedelta("24h"))
    known_before = o < o[-30] + pd.Timedelta("24h")           # those outcomes become known only from o[-30] + 24h
    assert np.allclose(c1[known_before], c2[known_before], equal_nan=True)
    assert not np.allclose(c1[~known_before], c2[~known_before])
    assert np.nanmax(np.abs(c1 - 1)) < 1e-12


def test_simulated_variance_matches_profile_sum_without_updating():
    rng = np.random.default_rng(1)
    pool = rng.normal(0, 1, 100_000)
    pool = (pool - pool.mean()) / pool.std()
    pf = np.array([1.0, 4.0, 0.5, 2.0])
    paths = state.simulate(1e-4, pf, pool, 200_000, rng, lam=1.0)
    assert paths[:, -1].var() == pytest.approx(1e-4 * pf.sum(), rel=0.02)


def test_first_passage_on_hand_made_paths():
    paths = np.array([[-0.02, -0.05, 0.10], [0.03, 0.06, -0.10], [0.0, 0.0, 0.0]])
    pd_, pu, pn = state.first_passage(paths, [0.04], [0.05])
    assert pd_[0, 0] == pytest.approx(1 / 3) and pu[0, 0] == pytest.approx(1 / 3) and pn[0, 0] == pytest.approx(1 / 3)


def test_momentum_z_uses_no_future_bars():
    bars = synth(days=450)
    r, tables, p, v = model(bars)
    dvar = state.daily_variance(bars)
    o = bars.index[(bars.index.minute == 0) & (bars.index >= bars.index[400 * 96])]
    of = state.origin_frame(v, dvar, o)
    z = state.momentum_z(bars, of, tables, 96)
    changed = bars.copy()
    changed.loc[changed.index >= o[100], ["open", "high", "low", "close"]] *= 1.5
    z2 = state.momentum_z(changed, of, tables, 96)
    assert np.allclose(z[:100], z2[:100], equal_nan=True)


def test_up_down_test_detects_dependence_and_not_noise():
    rng = np.random.default_rng(3)
    n = 6000
    states = rng.choice(["DOWN", "FLAT", "UP"], n)
    noise = rng.normal(0, 1, n)
    p_noise = state.up_down_test(states, noise, block=24, n_boot=500)["p"]
    drift = noise + np.where(states == "UP", 0.4, np.where(states == "DOWN", -0.4, 0))
    res = state.up_down_test(states, drift, block=24, n_boot=500)
    assert res["p"] < 0.01 and res["D"] > 0.2 and p_noise > 0.01


def test_kupiec_and_grades():
    assert state.kupiec(10, 1000) == pytest.approx(1.0)
    assert state.kupiec(30, 1000) < 0.001
    assert state.grade_z2(1.0) == state.GREEN and state.grade_z2(1.2) == state.AMBER and state.grade_z2(1.3) == state.RED
    assert state.grade_cover(0.90, 0.885) == state.GREEN and state.grade_cover(0.98, 0.955) == state.RED
    assert state.grade_touch(0.40, 0.47) == state.AMBER


def test_bar_problems_flags_missing_bar_and_stale_data():
    bars = synth(days=3)
    now = bars.index[-1] + pd.Timedelta("20min")
    assert state.bar_problems(bars, now) == []
    assert any("missing" in x for x in state.bar_problems(bars.drop(bars.index[50]), now))
    assert any("min ago" in x for x in state.bar_problems(bars, now + pd.Timedelta("1h")))
    assert state.clock_status(1_000_000, 1_000_500)[0] == "VALID"
    assert state.clock_status(1_000_000, 1_016_515) == ("CLOCK", -16515)


def test_fhs_bands_cover_nominally_on_data_with_known_seasonal_variance():
    bars = synth(days=760, seed=7)
    r, tables, p, v = model(bars)
    o = bars.index[bars.index.hour.isin([7, 13]) & (bars.index.minute == 0) & (bars.index >= bars.index[420 * 96])]
    out = state.mc_check(bars, r, v, p, tables, o, [16, 96], n_paths=1000, min_pool_days=40)
    for n in (16, 96):
        assert out[n]["origins"] > 600
        assert out[n]["coverage"][0.90] == pytest.approx(0.90, abs=0.04)
        assert out[n]["touch_sim"] == pytest.approx(out[n]["touch_obs"], abs=0.05)
