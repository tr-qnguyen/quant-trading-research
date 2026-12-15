import math

import numpy as np
import pytest

from lab.live import state
from research.article21 import tails as tl


def test_m0_innovations_reproduce_the_board_simulator_exactly():
    pool = np.random.default_rng(0).standard_normal(5000)
    pf = np.linspace(0.5, 1.5, 96)
    board = state.simulate(1e-5, pf, pool, 300, np.random.default_rng(7))
    rng = np.random.default_rng(7)
    ours = tl.paths(1e-5, pf, tl.innovations("iid", pool, 300, 96, rng))
    assert np.allclose(board, ours)


def test_stationary_bootstrap_runs_have_the_declared_mean_length_and_stay_in_the_pool():
    idx = tl.stationary_indices(1000, 400, 2000, 50, np.random.default_rng(1))
    assert idx.min() >= 0 and idx.max() < 1000
    breaks = (np.diff(idx, axis=1) != 1) & ~((idx[:, :-1] == 999) & (idx[:, 1:] == 0))
    assert 45 < idx.shape[1] / (breaks.sum(axis=1).mean() + 1) < 55


def test_block_draws_keep_runs_of_large_shocks_together():
    pool = np.r_[np.full(500, 0.5), np.full(500, 3.0)]           # a calm half and a stormy half
    rng = np.random.default_rng(2)
    big_block = np.abs(tl.innovations("block", pool, 2000, 96, rng, mean_len=96)) > 1
    big_iid = np.abs(tl.innovations("iid", pool, 2000, 96, np.random.default_rng(2))) > 1
    assert big_block.mean(1).std() > 3 * big_iid.mean(1).std()  # whole stormy days, not scattered bars


def test_student_t_has_unit_variance_and_nu_is_recovered():
    rng = np.random.default_rng(3)
    assert abs(tl.student_t_unit(6, 400_000, rng).var() - 1) < 0.02
    assert 3.5 <= tl.fit_nu(tl.student_t_unit(4, 50_000, rng)) <= 4.5
    assert tl.fit_nu(rng.standard_normal(50_000)) >= 20


def gpd_sample(xi, beta, n, rng):
    return beta / xi * ((1 - rng.random(n)) ** (-xi) - 1)


def test_gpd_fit_recovers_parameters_with_a_ci_covering_the_truth():
    y = gpd_sample(0.3, 2.0, 5000, np.random.default_rng(4))
    f = tl.gpd_fit(y)
    assert abs(f["xi"] - 0.3) < 0.06 and abs(f["beta"] / 2.0 - 1) < 0.08
    assert f["xi_ci90"][0] <= 0.3 <= f["xi_ci90"][1]


def test_decluster_runs_keeps_one_maximum_per_cluster():
    m, n = tl.decluster_runs(np.array([0, 1, 2, 10, 11, 30]), np.array([1, 5, 2, 3, 1, 4.0]), run=5)
    assert list(m) == [5, 3, 4] and n == 6


def test_evt_quantile_matches_a_known_tail_and_refuses_thin_samples():
    rng = np.random.default_rng(5)
    x = rng.pareto(3.0, 60_000) + 1                         # P(X > x) = x^-3
    times = np.arange(len(x))
    res = tl.evt_quantile(x, times, run=1, p=0.001)
    assert abs(res["q"] / 10.0 - 1) < 0.15 and res["theta"] == 1.0   # true 0.1% quantile = 1000^(1/3) = 10
    assert tl.evt_quantile(x[:200], times[:200], run=1, p=0.01) is None


def test_scores():
    assert tl.interval_score(-1, 1, 0, 0.98) == 2
    assert tl.interval_score(-1, 1, -2, 0.98) == pytest.approx(2 + 100)
    assert tl.pinball(0.0, -1.0, 0.01) == pytest.approx(0.99) and tl.pinball(0.0, 1.0, 0.01) == pytest.approx(0.01)
    assert tl.brier([0.2], [1]) == pytest.approx(0.64)


def test_paired_test_detects_a_real_gain_and_not_a_null_one():
    rng = np.random.default_rng(6)
    old = rng.gamma(2, 1, 3000)
    good = tl.paired_test(old * 0.9, old, block=10)
    assert good["p_better"] < 0.01 and good["rel"] == pytest.approx(-0.1) and good["rel_ci95"][1] < 0
    same = tl.paired_test(old + rng.normal(0, 0.5, 3000), old, block=10)
    assert 0.02 < same["p_better"] < 0.98


def test_rate_ci_covers_the_rate():
    r, (lo, hi) = tl.rate_ci(np.r_[np.zeros(990), np.ones(10)], block=5)
    assert r == 0.01 and lo <= 0.01 <= hi


import pandas as pd

from research.article21 import run as rn


@pytest.fixture(scope="module")
def synth():
    rng = np.random.default_rng(9)
    n = 96 * 760
    idx = pd.date_range("2021-01-01", periods=n, freq="15min", tz="UTC")
    vol = 0.002 * np.exp(np.sin(np.arange(n) / 3000))               # slow volatility cycles
    c = 100 * np.exp(np.cumsum(rng.standard_t(4, n) * vol))
    o = np.r_[100, c[:-1]]
    bars = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.0005, "low": np.minimum(o, c) * 0.9995, "close": c},
                        index=idx)
    return bars


def perturbed_after(bars, t, seed=3):
    b = bars.copy()
    m = b.index >= t
    f = np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.01, m.sum())))
    b.loc[m, ["open", "high", "low", "close"]] = b.loc[m, ["open", "high", "low", "close"]].to_numpy() * f[:, None]
    return b


def test_no_lookahead_in_any_model_forecast(synth, tmp_path, monkeypatch):
    t = pd.Timestamp("2022-12-10 07:00", tz="UTC")
    other = perturbed_after(synth, t)
    a, b = rn.inputs_from_bars(synth), rn.inputs_from_bars(other)
    assert not a[5].loc[t].isna().any(), "sigma must be defined at the test origin"
    assert a[5].loc[t].equals(b[5].loc[t]) and a[4].loc[t] == b[4].loc[t]
    monkeypatch.setattr(rn, "CKPT", tmp_path)
    origins = pd.DatetimeIndex([t])
    for model in rn.PATH_MODELS:
        fa = rn.forecast_paths(model, origins, synth, *a[1:], {"s": 1}, "a")[t.isoformat()]
        fb = rn.forecast_paths(model, origins, other, *b[1:], {"s": 1}, "b")[t.isoformat()]
        assert fa["f"] == fb["f"], model
        assert fa["y"] != fb["y"]                                      # the outcome does change
    oa, ob = rn.past_outcomes(synth, a[5]), rn.past_outcomes(other, b[5])
    m0 = pd.Timestamp("2022-12-01", tz="UTC")
    fit_a, fit_b = rn.m3_fit(oa["4h"], m0, 4), rn.m3_fit(ob["4h"], m0, 4)
    assert fit_a is not None and fit_a == fit_b


def test_past_outcome_mae_matches_the_realised_definition(synth):
    a = rn.inputs_from_bars(synth)
    sig = a[5]
    t = sig.dropna().index[100]
    out = rn.past_outcomes(synth, sig)
    c = np.log(synth.close.to_numpy())
    y = rn.realised(c, synth.index.get_loc(t), sig.loc[t])
    for name in rn.H:
        assert out[name].loc[t, "zMAE"] * sig.loc[t, name] == pytest.approx(y[name]["MAE"])
        assert out[name].loc[t, "zR"] * sig.loc[t, name] == pytest.approx(y[name]["R"])
        assert out[name].loc[t, "ends"] == t + rn.H[name] * pd.Timedelta("15min")


from research.article21 import evaluate as ev


def fake_cmp(p_win=1e-4, centre_hi=0.0, risk_hi=0.0, guard_hi=0.0, calib=(0.005, 0.02), sens_p=0.01):
    def h_entry(p, extra_hi=0.0):
        t = {"p_better": p, "diff": -1.0 if p < 0.5 else 1.0, "rel": -0.05, "rel_ci95": (-0.1, extra_hi)}
        tests = {"IS98": t, "IS98_2b": t, "IS80": {**t, "rel_ci95": (-0.1, centre_hi)}, "MAE": {**t, "rel_ci95": (-0.1, risk_hi)},
                 "B_m1": {**t, "rel_ci95": (-0.1, risk_hi)}}
        cal = {"lower_1pct": (0.01, calib), "upper_1pct": (0.01, calib)}
        return {"origins": 2000, "mean": {"IS98": 1.0}, "tests": tests, "calibration": cal}
    cmp = {}
    for m in ("M1_L3", "M1_L1", "M1_L5", "M2", "M3"):
        p = p_win if m == "M1_L3" else sens_p if m in ("M1_L1", "M1_L5") else 0.5
        cmp[m] = {h: h_entry(p, guard_hi if h == "4h" else -0.01) for h in rn.H}
    return cmp


def test_decide_adopts_a_clear_and_robust_winner():
    verdict, best = ev.decide(fake_cmp())
    assert best == "M1_L3" and verdict["M1_L3"]["passes"] and not verdict["M2"]["passes"]


@pytest.mark.parametrize("kw", [{"p_win": 0.03}, {"centre_hi": 0.03}, {"risk_hi": 0.05}, {"guard_hi": 0.05},
                                {"calib": (0.02, 0.04)}, {"sens_p": 0.5}])
def test_decide_keeps_m0_when_any_condition_fails(kw):
    verdict, best = ev.decide(fake_cmp(**kw))
    assert best is None and not verdict["M1_L3"]["passes"]


def test_block_lengths_follow_the_design():
    assert [ev.block_len(h) for h in rn.H] == [4, 6, 14, 22]


def test_2022_conflict_withholds_adoption():
    c = fake_cmp()
    worse = {m: {h: {"origins": 100, "tests": {"IS98": {"p_better": 0.99}}} for h in rn.H} for m in c}
    assert ev.withheld_by_2022(worse, "M1_L3")
    better = {m: {h: {"origins": 100, "tests": {"IS98": {"p_better": 0.4}}} for h in rn.H} for m in c}
    assert not ev.withheld_by_2022(better, "M1_L3")


def test_unevaluable_challenger_cannot_pass_and_keeps_its_holm_slot():
    c = fake_cmp()
    c["M3"]["120h"] = {"origins": 12, "not_evaluable": True}
    verdict, best = ev.decide(c)
    assert verdict["M3"] == {"not_evaluable": ["120h"], "passes": False} and best == "M1_L3"
    thin = {m: {h: {"origins": 5, "not_evaluable": True} for h in rn.H} for m in c}
    assert not ev.withheld_by_2022(thin, "M1_L3")
