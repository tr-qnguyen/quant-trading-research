import numpy as np
import pandas as pd
import pytest

from lab.validation import evaluate


def test_t_test_mean_known_values():
    t, p = evaluate.t_test_mean([1.0, -1.0] * 50 + [3.0])
    assert t > 0 and 0 < p < 0.5
    t, p = evaluate.t_test_mean(np.full(10, 2.0))
    assert np.isnan(t)


def test_bootstrap_ci_covers_true_mean_and_widens_with_dependence():
    rng = np.random.default_rng(0)
    iid = rng.normal(0.5, 1, 400)
    ci = evaluate.bootstrap_ci(iid, blocks=(1,), n_boot=4000)
    assert ci.ci_low.iloc[0] < 0.5 < ci.ci_high.iloc[0]
    # strongly autocorrelated series: block bootstrap must give a wider interval than i.i.d.
    ar = np.zeros(2000)
    for i in range(1, 2000):
        ar[i] = 0.9 * ar[i - 1] + rng.normal()
    ci = evaluate.bootstrap_ci(ar, blocks=(1, 50), n_boot=2000)
    width = ci.ci_high - ci.ci_low
    assert width.loc[50] > 2 * width.loc[1]


def test_block_bootstrap_keeps_length_and_values():
    r = np.arange(10.0)
    m = evaluate.block_bootstrap_means(r, 3, 50, 1)
    assert m.shape == (50,) and m.min() >= 0 and m.max() <= 9


def test_holm_adjustment():
    adj = evaluate.holm([0.01, 0.04, 0.03, 0.5])
    np.testing.assert_allclose(adj, [0.04, 0.09, 0.09, 0.5])


def test_top_trade_dependence():
    out = evaluate.top_trade_dependence([-1, -1, -1, 100], ks=(1,))
    assert out["mean_r_without_top_1"] == -1


def test_split_by_time():
    t = pd.DataFrame({"entry_time": pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC"), "net_r": [1, 2, 3, 4]})
    a, b = evaluate.split_by_time(t, pd.Timestamp("2024-01-03", tz="UTC"))
    assert a.net_r.tolist() == [1, 2] and b.net_r.tolist() == [3, 4]


def test_bootstrap_diff_detects_shift_and_null():
    rng = np.random.default_rng(1)
    a, b = rng.normal(1.0, 1, 300), rng.normal(0.0, 1, 300)
    lo, hi, p = evaluate.bootstrap_diff(a, b, 1, 4000)
    assert lo < 1.0 < hi and p < 0.01
    lo, hi, p = evaluate.bootstrap_diff(b, b.copy(), 1, 4000)
    assert lo < 0 < hi and 0.3 < p < 0.7
