"""Daily volatility forecasts (research/article8/design.md). Every forecast series is indexed by the day it
forecasts: the value on day t is known at the close of day t − 1 (uses returns up to t − 1 only)."""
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
    r2 = (r ** 2).to_numpy()
    h = np.full(len(r2) + 1, np.nan)       # h[t] = forecast for day t
    h[n0] = r2[:n0].mean()
    for t in range(n0, len(r2)):
        h[t + 1] = lam * h[t] + (1 - lam) * r2[t]
    return pd.Series(h[:-1], index=r.index)


def _garch_loglik(r2, alpha, beta, var):
    """Gaussian quasi log-likelihood (up to constants) for every (alpha, beta) pair at once; variance targeting."""
    omega = (1 - alpha - beta) * var
    h = np.full(alpha.shape, var)
    ll = np.zeros(alpha.shape)
    for x in r2:
        ll -= np.log(h) + x / h
        h = omega + alpha * x + beta * h
    return ll


def fit_garch(r):
    """(alpha, beta, var) by grid search: coarse 0.01 grid, then 0.001 around the best point."""
    r2 = np.asarray(r, float) ** 2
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
    return float(a[i]), float(b[i]), float(var)


def _garch_path(r2, alpha, beta, var):
    """h[t] = variance forecast for r2[t] made before seeing it; h has one extra element for the next day."""
    h = np.empty(len(r2) + 1)
    h[0] = var
    for t, x in enumerate(r2):
        h[t + 1] = (1 - alpha - beta) * var + alpha * x + beta * h[t]
    return h


def garch_forecast(r, min_days=365):
    """Expanding-window GARCH(1,1), re-fitted on the first day of each month; returns (forecasts, fitted params)."""
    r2 = (r ** 2).to_numpy()
    out = pd.Series(np.nan, index=r.index)
    params = {}
    months = r.index.strftime("%Y-%m")
    for i in np.flatnonzero(np.r_[True, months[1:] != months[:-1]]):
        if i < min_days:
            continue
        alpha, beta, var = fit_garch(r.iloc[:i])          # returns before day i only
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
    floor = 0.01 * rv.mean()
    for i in np.flatnonzero(np.r_[True, months[1:] != months[:-1]]):
        if i < min_days:
            continue
        train = x.iloc[:i - 1].join(y.iloc[:i - 1].rename("y")).dropna()   # targets up to day i − 1
        X = np.c_[np.ones(len(train)), train[["d", "w", "m"]].to_numpy()]
        coef = np.linalg.lstsq(X, train.y.to_numpy(), rcond=None)[0]
        end = np.flatnonzero(months == months[i])[-1]
        rows = x.iloc[i - 1:end]                              # features of days i − 1 .. end − 1
        pred = np.c_[np.ones(len(rows)), rows.to_numpy()] @ coef
        out.iloc[i:end + 1] = np.maximum(pred, floor)
    return out


def qlike(rv, h):
    q = rv / h
    return q - np.log(q) - 1


def diebold_mariano(loss_base, loss_model, lags=5):
    """One-sided DM test, H0: the model is not better than the base. Returns (mean loss gain, statistic, p)."""
    d = np.asarray(loss_base - loss_model, float)
    d = d[~np.isnan(d)]
    n, m = len(d), d.mean()
    e = d - m
    var = e @ e / n
    for k in range(1, lags + 1):
        var += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n   # Newey-West (Bartlett) weights
    stat = m / np.sqrt(var / n)
    return m, stat, norm_sf(stat)
