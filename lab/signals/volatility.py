"""Daily volatility forecasts (research/article8/design.md). Every forecast series is indexed by the day it
forecasts: the value on day t is known at the close of day t − 1 (uses returns up to t − 1 only)."""
import math

import numpy as np
import pandas as pd

from lab.validation.evaluate import norm_sf


def daily_returns(daily):
    return np.log(daily.close).diff().dropna()


def realized_variance(m15):
    """Sum of squared M15 log returns per UTC day (the first return of a day spans the previous close)."""
    r = np.log(m15.close).diff()
    return (r ** 2).groupby(m15.index.floor("D")).sum(min_count=90)


def rw_forecast(r, n=30):
    return (r ** 2).rolling(n).mean().shift(1)


def ewma_forecast(r, lam=0.94, n0=30):
    return ewma_variance(r ** 2, lam, n0)


def ewma_variance(x2, lam=0.94, n0=30):
    """EWMA of any per-period variance proxy x2 (r² or a realized variance): value at t = forecast for period t,
    using x2 up to t − 1. Start = mean of the first n0 values."""
    v = np.asarray(x2, float)
    h = np.full(len(v) + 1, np.nan)
    h[n0] = v[:n0].mean()
    for t in range(n0, len(v)):
        h[t + 1] = lam * h[t] + (1 - lam) * v[t]
    return pd.Series(h[:-1], index=x2.index)


NU_GRID = np.array([4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 60], float)


def _family_loglik(r, alpha, beta, gamma, nu, var):
    """Log-likelihood (up to a constant common to all parameters) of GJR-GARCH(1,1) with variance targeting, for
    arrays of parameters at once. gamma = 0 gives GARCH(1,1). nu = inf: Gaussian; finite nu: standardised Student-t
    (variance h), log f = c(nu) − ½ ln h − (nu+1)/2 · ln(1 + r² / ((nu − 2) h))."""
    omega = (1 - alpha - beta - gamma / 2) * var       # E[1(r<0)] = 1/2 for a symmetric innovation
    gauss = np.isinf(nu)
    nu_f = np.where(gauss, 30.0, nu)
    c = np.array([math.lgamma((n + 1) / 2) - math.lgamma(n / 2) for n in nu_f.ravel()]).reshape(nu_f.shape) \
        - 0.5 * np.log(np.pi * (nu_f - 2))
    h = np.full(alpha.shape, var)
    ll = np.where(gauss, 0.0, c * len(r))
    for x in r:
        x2 = x * x
        ll -= np.where(gauss, 0.5 * (np.log(h) + x2 / h), 0.5 * np.log(h) + (nu_f + 1) / 2 * np.log1p(x2 / ((nu_f - 2) * h)))
        h = omega + (alpha + gamma * (x < 0)) * x2 + beta * h
    return ll


# Version of the fit_garch_family estimator. "grid-v1": coarse + one fine grid only (article 15 run of 2026-12-07);
# it can stop short of the likelihood maximum when the optimum lies near alpha + beta + gamma/2 = 0.999 (coarse points
# beyond the constraint are dropped and the fine grid spans one coarse step only). "grid+pattern-v2": the same grid,
# then a pattern search to the constrained maximum (research/asset_data_model_review.md F.3).
ESTIMATOR_VERSION = "grid+pattern-v2"
LEGACY_ESTIMATOR = "grid-v1"


def _feasible(a, b, g):
    return (a >= 0) & (a <= 0.3) & (b >= 0.5) & (g >= 0) & (g <= 0.3) & (a + b + g / 2 < 0.999)


def _pattern_search(r, a, b, g, nu, var, asym, step=0.002, tol=1e-4):
    """Maximise _family_loglik over (alpha, beta[, gamma]) for fixed nu from a feasible start: evaluate the 5^k
    neighbourhood (offsets -2..2 steps), move to its best point; halve the step when the centre is best; stop when the
    step is below tol. Monotone in the log-likelihood, never leaves the feasible region."""
    offs = np.arange(-2, 3) * 1.0
    best = _family_loglik(r, np.array([a]), np.array([b]), np.array([g]), np.array([nu]), var)[0]
    while step >= tol:
        da, db, dg = (x.ravel() for x in np.meshgrid(offs, offs, offs if asym else np.zeros(1)))
        ca, cb, cg = a + da * step, b + db * step, g + dg * step
        ok = _feasible(ca, cb, cg)
        ll = _family_loglik(r, ca[ok], cb[ok], cg[ok], np.full(ok.sum(), nu), var)
        i = int(np.argmax(ll))
        if ll[i] > best + 1e-9:
            a, b, g, best = float(ca[ok][i]), float(cb[ok][i]), float(cg[ok][i]), float(ll[i])
        else:
            step /= 2
    return a, b, g


def fit_garch_family(r, asym=False, dist="normal", estimator=ESTIMATOR_VERSION):
    """(alpha, beta, gamma, nu, var) maximising _family_loglik: coarse grid, a finer grid around the best point, then
    (estimator "grid+pattern-v2") a pattern search over alpha, beta, gamma at the grid's nu. Constraints: alpha, gamma in
    [0, 0.3], 0.5 <= beta, alpha + beta + gamma/2 < 0.999. Raises ValueError on non-finite input or likelihood (a failed
    fit is never replaced by default parameters)."""
    if estimator not in (ESTIMATOR_VERSION, LEGACY_ESTIMATOR):
        raise ValueError(f"unknown estimator {estimator}")
    r = np.asarray(r, float)
    if not len(r) or not np.isfinite(r).all():
        raise ValueError("GARCH fit: returns must be finite and non-empty")
    var = (r ** 2).mean()
    nus = NU_GRID if dist == "t" else np.array([np.inf])
    step = 0.02 if (asym or dist == "t") else 0.01
    ga = np.arange(0, 0.301, step) if asym else np.array([0.0])
    a, b, g, n = (x.ravel() for x in np.meshgrid(np.arange(0, 0.301, step), np.arange(0.5, 0.9991, step), ga, nus))
    ok = a + b + g / 2 < 0.999
    a, b, g, n = a[ok], b[ok], g[ok], n[ok]
    i = np.argmax(_family_loglik(r, a, b, g, n, var))
    a0, b0, g0, n0 = a[i], b[i], g[i], n[i]
    fine = step / 5
    ga = np.arange(max(g0 - step, 0), g0 + step + 1e-9, fine) if asym else np.array([0.0])
    a, b, g = (x.ravel() for x in np.meshgrid(np.arange(max(a0 - step, 0), a0 + step + 1e-9, fine),
                                             np.arange(b0 - step, b0 + step + 1e-9, fine), ga))
    ok = (a + b + g / 2 < 0.999) & (b >= 0.5) & (a <= 0.3) & (g <= 0.3)
    a, b, g = a[ok], b[ok], g[ok]
    n = np.full(a.shape, n0)
    ll = _family_loglik(r, a, b, g, n, var)
    if not np.isfinite(ll).any():
        raise ValueError("GARCH fit: no finite log-likelihood on the grid")
    i = int(np.nanargmax(np.where(np.isfinite(ll), ll, np.nan)))
    a1, b1, g1 = float(a[i]), float(b[i]), float(g[i])
    if estimator == ESTIMATOR_VERSION:
        a1, b1, g1 = _pattern_search(r, a1, b1, g1, n0, var, asym)
    return a1, b1, g1, float(n0), float(var)


def garch_family_forecast(r, asym=False, dist="normal", min_days=365, estimator=ESTIMATOR_VERSION):
    """Expanding-window GJR/GARCH forecasts re-fitted on the first day of each month (returns before that day only).
    Value at t = variance forecast for day t. Returns (forecasts, params by refit date)."""
    x = r.to_numpy()
    out = pd.Series(np.nan, index=r.index)
    params = {}
    months = r.index.strftime("%Y-%m")
    for i in np.flatnonzero(np.r_[True, months[1:] != months[:-1]]):
        if i < min_days:
            continue
        alpha, beta, gamma, nu, var = fit_garch_family(x[:i], asym, dist, estimator)
        params[r.index[i]] = (alpha, beta, gamma, nu, var)
        end = np.flatnonzero(months == months[i])[-1]
        omega = (1 - alpha - beta - gamma / 2) * var
        h = var
        for t in range(end + 1):            # filter from the start with the new parameters, as _garch_path does
            if t >= i:
                out.iloc[t] = h
            h = omega + (alpha + gamma * (x[t] < 0)) * x[t] ** 2 + beta * h
    return out, pd.DataFrame(params, index=["alpha", "beta", "gamma", "nu", "var"]).T


def _garch_loglik(r2, alpha, beta, var):
    """Gaussian quasi log-likelihood (up to constants) for every (alpha, beta) pair at once; variance targeting."""
    omega = (1 - alpha - beta) * var
    h = np.full(alpha.shape, var)
    ll = np.zeros(alpha.shape)
    for x in r2:
        ll -= np.log(h) + x / h
        h = omega + alpha * x + beta * h
    return ll


def fit_garch(r, estimator=ESTIMATOR_VERSION):
    """(alpha, beta, var): coarse 0.01 grid, then 0.001 around the best point; estimator "grid+pattern-v2" adds the
    pattern search of fit_garch_family (gamma = 0, Gaussian), which reaches the constrained maximum that the grid can
    miss (NQ, 2000 returns: log-likelihood 11.4 higher). "grid-v1" reproduces articles 8, 12 and the 2026-12-07 run."""
    if estimator not in (ESTIMATOR_VERSION, LEGACY_ESTIMATOR):
        raise ValueError(f"unknown estimator {estimator}")
    x = np.asarray(r, float)
    if not len(x) or not np.isfinite(x).all():
        raise ValueError("GARCH fit: returns must be finite and non-empty")
    r2 = x ** 2
    var = r2.mean()
    a, b = np.meshgrid(np.arange(0, 0.301, 0.01), np.arange(0.5, 0.9991, 0.01))
    ok = a + b < 0.999
    a, b = a[ok], b[ok]
    i = np.argmax(_garch_loglik(r2, a, b, var))
    a0, b0 = a[i], b[i]
    a, b = np.meshgrid(np.arange(max(a0 - 0.01, 0), a0 + 0.0101, 0.001), np.arange(b0 - 0.01, b0 + 0.0101, 0.001))
    ok = (a + b < 0.999) & (b >= 0.5) & (a <= 0.3)
    a, b = a[ok], b[ok]
    i = np.argmax(_garch_loglik(r2, a, b, var))
    a1, b1 = float(a[i]), float(b[i])
    if estimator == ESTIMATOR_VERSION:
        a1, b1, _ = _pattern_search(x, a1, b1, 0.0, np.inf, var, asym=False)
    return a1, b1, float(var)


def _garch_path(r2, alpha, beta, var):
    """h[t] = variance forecast for r2[t] made before seeing it; h has one extra element for the next day."""
    h = np.empty(len(r2) + 1)
    h[0] = var
    for t, x in enumerate(r2):
        h[t + 1] = (1 - alpha - beta) * var + alpha * x + beta * h[t]
    return h


def garch_forecast(r, min_days=365, estimator=ESTIMATOR_VERSION):
    """Expanding-window GARCH(1,1), re-fitted on the first day of each month; returns (forecasts, fitted params)."""
    r2 = (r ** 2).to_numpy()
    out = pd.Series(np.nan, index=r.index)
    params = {}
    months = r.index.strftime("%Y-%m")
    for i in np.flatnonzero(np.r_[True, months[1:] != months[:-1]]):
        if i < min_days:
            continue
        alpha, beta, var = fit_garch(r.iloc[:i], estimator)          # returns before day i only
        params[r.index[i]] = (alpha, beta, var)
        end = np.flatnonzero(months == months[i])[-1]
        h = _garch_path(r2[:end + 1], alpha, beta, var)
        out.iloc[i:end + 1] = h[i:end + 1]
    return out, pd.DataFrame(params, index=["alpha", "beta", "var"]).T


def har_forecast(rv, min_days=365):
    """HAR-RV (Corsi 2009): next-day RV on today's, 5-day and 22-day mean RV; expanding OLS, monthly re-fit."""
    x = pd.DataFrame({"d": rv, "w": rv.rolling(5).mean(), "m": rv.rolling(22).mean()})
    y = rv.shift(-1)                                       # row t predicts day t + 1
    out = pd.Series(np.nan, index=rv.index)
    months = rv.index.strftime("%Y-%m")
    for i in np.flatnonzero(np.r_[True, months[1:] != months[:-1]]):
        if i < min_days:
            continue
        train = x.iloc[:i - 1].join(y.iloc[:i - 1].rename("y")).dropna()   # targets up to day i − 1
        X = np.c_[np.ones(len(train)), train[["d", "w", "m"]].to_numpy()]
        coef = np.linalg.lstsq(X, train.y.to_numpy(), rcond=None)[0]
        end = np.flatnonzero(months == months[i])[-1]
        rows = x.iloc[i - 1:end]                              # features of days i − 1 .. end − 1
        pred = np.c_[np.ones(len(rows)), rows.to_numpy()] @ coef
        floor = 0.01 * rv.iloc[:i].mean()                    # RV known before day i only (no look-ahead)
        out.iloc[i:end + 1] = np.maximum(pred, floor)
    return out


def qlike(rv, h):
    q = rv / h
    return q - np.log(q) - 1


def diebold_mariano(loss_base, loss_model, lags=5):
    """One-sided DM test, H0: the model is not better than the base. Returns (mean loss gain, statistic, p)."""
    d = np.asarray(loss_base - loss_model, float)
    d = d[~np.isnan(d)]
    if not d.any():                                            # identical forecasts: no test exists (see dm_status)
        return 0.0, np.nan, np.nan
    n, m = len(d), d.mean()
    e = d - m
    var = e @ e / n
    for k in range(1, lags + 1):
        var += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n   # Newey-West (Bartlett) weights
    stat = m / np.sqrt(var / n)
    return m, stat, norm_sf(stat)


def dm_status(loss_base, loss_model):
    """"IDENTICAL_FORECAST" when the two loss series are equal on every common day (the DM statistic is 0/0 and its
    p-value is reported as NaN, never as 0 or 1); "OK" otherwise."""
    d = np.asarray(loss_base - loss_model, float)
    return "OK" if d[~np.isnan(d)].any() else "IDENTICAL_FORECAST"


# ---------------------------------------------------------------- EGARCH(1,1), Gaussian QML (benchmark v3)
# ln h_{t+1} = (1 - beta)(ln vbar + c) + beta ln h_t + alpha (|z_t| - sqrt(2/pi)) + gamma z_t,  z_t = r_t / sqrt(h_t).
# Positivity holds by construction (log variance); stationary when |beta| < 1. c shifts the long-run log variance away
# from ln vbar (vbar = mean r^2 of the training returns): E[ln h] differs from ln E[h] (Jensen), so c is estimated.
# gamma < 0 means falling prices raise variance; unlike GJR (alpha >= 0), positive returns may lower it.
EGARCH_BOUNDS = {"c": (-1.0, 1.0), "alpha": (0.0, 0.5), "beta": (0.5, 0.999), "gamma": (-0.5, 0.5)}
_EK = np.sqrt(2 / np.pi)


def _egarch_loglik(r, c, a, b, g, var):
    """Gaussian log-likelihood (constants dropped) for every parameter vector at once; h_1 = vbar. -inf where the
    recursion leaves the finite range."""
    lv = np.log(var)
    lh = np.full(a.shape, lv)
    ll = np.zeros(a.shape)
    with np.errstate(over="ignore", invalid="ignore"):
        for x in r:
            z = x * np.exp(-lh / 2)
            ll -= 0.5 * (lh + z * z)
            lh = (1 - b) * (lv + c) + b * lh + a * (np.abs(z) - _EK) + g * z
            lh = np.clip(lh, lv - 30, lv + 30)                # keeps exp finite; such points have a very low ll
    return np.where(np.isfinite(ll), ll, -np.inf)


def _egarch_feasible(c, a, b, g):
    ok = np.ones(np.shape(a), bool)
    for v, k in ((c, "c"), (a, "alpha"), (b, "beta"), (g, "gamma")):
        lo, hi = EGARCH_BOUNDS[k]
        ok &= (v >= lo) & (v <= hi)
    return ok


def fit_egarch(r, step=0.01, tol=1e-4):
    """(c, alpha, beta, gamma, vbar): coarse grid, then the 4-d pattern search of _pattern_search (3^4 neighbourhood,
    step halved when the centre is best, stop below tol). Raises ValueError on non-finite input or likelihood."""
    r = np.asarray(r, float)
    if not len(r) or not np.isfinite(r).all():
        raise ValueError("EGARCH fit: returns must be finite and non-empty")
    var = (r ** 2).mean()
    c, a, b, g = (x.ravel() for x in np.meshgrid([-0.4, 0.0, 0.4], np.arange(0, 0.301, 0.05),
                                                  [0.85, 0.9, 0.94, 0.97, 0.985, 0.995], np.arange(-0.3, 0.101, 0.05)))
    ll = _egarch_loglik(r, c, a, b, g, var)
    if not np.isfinite(ll).any():
        raise ValueError("EGARCH fit: no finite log-likelihood on the grid")
    i = int(np.argmax(ll))
    x, best = np.array([c[i], a[i], b[i], g[i]]), ll[i]
    offs = np.stack([m.ravel() for m in np.meshgrid(*[np.arange(-1, 2)] * 4)], axis=1)
    while step >= tol:
        cand = x + offs * step
        ok = _egarch_feasible(*cand.T)
        cand = cand[ok]
        cl = _egarch_loglik(r, *cand.T, var)
        j = int(np.argmax(cl))
        if cl[j] > best + 1e-9:
            x, best = cand[j], cl[j]
        else:
            step /= 2
    return float(x[0]), float(x[1]), float(x[2]), float(x[3]), float(var)


def egarch_forecast(r, min_days=365):
    """Expanding-window EGARCH(1,1) re-fitted on the first day of each month (returns before that day only), filtered
    from the start with the new parameters, as garch_family_forecast. Returns (forecasts, params by refit date)."""
    x = r.to_numpy()
    out = pd.Series(np.nan, index=r.index)
    params = {}
    months = r.index.strftime("%Y-%m")
    for i in np.flatnonzero(np.r_[True, months[1:] != months[:-1]]):
        if i < min_days:
            continue
        c, a, b, g, var = fit_egarch(x[:i])
        params[r.index[i]] = (c, a, b, g, var)
        end = np.flatnonzero(months == months[i])[-1]
        lv = np.log(var)
        lh = lv
        for t in range(end + 1):
            if t >= i:
                out.iloc[t] = np.exp(lh)
            z = x[t] * np.exp(-lh / 2)
            lh = np.clip((1 - b) * (lv + c) + b * lh + a * (abs(z) - _EK) + g * z, lv - 30, lv + 30)
    return out, pd.DataFrame(params, index=["c", "alpha", "beta", "gamma", "var"]).T
