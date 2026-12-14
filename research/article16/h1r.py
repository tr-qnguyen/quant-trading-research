"""Article 16 / H1-R: pure functions for the preregistered rule and primary metric
(research/article16_preregistration.md). No data loading, no evaluation here.

Rule: w_d = min((0.40 / sqrt(365)) / sigma_d, 1), sigma_d = sqrt(EWMA(lambda 0.94) daily variance forecast for day d),
decided at the close of d-1 (00:00 UTC), held on day d. Primary metric: dispersion of weekly realised log volatility,
weeks = ISO weeks Monday 00:00 -> Sunday 24:00 UTC.
"""
import numpy as np
import pandas as pd

from lab.signals import volatility

PARAMS = {"lambda": 0.94, "n0": 30, "target_vol_annual": 0.40, "days_per_year": 365, "cap": 1.0,
          "benchmark_weight": 0.79, "block_lengths": [2, 4, 8], "n_boot": 10_000, "seed": 20261208, "alpha": 0.05}


def weights(daily_close, p=PARAMS):
    """Weight held on each day (index = holding day). EWMA on daily log returns; forecast for day d uses returns <= d-1."""
    c = daily_close.sort_index()
    if c.isna().any() or (c.index.to_series().diff().iloc[1:] != pd.Timedelta("1D")).any():
        raise ValueError("daily closes must be consecutive UTC days without NaN (never filled)")
    r = np.log(c).diff().dropna()
    var = volatility.ewma_variance(r ** 2, p["lambda"], p["n0"])        # value at d = forecast for day d
    sigma = np.sqrt(var)
    target = p["target_vol_annual"] / np.sqrt(p["days_per_year"])         # daily units, like sigma
    return np.minimum(target / sigma, p["cap"]).rename("w")


def weekly_log_vol(m15_close, w_daily):
    """Weekly realised log volatility of a position w_d on 15m bars: y_week = 0.5·log Σ (w_d · R_b)², R_b = simple 15m
    return (close_b / close_{b-1} − 1), bar b on day d = floor(open_time). Only complete weeks: 7 days × 96 bars, a
    finite weight every day, and the bar before the week's first bar present. Returns (y, excluded week starts)."""
    c = m15_close.sort_index()
    if str(c.index.tz) != "UTC" or c.index.has_duplicates:
        raise ValueError("15m closes need a UTC index without duplicates")
    contiguous = c.index.to_series().diff() == pd.Timedelta("15min")
    R = (c / c.shift(1) - 1).where(contiguous)
    day = R.index.floor("D")
    w = w_daily.reindex(day).to_numpy()
    x2 = pd.Series((w * R.to_numpy()) ** 2, index=R.index)
    week = (day - pd.to_timedelta(day.day_of_week, unit="D"))                # Monday 00:00 UTC
    g = x2.groupby(week)
    ok = (g.count() == 7 * 96)                                             # count() skips NaN returns / weights
    y = 0.5 * np.log(g.sum()[ok])
    return y.rename("y"), list(ok.index[~ok])


def dispersion(y):
    return float(np.std(np.asarray(y, float), ddof=1))


def ratio(y_managed, y_bench):
    common = y_managed.index.intersection(y_bench.index)
    return dispersion(y_managed[common]) / dispersion(y_bench[common])


def block_bootstrap_ratio(y_managed, y_bench, block, n_boot, seed):
    """Paired moving-block bootstrap over consecutive weeks (non-circular). Returns the n_boot ratios."""
    common = y_managed.index.intersection(y_bench.index)
    a, b = y_managed[common].to_numpy(), y_bench[common].to_numpy()
    n = len(a)
    if n < 2 * block:
        raise ValueError(f"{n} weeks is too few for blocks of {block}")
    rng = np.random.default_rng(seed)
    k = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=(n_boot, k))
    idx = (starts[:, :, None] + np.arange(block)).reshape(n_boot, -1)[:, :n]
    return a[idx].std(axis=1, ddof=1) / b[idx].std(axis=1, ddof=1)


def decide(r_hat, upper_bounds):
    """Preregistered decision on E1b: SUPPORTED if R < 1 and every block length's 95th percentile < 1;
    NOT SUPPORTED if R >= 1; INCONCLUSIVE otherwise."""
    if not np.isfinite([r_hat, *upper_bounds]).all():
        raise ValueError("non-finite ratio or bound: no decision")
    if r_hat >= 1:
        return "NOT SUPPORTED"
    return "SUPPORTED" if all(u < 1 for u in upper_bounds) else "INCONCLUSIVE"
