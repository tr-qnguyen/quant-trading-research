"""Synthetic inputs here test the software only; they are never evidence about any strategy."""
import numpy as np
import pandas as pd
import pytest

from lab.validation import montecarlo as mc


def rng():
    return np.random.default_rng(0)


def test_iid_draws_only_observed_values():
    r = np.array([-1.0, 2.0, 0.5])
    p = mc.resample_iid(r, 50, 20, rng())
    assert p.shape == (50, 20) and set(np.unique(p)) <= set(r)


def test_block_keeps_consecutive_runs():
    r = np.arange(10.0)
    p = mc.resample_block(r, 5, 9, 3, rng())
    for row in p:
        for b in range(3):
            blk = row[3 * b: 3 * b + 3]
            assert all((blk[i + 1] - blk[i]) % 10 == 1 for i in range(2))


def test_conditional_respects_regime_pools():
    r = np.array([-1.0, -1.0, 3.0, 3.0])
    reg = np.array(["a", "a", "b", "b"])
    p = mc.resample_conditional(r, reg, ["a", "b", "a"], 20, rng())
    assert (p[:, [0, 2]] == -1).all() and (p[:, 1] == 3).all()
    with pytest.raises(ValueError):
        mc.resample_conditional(r, reg, ["c"], 2, rng())


def test_equity_and_drawdown_hand_computed():
    eq = mc.equity_paths(np.array([[1.0, -1.0, -1.0]]), 0.1)
    assert np.allclose(eq, [[1.1, 0.99, 0.891]])
    assert np.isclose(mc.max_drawdown(eq)[0], 1 - 0.891 / 1.1)
    assert np.isclose(mc.max_drawdown(np.array([[0.9, 1.2]]))[0], 0.1)  # start equity is a peak


def test_wipeout_floor_and_loss_run():
    assert mc.equity_paths(np.array([[-20.0, 1.0]]), 0.1)[0, -1] == 0
    assert mc.longest_loss_run(np.array([[-1, -1, 1, -1, -1, -1, 2]]))[0] == 3


def test_stressed_cost_doubles_cost():
    assert np.allclose(mc.stressed_r([1.0, -1.0], [0.9, -1.2], 2.0), [0.8, -1.4])
    assert np.allclose(mc.stressed_r([1.0], [0.9], 1.0), [0.9])


def test_zero_edge_gives_no_systematic_profit():
    r = np.tile([-1.0, 1.0], 100)
    s = mc.summarize(mc.resample_iid(r, 4000, 100, rng()), 0.01)
    assert abs(s["mean_r"]) < 0.01 and s["final_return_p05"] < 0 < s["final_return_p95"]


def test_entry_regimes_no_lookahead():
    idx = pd.date_range("2020-01-01", periods=600, freq="D", tz="UTC")
    close = pd.Series(np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, 600))), index=idx)
    t = idx[[100, 400, 500]]
    base = mc.entry_regimes(t, close)
    shocked = close.copy()
    shocked.iloc[401:] *= np.exp(np.cumsum(np.full(199, 0.2)))  # change only the future after t[1]
    after = mc.entry_regimes(t, shocked)
    assert pd.isna(base.iloc[0])  # too little history
    assert base.iloc[1] == after.iloc[1]
    assert base.iloc[1] in {"hivol_up", "hivol_down", "lovol_up", "lovol_down"}
