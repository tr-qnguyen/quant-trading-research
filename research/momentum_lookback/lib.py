"""Pure functions for the momentum lookback study (research/momentum_lookback/design.md).

Timing: a signal uses closes <= t; the outcome starts at close t+1 (one day skipped, so a rule decided at close t could
be filled the next day). Outcome columns look into the future by construction and are only used as labels.
"""
import numpy as np
import pandas as pd

from lab.signals import volatility


def mom(close, n):
    """n-day log momentum log(C_t / C_{t-n})."""
    return np.log(close / close.shift(n))


def sigma_next(close, lam=0.94, n0=30):
    """Daily EWMA volatility forecast for t+1 made with returns <= t (same model as the dashboard for BTC)."""
    r = np.log(close).diff().dropna()
    return np.sqrt(volatility.ewma_variance(r ** 2, lam, n0)).reindex(close.index).shift(-1)


def fwd(close, h, skip=1):
    """Outcome: log(C_{t+skip+h} / C_{t+skip})."""
    return np.log(close.shift(-(skip + h)) / close.shift(-skip))


def path_extremes(close, h, skip=1):
    """Max drawdown and max run-up (log) of the close path over (t+skip, t+skip+h] relative to C_{t+skip}."""
    lc = np.log(close.to_numpy(float))
    n = len(lc)
    dd, ru = np.full(n, np.nan), np.full(n, np.nan)
    for i in range(n - skip - h):
        base = lc[i + skip]
        seg = lc[i + skip + 1: i + skip + h + 1]
        dd[i], ru[i] = seg.min() - base, seg.max() - base
    return pd.Series(dd, close.index), pd.Series(ru, close.index)


def nw_se_mean(x, lag):
    """Newey-West (Bartlett) standard error of the mean of x; lag >= h - 1 for overlapping h-day outcomes."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    e = x - x.mean()
    s = e @ e / n
    for k in range(1, min(lag, n - 1) + 1):
        s += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(np.sqrt(max(s, 0) / n))


def sign_slope(signal, outcome, lag):
    """OLS of outcome on s = sign(signal) (days with s = 0 or NaN dropped): slope b = half the spread
    mean(outcome | s=+1) - mean(outcome | s=-1). HAC t uses the Newey-West SE of the score (s - s̄)(y - ȳ)."""
    df = pd.DataFrame({"s": np.sign(signal), "y": outcome}).dropna()
    df = df[df.s != 0]
    s, y = df.s.to_numpy(), df.y.to_numpy()
    if len(df) < 30 or s.std() == 0:
        return {"n": len(df), "spread": np.nan, "t": np.nan, "share_pos": np.nan}
    sc = s - s.mean()
    b = (sc @ (y - y.mean())) / (sc @ sc)
    u = y - y.mean() - b * sc
    se = nw_se_mean(sc * u, lag) * len(s) / (sc @ sc)
    return {"n": len(df), "spread": 2 * b, "t": b / se if se > 0 else np.nan, "share_pos": float((s > 0).mean())}


def cross_up_events(mom_short, mom_long, gap=10):
    """Days where short momentum crosses from <= 0 to > 0 while long momentum < 0 (a rally inside a downtrend);
    a new event needs `gap` days since the previous one (de-clustering). Uses data <= t only."""
    cross = (mom_short > 0) & (mom_short.shift(1) <= 0) & (mom_long < 0)
    out, last = [], None
    for t, c in zip(cross.index, cross.to_numpy()):
        if c and (last is None or (cross.index.get_loc(t) - last) >= gap):
            out.append(t)
            last = cross.index.get_loc(t)
    return pd.DatetimeIndex(out)


def classify(fwd_h, sigma, h, k=0.5):
    """Outcome class of an h-day forward log return in volatility units z = fwd / (sigma * sqrt(h)):
    DOWN if z < -k, UP if z > k, FLAT otherwise (label only; uses the future)."""
    z = fwd_h / (sigma * np.sqrt(h))
    return pd.Series(np.where(z < -k, "DOWN", np.where(z > k, "UP", "FLAT")), index=fwd_h.index).where(z.notna())


def new_low_within(close, h, back=20, skip=0):
    """True if a close in (t, t+h] is below the lowest close of [t-back, t] (the low before the rally): the
    downtrend resumed. Label only."""
    prior_low = close.rolling(back + 1).min()
    future_min = close[::-1].rolling(h, min_periods=h).min()[::-1].shift(-1 - skip)
    return (future_min < prior_low).where(future_min.notna() & prior_low.notna())


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    w = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - w, c + w)
