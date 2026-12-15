import numpy as np
import pandas as pd

from research.article21 import tails as tl
from research.article22 import run as r22
from research.article23 import evt


def overlapping_sums(n, h, seed):
    """Dependent series like overlapping h-bar returns: consecutive values share h-1 of their h fat-tailed terms."""
    e = np.random.default_rng(seed).standard_t(4, n + h)
    return np.convolve(e, np.ones(h), "valid")[:n]


def test_marginal_quantile_hits_its_rate_on_strongly_dependent_data():
    h = 24
    big = overlapping_sums(400_000, h, 0)
    # one dependent fit sample holds only ~2 500 independent windows, so the rate is averaged over fit samples
    rates, thetas = [], []
    for seed in range(1, 7):
        fit = overlapping_sums(60_000, h, seed)
        q = evt.evt_quantile_marginal(fit, np.arange(len(fit)), h, 0.01)
        rates.append((big > q["q"]).mean())
        thetas.append(q["theta"])
    assert 0.007 < np.mean(rates) < 0.013
    assert max(thetas) < 0.3                                  # the data really is clustered


def test_article21_formula_fails_on_the_same_data():
    h = 24
    fit = overlapping_sums(60_000, h, 1)
    old = tl.evt_quantile(fit, np.arange(len(fit)), h, 0.01)
    new = evt.evt_quantile_marginal(fit, np.arange(len(fit)), h, 0.01)
    assert old["q"] < new["u"] < new["q"]                     # theta pushed the old "1% quantile" inside the threshold


def test_marginal_quantile_refuses_too_few_clusters():
    x = overlapping_sums(2_000, 200, 3)
    assert evt.evt_quantile_marginal(x, np.arange(len(x)), 200, 0.01) is None


def test_article22_origins_stay_in_the_test_year_with_full_windows():
    idx = pd.date_range(pd.Timestamp("2025-11-01", tz="UTC"), r22.LAST_BAR, freq="15min")
    o = r22.test_origins(idx, idx[-1])
    assert o[0] == pd.Timestamp("2025-12-03 07:00", tz="UTC")
    assert set(o.hour) == {7, 13}
    assert (o + 480 * pd.Timedelta("15min") <= r22.LAST_BAR + pd.Timedelta("15min")).all()
    assert o[-1] + 480 * pd.Timedelta("15min") > r22.LAST_BAR - pd.Timedelta("1D")
