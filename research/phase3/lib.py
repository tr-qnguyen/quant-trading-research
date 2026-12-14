"""Phase 3 helpers (research/phase3/design.md): momentum variants and states, variance ratio, forecast intervals,
reaction lag, momentum x volatility states, price-path Monte Carlo. Pure functions: inputs are never modified.

Timing convention: a value at row t uses data <= t; anything named y_* / forward_* is a label built from the future.
"""
import math

import numpy as np
import pandas as pd

from lab.validation.evaluate import norm_sf
from research.foundation.momentum.run import features

LAM = 0.94
STATE_THRESHOLD = 0.5
MC_HORIZONS = (1, 2, 5, 10, 20)
PINBALL_Q = (0.01, 0.05, 0.1, 0.5, 0.9, 0.95, 0.99)


# ---------------------------------------------------------------- momentum signals and labels
def forward_return(ret, h):
    """y_h,t = r_{t+1} + ... + r_{t+h} (log); NaN if any of them is missing."""
    return ret.rolling(h, min_periods=h).sum().shift(-h)


def percentile_signal(x, window, min_obs=120):
    """Share of the previous `window` valid values of x (t excluded) that are below x_t, minus 0.5."""
    a = x.to_numpy(float)
    out = np.full(len(a), np.nan)
    for t in range(len(a)):
        if not np.isfinite(a[t]):
            continue
        past = a[max(0, t - window):t]
        past = past[np.isfinite(past)]
        if len(past) >= min_obs:
            out[t] = (past < a[t]).mean() - 0.5
    return pd.Series(out, x.index)


def momentum_signals(df, n, pct_window):
    """logroc, roc, z (momentum v1.1 definitions) and pct for one lookback n."""
    f = features(df, n)
    return pd.DataFrame({"logroc": f.roc, "roc": np.expm1(f.roc), "z": f.z,
                         "pct": percentile_signal(f.roc, pct_window)}, index=df.index)


def wilson(k, n, z=1.96):
    if n <= 0:
        return [np.nan, np.nan]
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [float(c - w), float(c + w)]


def classification(signal, y, h=1):
    """signal > 0 predicts up (y > 0). Wilson CIs use N_eff = N / h (overlapping outcomes)."""
    d = pd.DataFrame({"s": signal, "y": y}).dropna()
    d = d[(d.s != 0) & (d.y != 0)]
    n = len(d)
    if n == 0:
        return {"n": 0}
    pred, up = d.s > 0, d.y > 0
    tp, fp = int((pred & up).sum()), int((pred & ~up).sum())
    fn, tn = int((~pred & up).sum()), int((~pred & ~up).sum())
    acc, base = (tp + tn) / n, up.mean()
    neff = max(1, round(n / h))

    def ratio(a, b):
        return a / (a + b) if a + b else np.nan
    return {"n": n, "n_eff": neff, "accuracy": acc, "accuracy_ci": wilson(acc * neff, neff),
            "majority_rate": float(max(base, 1 - base)), "up_share": float(base),
            "balanced_accuracy": float((ratio(tp, fn) + ratio(tn, fp)) / 2),
            "precision_up": ratio(tp, fp), "recall_up": ratio(tp, fn),
            "precision_down": ratio(tn, fn), "recall_down": ratio(tn, fp),
            "share_predicted_up": float(pred.mean())}


# ---------------------------------------------------------------- persistence
def variance_ratio(r, q):
    """Lo-MacKinlay (1988) VR(q) with overlapping q-sums and the heteroskedasticity-robust z* (theta*).
    VR > 1: returns continue (momentum); VR < 1: they revert. Returns (vr, z, two-sided p)."""
    x = np.asarray(pd.Series(r).dropna(), float)
    T = len(x)
    if T <= 2 * q:
        return np.nan, np.nan, np.nan
    mu = x.mean()
    e = x - mu
    var_a = e @ e / (T - 1)
    s = np.r_[0.0, np.cumsum(x)]
    m = q * (T - q + 1) * (1 - q / T)
    var_c = ((s[q:] - s[:-q] - q * mu) ** 2).sum() / m
    vr = var_c / var_a
    e2, den = e ** 2, (e @ e) ** 2
    theta = sum((2 * (q - j) / q) ** 2 * T * (e2[j:] @ e2[:-j]) / den for j in range(1, q))
    z = math.sqrt(T) * (vr - 1) / math.sqrt(theta)   # Var(VR) ~ theta / T
    return float(vr), float(z), float(2 * norm_sf(abs(z)))


def ljung_box(x, lags=5):
    """Q = n(n+2) sum rho_k^2 / (n-k); p from chi-square(lags) via the Wilson-Hilferty normal approximation."""
    x = np.asarray(x, float)
    n = len(x)
    e = x - x.mean()
    rho = [(e[k:] @ e[:-k]) / (e @ e) for k in range(1, lags + 1)]
    q = n * (n + 2) * sum(r * r / (n - k) for k, r in enumerate(rho, 1))
    zz = ((q / lags) ** (1 / 3) - (1 - 2 / (9 * lags))) / math.sqrt(2 / (9 * lags))
    return float(q), float(norm_sf(zz)), [float(r) for r in rho]


def runs_test(b):
    """Wald-Wolfowitz runs test on a boolean sequence; two-sided p. Few runs = streaky (dependent) outcomes."""
    b = np.asarray(b, bool)
    n1, n2 = int(b.sum()), int((~b).sum())
    n = n1 + n2
    if n1 == 0 or n2 == 0:
        return np.nan, np.nan, np.nan
    runs = 1 + int((b[1:] != b[:-1]).sum())
    mu = 2 * n1 * n2 / n + 1
    var = 2 * n1 * n2 * (2 * n1 * n2 - n) / (n * n * (n - 1))
    z = (runs - mu) / math.sqrt(var)
    return runs, float(mu), float(2 * norm_sf(abs(z)))


# ---------------------------------------------------------------- states
def momentum_states(z65, z14, thr=STATE_THRESHOLD):
    s = pd.Series("SIDEWAYS", index=z65.index, dtype=object)
    s[(z65 > thr) & (z14 > 0)] = "UP_TREND"
    s[(z65 > thr) & (z14 <= 0)] = "PULLBACK_UP"
    s[(z65 < -thr) & (z14 < 0)] = "DOWN_TREND"
    s[(z65 < -thr) & (z14 >= 0)] = "REBOUND_DOWN"
    return s.where(z65.notna() & z14.notna())


def conflict_states(l130, l65):
    s = np.where(l130 > 0, "130+", "130-").astype(object) + np.where(l65 > 0, "/65+", "/65-").astype(object)
    return pd.Series(s, index=l130.index).where(l130.notna() & l65.notna())


def vol_states(sigma, window=730, min_obs=250, lag=5):
    """Direction: sigma_t / sigma_{t-lag} > 1 = RISING. Level: sigma_t above the median of the previous `window`
    values (t excluded; at least min_obs) = HIGH. Both use sigma known at t only."""
    a = sigma.to_numpy(float)
    level = np.full(len(a), None, dtype=object)
    for t in range(len(a)):
        past = a[max(0, t - window):t]
        past = past[np.isfinite(past)]
        if np.isfinite(a[t]) and len(past) >= min_obs:
            level[t] = "HIGH" if a[t] > np.median(past) else "LOW"
    ratio = sigma / sigma.shift(lag)
    direction = pd.Series(np.where(ratio > 1, "RISING", "FALLING"), index=sigma.index, dtype=object).where(ratio.notna())
    return direction, pd.Series(level, index=sigma.index)


def interaction_states(z65, direction, level, thr=STATE_THRESHOLD):
    mom = pd.Series(np.where(z65 > thr, "POS", np.where(z65 < -thr, "NEG", "WEAK")), index=z65.index, dtype=object)
    s = np.where(mom == "WEAK", "WEAK-" + level.astype(str), mom + "-" + direction.astype(str))
    ok = z65.notna() & direction.notna() & level.notna()
    return pd.Series(s, index=z65.index, dtype=object).where(ok)


def forward_max_drawdown(close, horizon=20):
    """Max drawdown of a long bought at C_t over closes t+1..t+horizon (fraction, >= 0); NaN without the full path."""
    c = close.to_numpy(float)
    out = np.full(len(c), np.nan)
    for t in range(len(c) - horizon):
        path = c[t:t + horizon + 1]
        if np.isfinite(path).all():
            out[t] = float(1 - (path / np.maximum.accumulate(path)).min())
    return pd.Series(out, close.index)


# ---------------------------------------------------------------- volatility evaluation
def standardized_pool_quantiles(z, probs, min_obs=250):
    """For each t: empirical quantiles of z_s for s < t (expanding). Row t is a forecast made before z_t is seen."""
    a = z.to_numpy(float)
    out = np.full((len(a), len(probs)), np.nan)
    pool = []
    for t in range(len(a)):
        if len(pool) >= min_obs:
            out[t] = np.quantile(pool, probs)
        if np.isfinite(a[t]):
            pool.append(a[t])
    return pd.DataFrame(out, index=z.index, columns=list(probs))


def reaction_lags(r, sigmas, k_window=5, base_window=250, mult=2.0, gap=30, cap=30):
    """Shock events from realised returns only (model-free); per model the days until its sigma covers half of the jump.
    r: daily returns; sigmas: {model: sigma forecast series on the same index (value at t = forecast for t)}."""
    rms = np.sqrt((r ** 2).rolling(k_window).mean())
    base = rms.rolling(base_window).median().shift(1)
    flag = (rms > mult * base).to_numpy()
    events, last = [], -10 ** 9
    for i in np.flatnonzero(flag):
        if i - last >= gap:
            events.append(i)
            last = i
    out = {}
    for name, s in sigmas.items():
        a = s.to_numpy(float)
        lags = []
        for i in events:
            if i - (k_window - 1) < 0 or not np.isfinite(a[i - (k_window - 1)]):
                continue
            target = 0.5 * (a[i - (k_window - 1)] + rms.iloc[i])
            k = next((k for k in range(1, cap + 1) if i + k < len(a) and a[i + k] >= target), cap)
            lags.append(k)
        out[name] = {"events": len(lags), "median": float(np.median(lags)) if lags else np.nan,
                     "p75": float(np.quantile(lags, 0.75)) if lags else np.nan,
                     "share_capped": float(np.mean(np.array(lags) >= cap)) if lags else np.nan}
    return out, [str(r.index[i]) for i in events]


# ---------------------------------------------------------------- Monte Carlo A: price paths
def student_nu(z):
    """Method of moments: excess kurtosis k of a unit-variance t equals 6 / (nu - 4), so nu = 4 + 6 / k."""
    z = np.asarray(z, float)
    k = ((z - z.mean()) ** 4).mean() / z.var() ** 2 - 3
    return float(np.clip(4 + 6 / k, 3.5, 60.0)) if k > 0 else 60.0


def sim_normal(sigma, H, n, rng):
    return rng.standard_normal((n, H)) * sigma


def sim_student(sigma, nu, H, n, rng):
    return rng.standard_t(nu, (n, H)) * math.sqrt((nu - 2) / nu) * sigma


def sim_fhs_ewma(h1, pool, H, n, rng, lam=LAM):
    """Filtered historical simulation: r_k = sqrt(h_k) z_k with z drawn from past standardized residuals and
    h_{k+1} = lam h_k + (1 - lam) r_k^2 (the EWMA recursion carries volatility clustering into the path)."""
    z = rng.choice(pool, size=(n, H))
    out = np.empty((n, H))
    h = np.full(n, h1)
    for k in range(H):
        out[:, k] = np.sqrt(h) * z[:, k]
        h = lam * h + (1 - lam) * out[:, k] ** 2
    return out


def sim_fhs_gjr(h1, pool, params, H, n, rng):
    """As sim_fhs_ewma with the GJR recursion h' = omega + (alpha + gamma 1[r<0]) r^2 + beta h."""
    alpha, beta, gamma, var = params
    omega = (1 - alpha - beta - gamma / 2) * var
    z = rng.choice(pool, size=(n, H))
    out = np.empty((n, H))
    h = np.full(n, h1)
    for k in range(H):
        r = np.sqrt(h) * z[:, k]
        out[:, k] = r
        h = omega + (alpha + gamma * (r < 0)) * r ** 2 + beta * h
    return out


def sim_stationary_bootstrap(past, H, n, rng, mean_block=10):
    """Politis-Romano stationary bootstrap of past returns (circular), geometric block lengths with mean `mean_block`."""
    past = np.asarray(past, float)
    m = len(past)
    idx = np.empty((n, H), dtype=int)
    idx[:, 0] = rng.integers(0, m, n)
    for k in range(1, H):
        restart = rng.random(n) < 1 / mean_block
        idx[:, k] = np.where(restart, rng.integers(0, m, n), (idx[:, k - 1] + 1) % m)
    return past[idx]


def path_metrics(sim, realized, sigma, horizons=MC_HORIZONS, mdd_level=0.10, touch_k=2.0):
    """sim: (n_paths, max H) simulated daily log returns; realized: the observed next max(H) returns.
    Returns per H: quantiles, pinball, PIT, VaR/ES, band hits, and for the full path MDD / touch indicators."""
    cum = np.cumsum(sim, axis=1)
    rcum = np.cumsum(realized)
    out = {}
    for H in horizons:
        x, y = cum[:, H - 1], rcum[H - 1]
        q = np.quantile(x, PINBALL_Q)
        pin = np.mean([(float(y < qq) - p) * (qq - y) for p, qq in zip(PINBALL_Q, q)])
        lo1, lo5, hi95, lo05, hi99 = np.quantile(x, [0.01, 0.05, 0.95, 0.05, 0.99])
        es5 = x[x <= lo5].mean()
        thr = -touch_k * sigma * math.sqrt(H)
        out[H] = {"pinball": float(pin), "pit": float((x <= y).mean()), "y": float(y),
                  "in90": bool(lo05 <= y <= hi95), "in98": bool(lo1 <= y <= hi99),
                  "var1_hit": bool(y < lo1), "var5_hit": bool(y < lo5), "es5": float(es5), "var5": float(lo5),
                  "p_touch": float((cum[:, :H].min(axis=1) <= thr).mean()), "touch": bool(rcum[:H].min() <= thr)}
    paths = np.exp(np.c_[np.zeros(len(cum)), cum])
    mdd = 1 - (paths / np.maximum.accumulate(paths, axis=1)).min(axis=1)
    rp = np.exp(np.r_[0.0, rcum])
    rmdd = 1 - (rp / np.maximum.accumulate(rp)).min()
    out["mdd"] = {"p_mdd": float((mdd >= mdd_level).mean()), "mdd_hit": bool(rmdd >= mdd_level),
                  "mdd_p50": float(np.median(mdd)), "mdd_p95": float(np.quantile(mdd, 0.95)), "realized": float(rmdd)}
    return out

