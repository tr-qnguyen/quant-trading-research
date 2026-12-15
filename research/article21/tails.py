"""Article 21 building blocks (design v2): path simulators M0-M2, EVT-POT for M3, scores and paired inference.

Pure functions on arrays; no data loading. Every fit takes only the past sample it is given: the walk-forward rule is
enforced by the caller (run.py), and tested there.
"""
import math

import numpy as np

from lab.live.state import LAM_15
from lab.validation.evaluate import block_indices

NU_GRID = np.arange(2.5, 30.01, 0.5)
XI_GRID = np.round(np.arange(-0.3, 1.0001, 0.01), 2)


# ---------------------------------------------------------------- innovations
def stationary_indices(n_pool, n_paths, n_steps, mean_len, rng):
    """Stationary bootstrap (Politis-Romano 1994): each step continues the previous pool position + 1 with
    probability 1 - 1/mean_len, else jumps to a uniform random start. Positions wrap inside the pool."""
    idx = np.empty((n_paths, n_steps), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n_pool, n_paths)
    jump = rng.random((n_paths, n_steps)) < 1.0 / mean_len
    fresh = rng.integers(0, n_pool, (n_paths, n_steps))
    for k in range(1, n_steps):
        idx[:, k] = np.where(jump[:, k], fresh[:, k], (idx[:, k - 1] + 1) % n_pool)
    return idx


def student_t_unit(nu, size, rng):
    """Student-t draws rescaled to unit variance (needs nu > 2)."""
    return rng.standard_t(nu, size) * math.sqrt((nu - 2) / nu)


def t_loglik(x, nu):
    """Log-likelihood of x under a unit-variance Student-t with nu degrees of freedom."""
    s2 = (nu - 2) / nu
    c = math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2) - 0.5 * math.log(nu * math.pi * s2)
    return len(x) * c - (nu + 1) / 2 * np.log1p(x ** 2 / (nu * s2)).sum()


def fit_nu(pool, grid=NU_GRID):
    """Maximum-likelihood nu on a grid. The pool is standardized residuals (unit variance by construction)."""
    x = np.asarray(pool, float)
    x = x / x.std()
    return float(grid[int(np.argmax([t_loglik(x, nu) for nu in grid]))])


def innovations(kind, pool, n_paths, n_steps, rng, mean_len=None, nu=None):
    """(n_paths, n_steps) shocks: 'iid' = board FHS (M0), 'block' = stationary bootstrap (M1), 't' = Student-t (M2)."""
    pool = np.asarray(pool, float)
    if kind == "iid":
        return rng.choice(pool, size=(n_paths, n_steps))
    if kind == "block":
        return pool[stationary_indices(len(pool), n_paths, n_steps, mean_len, rng)]
    if kind == "t":
        return student_t_unit(nu, (n_paths, n_steps), rng)
    raise ValueError(kind)


def paths(v0, p_future, e, lam=LAM_15):
    """Cumulative log-return paths from shocks e, with the board's recursion (lab.live.state.simulate):
    r_k = e_k sqrt(v_k p_k), v_{k+1} = v_k (lam + (1 - lam) e_k^2)."""
    n_paths, n = e.shape
    out = np.empty((n_paths, n))
    v = np.full(n_paths, float(v0))
    for k in range(n):
        out[:, k] = e[:, k] * np.sqrt(v * p_future[k])
        v = v * (lam + (1 - lam) * e[:, k] ** 2)
    return np.cumsum(out, axis=1)


# ---------------------------------------------------------------- EVT-POT (M3)
def decluster_runs(times, values, run):
    """Cluster maxima of exceedances: values at `times` (sorted), a new cluster starts when the gap to the previous
    exceedance is >= run. Returns (cluster maxima, number of exceedances)."""
    times, values = np.asarray(times), np.asarray(values, float)
    if len(values) == 0:
        return np.array([]), 0
    new = np.r_[True, np.diff(times) >= run]
    cid = np.cumsum(new) - 1
    maxima = np.full(cid[-1] + 1, -np.inf)
    np.maximum.at(maxima, cid, values)
    return maxima, len(values)


def gpd_loglik(y, xi, beta):
    """GPD log-likelihood of excesses y >= 0; -inf outside the support."""
    if beta <= 0:
        return -np.inf
    if abs(xi) < 1e-9:
        return -len(y) * math.log(beta) - y.sum() / beta
    z = 1 + xi * y / beta
    if np.any(z <= 0):
        return -np.inf
    return -len(y) * math.log(beta) - (1 + 1 / xi) * np.log(z).sum()


def gpd_fit(y, xi_grid=XI_GRID):
    """Maximum likelihood (xi, beta) by profile likelihood: for each xi on the grid, beta by a log-spaced grid
    search refined once. Returns xi, beta, the profile log-likelihood array and a 90% profile CI for xi."""
    y = np.asarray(y, float)
    m = y.mean()

    def best_beta(xi):
        lo, hi = math.log(m * 0.02), math.log(m * 50)
        for _ in range(2):
            grid = np.exp(np.linspace(lo, hi, 200))
            ll = np.array([gpd_loglik(y, xi, b) for b in grid])
            i = int(np.argmax(ll))
            lo, hi = math.log(grid[max(i - 1, 0)]), math.log(grid[min(i + 1, len(grid) - 1)])
        return grid[i], ll[i]

    fits = [best_beta(xi) for xi in xi_grid]
    prof = np.array([f[1] for f in fits])
    i = int(np.argmax(prof))
    inside = xi_grid[prof >= prof[i] - 1.353]          # chi2(1) 90% / 2: profile-likelihood interval
    return {"xi": float(xi_grid[i]), "beta": float(fits[i][0]), "xi_ci90": (float(inside.min()), float(inside.max()))}


def evt_quantile(losses, times, run, p, u_q=0.90, min_clusters=30):
    """McNeil-Frey style tail quantile of a loss variable (larger = worse) at exceedance probability p.

    u = u_q quantile of past losses; exceedances declustered by runs; GPD on cluster-max excesses; extremal index
    theta = clusters / exceedances. q_p = u + beta/xi ((p / (theta Fbar_u))^(-xi) - 1). None if too few clusters."""
    losses = np.asarray(losses, float)
    u = float(np.quantile(losses, u_q))
    sel = losses > u
    maxima, n_exc = decluster_runs(np.asarray(times)[sel], losses[sel], run)
    if len(maxima) < min_clusters:
        return None
    fit = gpd_fit(maxima - u)
    theta = len(maxima) / n_exc
    fbar = n_exc / len(losses)
    ratio = p / (theta * fbar)
    xi, beta = fit["xi"], fit["beta"]
    q = u + (beta * math.log(1 / ratio) if abs(xi) < 1e-9 else beta / xi * (ratio ** (-xi) - 1))
    return {"q": float(q), "u": u, "clusters": int(len(maxima)), "exceedances": int(n_exc), "theta": theta, **fit}


# ---------------------------------------------------------------- scores and inference
def interval_score(lo, hi, y, level):
    """Gneiting-Raftery interval score of the central `level` band (lower is better)."""
    a = 1 - level
    return (hi - lo) + 2 / a * np.maximum(lo - y, 0) + 2 / a * np.maximum(y - hi, 0)


def pinball(q, y, alpha):
    """Quantile (pinball) loss of the alpha-quantile forecast q (lower is better)."""
    d = np.asarray(y, float) - np.asarray(q, float)
    return np.maximum(alpha * d, (alpha - 1) * d)


def brier(prob, outcome):
    return (np.asarray(prob, float) - np.asarray(outcome, float)) ** 2


def paired_test(s_new, s_old, block, n_boot=5000, seed=0):
    """Paired moving-block bootstrap on per-origin scores (same blocks for both models).

    Returns mean difference d = new - old, one-sided p for 'new better' (H0: E[d] >= 0, recentred bootstrap), and a
    95% CI of the relative change mean(new)/mean(old) - 1."""
    a, b = np.asarray(s_new, float), np.asarray(s_old, float)
    idx = block_indices(len(a), block, n_boot, seed)
    d = a - b
    dbar = d.mean()
    boot = d[idx].mean(axis=1)
    p = float(((boot - dbar) <= dbar).mean())
    rel = a[idx].mean(axis=1) / b[idx].mean(axis=1) - 1
    return {"diff": float(dbar), "p_better": p, "rel": float(a.mean() / b.mean() - 1),
            "rel_ci95": (float(np.quantile(rel, 0.025)), float(np.quantile(rel, 0.975)))}


def rate_ci(hits, block, n_boot=5000, seed=0, level=0.90):
    """Block-bootstrap CI of an event rate from a 0/1 series (overlapping windows are dependent)."""
    x = np.asarray(hits, float)
    m = x[block_indices(len(x), block, n_boot, seed)].mean(axis=1)
    return float(x.mean()), (float(np.quantile(m, (1 - level) / 2)), float(np.quantile(m, 1 - (1 - level) / 2)))
