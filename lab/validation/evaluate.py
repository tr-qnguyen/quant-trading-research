"""Module 5 statistics on per-trade R multiples (SPEC section 6, Tier B and C).
Trades are ordered by entry time; R = net P&L / risk amount, so results do not depend on account size.
"""
import math

import numpy as np
import pandas as pd


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def t_test_mean(r):
    """One-sided test of H0: mean R <= 0. Normal approximation to the t distribution (fine for n >= 30).
    Assumes independent trades with finite variance; fat tails make the p-value optimistic."""
    r = np.asarray(r, float)
    if len(r) < 2 or r.std(ddof=1) == 0:
        return np.nan, np.nan
    t = r.mean() / (r.std(ddof=1) / math.sqrt(len(r)))
    return float(t), norm_sf(t)


def block_bootstrap_means(r, block, n_boot, seed):
    """Moving-block bootstrap of the mean: resample overlapping blocks of `block` consecutive trades so that
    dependence between neighbouring trades is kept. block = 1 is the ordinary i.i.d. bootstrap."""
    r = np.asarray(r, float)
    n = len(r)
    block = min(block, n)
    return r[block_indices(n, block, n_boot, seed)].mean(axis=1)


def block_indices(n, block, n_boot, seed):
    """(n_boot, n) index matrix of a moving-block bootstrap; use the same matrix on several series to pair them."""
    block = min(block, n)
    rng = np.random.default_rng(seed)
    k = math.ceil(n / block)
    starts = rng.integers(0, n - block + 1, size=(n_boot, k))
    return (starts[:, :, None] + np.arange(block)).reshape(n_boot, -1)[:, :n]


def sharpe(r, periods=365):
    """Annualised Sharpe of per-period returns along the last axis (zero risk-free rate)."""
    r = np.asarray(r, float)
    return r.mean(axis=-1) / r.std(axis=-1, ddof=1) * math.sqrt(periods)


def bootstrap_ci(r, blocks=(1, 5, 10, 20), n_boot=10000, seed=0, level=0.95):
    """Percentile CI of the mean R for several block lengths (SPEC: report the sensitivity, do not pick one)."""
    lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
    rows = {}
    for b in blocks:
        m = block_bootstrap_means(r, b, n_boot, seed)
        rows[b] = {"ci_low": float(np.quantile(m, lo)), "ci_high": float(np.quantile(m, hi)),
                   "p_mean_le_0": float((m <= 0).mean())}
    return pd.DataFrame(rows).T.rename_axis("block")


def holm(pvalues):
    """Holm step-down adjusted p-values (family-wise error control, valid under any dependence between trials)."""
    p = np.asarray(pvalues, float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(running, 1.0)
    return adj


def top_trade_dependence(r, ks=(1, 3, 5)):
    """Mean R after removing the k best trades: an edge that disappears is carried by a few outliers."""
    s = np.sort(np.asarray(r, float))
    return {f"mean_r_without_top_{k}": float(s[:-k].mean()) if len(s) > k else np.nan for k in ks}


def split_by_time(trades, cut):
    """In-sample = entries before `cut`, out-of-sample = entries at or after it."""
    return trades[trades.entry_time < cut], trades[trades.entry_time >= cut]


def bootstrap_diff(a, b, block, n_boot=10000, seed=0, level=0.95):
    """CI of mean(a) − mean(b) by block-bootstrapping each sample separately (treats them as independent).
    Returns (ci_low, ci_high, share of draws <= 0) — the last is a one-sided p-value for H0: difference <= 0."""
    d = block_bootstrap_means(a, block, n_boot, seed) - block_bootstrap_means(b, block, n_boot, seed + 1)
    return float(np.quantile(d, (1 - level) / 2)), float(np.quantile(d, 1 - (1 - level) / 2)), float((d <= 0).mean())
