"""Market State Board math (research/article17/design.md). Pure functions on 15m bars, UTC, past data only.

Layers: L0 data gate, L1 volatility by horizon (naive A vs seasonal B, calibration), L2 filtered historical simulation,
L3 momentum state frequencies, L5 tolerance checks. A forecast made at origin t uses only bars closed at t.
"""
import math

import numpy as np
import pandas as pd

from lab.signals.volatility import ewma_variance
from lab.validation.evaluate import block_indices, norm_sf

BAR = pd.Timedelta("15min")
PER_DAY, WEEK = 96, 672
LAM_DAY = 0.94
LAM_15 = LAM_DAY ** (1 / PER_DAY)                 # same ~11-day memory as daily RiskMetrics lambda 0.94
H_BARS = {"15m": 1, "1h": 4, "4h": 16, "24h": 96, "72h": 288, "120h": 480}
LOOKBACK_BARS = {"4h": 16, "24h": 96, "72h": 288, "14d": 14 * 96, "65d": 65 * 96}
MOM_H = ("1h", "4h", "24h", "72h", "120h")
BANDS = (0.80, 0.90, 0.98)
# Tolerances (design section "Tolerances"): (green half-width, red half-width) around the nominal value.
TOL_Z2 = ((0.90, 1.10), (0.80, 1.25))
TOL_COVER = {0.80: (3, 6), 0.90: (2, 4), 0.98: (1, 2)}          # percentage points
TOL_TOUCH = (5, 10)
GREEN, AMBER, RED = "GREEN", "AMBER", "RED"
CLOCK_MAX_MS = 1000


# ---------------------------------------------------------------- L0 data gate
def clock_status(local_ms, server_ms, max_ms=CLOCK_MAX_MS):
    off = local_ms - server_ms
    return ("VALID" if abs(off) <= max_ms else "CLOCK"), off


def bar_problems(bars, now):
    """Problems that block the board: unsorted or duplicate index, missing 15m bars, non-positive or inconsistent OHLC,
    and a last closed bar older than 30 minutes at `now`."""
    out = []
    i = bars.index
    if str(i.tz) != "UTC" or not i.is_monotonic_increasing or i.has_duplicates:
        out.append("index not UTC / not increasing / duplicates")
    missing = len(pd.date_range(i[0], i[-1], freq=BAR).difference(i))
    if missing:
        out.append(f"{missing} missing 15m bars")
    o, h, l, c = (bars[k] for k in ("open", "high", "low", "close"))
    if ((h < np.maximum(o, c)) | (l > np.minimum(o, c)) | (bars[["open", "high", "low", "close"]] <= 0).any(axis=1)).any():
        out.append("invalid OHLC")
    age = (now - (i[-1] + BAR)).total_seconds() / 60
    if age > 30:
        out.append(f"last closed bar ended {age:.0f} min ago")
    return out


# ---------------------------------------------------------------- seasonality (Andersen-Bollerslev periodicity)
def week_slot(index):
    """0..671: day of week (Mon = 0) x 96 + 15-minute slot of the UTC day."""
    return np.asarray(index.day_of_week * PER_DAY + index.hour * 4 + index.minute // 15)


def profile_table(r):
    """672 relative variances: mean r^2 per slot of the day (weekday and weekend separately) / mean r^2 of all bars."""
    r2 = r.to_numpy() ** 2
    slot = np.asarray(r.index.hour * 4 + r.index.minute // 15)
    weekend = np.asarray(r.index.day_of_week >= 5)
    overall = r2.mean()
    out = np.empty(WEEK)
    for wk, days in ((False, range(5)), (True, range(5, 7))):
        m = ~weekend if not wk else weekend
        s = pd.Series(r2[m]).groupby(slot[m]).mean().reindex(range(PER_DAY)).to_numpy() / overall
        if np.isnan(s).any():
            raise ValueError("a slot has no observation in the estimation window")
        for d in days:
            out[d * PER_DAY:(d + 1) * PER_DAY] = s
    return out


def monthly_tables(r, lookback="365D", min_history=None):
    """{month start: table estimated on the lookback window before it}. Months with less history than min_history
    (default: the full lookback) are skipped; a shorter min_history uses every bar available, up to the lookback."""
    first = r.index[0]
    out = {}
    need = pd.Timedelta(min_history or lookback)
    for m in pd.date_range(first.normalize() + need, r.index[-1] + pd.Timedelta("31D"), freq="MS"):
        out[m] = profile_table(r[(r.index >= m - pd.Timedelta(lookback)) & (r.index < m)])
    return out


def table_at(tables, t):
    """The table valid at time t (estimated before the first day of t's month)."""
    m = pd.Timestamp(t).tz_convert("UTC").normalize().replace(day=1)
    return tables.get(m)


def bar_profile(index, tables):
    p = np.full(len(index), np.nan)
    months = index.normalize() - pd.to_timedelta(index.day - 1, unit="D")
    slots = week_slot(index)
    for m in np.unique(months):
        t = tables.get(pd.Timestamp(m))
        if t is not None:
            k = np.asarray(months == m)
            p[k] = t[slots[k]]
    return p


def forward_sum(table, start_slot, n):
    """Sum of table over n consecutive slots starting at start_slot (wraps around the week)."""
    cum = np.concatenate([[0.0], np.cumsum(np.tile(table, 2 + n // WEEK))])
    s = np.asarray(start_slot) % WEEK
    return cum[s + n] - cum[s]


def backward_sum(table, end_slot, n):
    """Sum over the n slots before end_slot (end_slot itself excluded)."""
    return forward_sum(table, (np.asarray(end_slot) - n) % WEEK, n)


# ---------------------------------------------------------------- L1 volatility
def returns_15m(bars):
    return np.log(bars.close).diff().dropna()


def seasonal_variance(r, p, lam=LAM_15, n0=30 * PER_DAY):
    """Model B. u = r^2 / p; v at bar k = EWMA of u up to bar k - 1 (forecast for bar k, per unit of profile).
    Returns a Series indexed like r plus one extra slot (the next bar after the data), NaN before the profile exists."""
    ok = ~np.isnan(p)
    u = pd.Series(r.to_numpy()[ok] ** 2 / p[ok], index=r.index[ok])
    nxt = u.index[-1] + BAR
    v = ewma_variance(pd.concat([u, pd.Series([np.nan], index=[nxt])]), lam, n0)
    return v.reindex(r.index.append(pd.DatetimeIndex([nxt])))


def daily_variance(bars, lam=LAM_DAY, n0=30):
    """Model A input: EWMA 0.94 of daily r^2 (UTC days from 15m closes); value on day d = forecast made at d's open."""
    close = bars.close.groupby(bars.index.floor("D")).last()
    r2 = np.log(close).diff().dropna() ** 2
    nxt = r2.index[-1] + pd.Timedelta("1D")
    return ewma_variance(pd.concat([r2, pd.Series([np.nan], index=[nxt])]), lam, n0)


def build_model(bars, min_history=None):
    """(r, monthly tables, bar profile p, model B variance v, model A daily variance) from closed 15m bars."""
    r = returns_15m(bars)
    tables = monthly_tables(r, min_history=min_history)
    p = bar_profile(r.index, tables)
    return r, tables, p, seasonal_variance(r, p), daily_variance(bars)


def origin_frame(v, dvar, origins):
    """Per origin t (bar open time of the first bar of the window): v_t, model A daily variance and the profile table
    month. Index = origins present in v."""
    origins = origins[origins.isin(v.index)]
    vt = v.reindex(origins).to_numpy()
    da = dvar.reindex(origins.floor("D")).to_numpy()
    return pd.DataFrame({"v": vt, "daily_var": da}, index=origins)


def horizon_variance(of, tables, n_bars):
    """(model A, model B) variance of the next n_bars from each origin; B uses the table valid at the origin."""
    a = of.daily_var.to_numpy() * n_bars / PER_DAY
    b = np.full(len(of), np.nan)
    slots = week_slot(of.index)
    months = of.index.normalize() - pd.to_timedelta(of.index.day - 1, unit="D")
    for m in np.unique(months):
        t = tables.get(pd.Timestamp(m))
        if t is not None:
            k = np.asarray(months == m)
            b[k] = of.v.to_numpy()[k] * forward_sum(t, slots[k], n_bars)
    return a, b


def targets(bars, origins, n_bars):
    """R = ln(C at the end of the window / C at the origin) and RV = sum of 15m r^2 in the window; NaN if incomplete."""
    c = np.log(bars.close.to_numpy())
    pos = bars.index.get_indexer(origins)
    r = np.r_[np.nan, np.diff(c)]
    cs = np.r_[0.0, np.nancumsum(r ** 2)]
    R = np.full(len(origins), np.nan)
    RV = np.full(len(origins), np.nan)
    ok = (pos >= 1) & (pos + n_bars <= len(c))
    p = pos[ok]
    R[ok] = c[p + n_bars - 1] - c[p - 1]
    RV[ok] = cs[p + n_bars] - cs[p]
    # a window that spans a gap in the data is not a complete window
    span = np.full(len(origins), np.nan)
    span[ok] = (bars.index[p + n_bars - 1] - bars.index[p]) / BAR
    bad = ok & (span != n_bars - 1)
    R[bad] = RV[bad] = np.nan
    return R, RV


def calibration(origins, ratio, horizon, window="365D", min_days=180):
    """c(t) = mean of ratio (R^2 / sigma^2) over origins whose window ended at or before t, within `window` before t."""
    avail = origins + horizon
    s = pd.Series(ratio, index=avail).dropna()
    roll = s.rolling(window).mean()
    cnt = s.rolling(window).count()
    days = (s.index - s.index[0]) / pd.Timedelta("1D") if len(s) else []
    roll[(np.asarray(days) < min_days) | (cnt < 30)] = np.nan
    left = pd.DataFrame({"t": origins})
    right = pd.DataFrame({"t": roll.index, "c": roll.to_numpy()})
    return pd.merge_asof(left, right, on="t", direction="backward").c.to_numpy()


# ---------------------------------------------------------------- HAR forecasts (article 19)
HAR_BARS = (96, 672, 2880)                  # 1, 7, 30 days of 15m bars
MIN_TRAIN = pd.Timedelta("180D")


def har_inputs(x, origins):
    """log of the mean de-seasonalised variance over the last 96 / 672 / 2880 bars before each origin (bars < t)."""
    cols = []
    for n in HAR_BARS:
        m = x.rolling(n, min_periods=n).mean().shift(freq=BAR)      # at origin t: bars up to the one closing at t
        cols.append(np.log(m.reindex(origins).to_numpy()))
    return np.column_stack(cols)


def har_forecast(X, y, origins, horizon, min_train=MIN_TRAIN):
    """Monthly refitted OLS of y on [1, X]; the fit for month m uses only rows whose window ended by m (origin + horizon
    <= m) and starts once those rows span min_train. Returns exp(fit) x mean(exp(residual)) (Duan smearing), NaN when
    no fit exists."""
    A = np.column_stack([np.ones(len(X)), X])
    ok = np.isfinite(A).all(1) & np.isfinite(y)
    avail = origins + horizon
    out = np.full(len(X), np.nan)
    months = origins.normalize() - pd.to_timedelta(origins.day - 1, unit="D")
    for m in months.unique():
        train = ok & np.asarray(avail <= m)
        if not train.any() or m - origins[train][0] < min_train:
            continue
        beta, *_ = np.linalg.lstsq(A[train], y[train], rcond=None)
        smear = np.exp(y[train] - A[train] @ beta).mean()
        k = np.asarray(months == m) & np.isfinite(A).all(1)
        out[k] = np.exp(A[k] @ beta) * smear
    return out


# ---------------------------------------------------------------- L2 filtered historical simulation
def residuals(r, v, p):
    """e_k = r_k / sqrt(v_k p_k): the standardized 15m returns (NaN where the model is not defined)."""
    vv = v.reindex(r.index).to_numpy()
    return r.to_numpy() / np.sqrt(vv * p)


def simulate(v0, p_future, pool, n_paths, rng, lam=LAM_15):
    """Cumulative log return paths (n_paths, len(p_future)). r_k = e* sqrt(v_k p_k), v_{k+1} = v_k (lam + (1-lam) e*^2),
    e* drawn i.i.d. from the pool of past standardized residuals (FHS, Barone-Adesi et al. 1999)."""
    n = len(p_future)
    e = rng.choice(pool, size=(n_paths, n))
    out = np.empty((n_paths, n))
    v = np.full(n_paths, float(v0))
    for k in range(n):
        out[:, k] = e[:, k] * np.sqrt(v * p_future[k])
        v = v * (lam + (1 - lam) * e[:, k] ** 2)
    return np.cumsum(out, axis=1)


def band(paths_at_h, level):
    a = (1 - level) / 2
    return np.quantile(paths_at_h, a), np.quantile(paths_at_h, 1 - a)


def first_passage(paths, levels_down, levels_up):
    """P(down level hit first), P(up level hit first) and P(neither) by the end of the paths, for every
    (down, up) pair (log-return distances > 0). Close-path basis: intraday wicks touch more often."""
    n, T = paths.shape
    big = T + 1

    def first_hit(mask):
        hit = mask.any(axis=1)
        return np.where(hit, mask.argmax(axis=1), big)

    run_min, run_max = np.minimum.accumulate(paths, axis=1), np.maximum.accumulate(paths, axis=1)
    td = np.stack([first_hit(run_min <= -d) for d in levels_down])          # (nd, n)
    tu = np.stack([first_hit(run_max >= u) for u in levels_up])             # (nu, n)
    down_first = (td[:, None, :] < tu[None, :, :]) & (td[:, None, :] < big)
    up_first = (tu[None, :, :] < td[:, None, :]) & (tu[None, :, :] < big)
    pd_, pu = down_first.mean(axis=2), up_first.mean(axis=2)
    return pd_, pu, 1 - pd_ - pu


# ---------------------------------------------------------------- L3 momentum states
def momentum_z(bars, of, tables, lb_bars):
    """z = ln(C_t / C_{t-L}) / sqrt(v_t x sum of the profile over the L bars before t) (model B scale, past only)."""
    c = np.log(bars.close.to_numpy())
    pos = bars.index.searchsorted(of.index)              # an origin just after the last bar -> len(bars)
    z = np.full(len(of), np.nan)
    ok = pos - 1 - lb_bars >= 0
    num = np.full(len(of), np.nan)
    num[ok] = c[pos[ok] - 1] - c[pos[ok] - 1 - lb_bars]
    slots = week_slot(of.index)
    months = of.index.normalize() - pd.to_timedelta(of.index.day - 1, unit="D")
    for m in np.unique(months):
        t = tables.get(pd.Timestamp(m))
        if t is not None:
            k = np.asarray(months == m) & ok
            z[k] = num[k] / np.sqrt(of.v.to_numpy()[k] * backward_sum(t, slots[k], lb_bars))
    return z


def state_of(z):
    return np.where(np.isnan(z), "NA", np.where(z < -1, "DOWN", np.where(z > 1, "UP", "FLAT")))


def wilson(k, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - w, c + w)


def state_table(states, R):
    """Per state: n, P(R > 0) with Wilson CI, mean R in bps; plus the base rate over all states."""
    ok = ~np.isnan(R) & (states != "NA")
    rows = {}
    for s in ("DOWN", "FLAT", "UP", "ALL"):
        m = ok if s == "ALL" else ok & (states == s)
        n, k = int(m.sum()), int((R[m] > 0).sum())
        lo, hi = wilson(k, n)
        rows[s] = {"n": n, "p_up": k / n if n else np.nan, "ci_low": lo, "ci_high": hi,
                   "mean_bps": float(R[m].mean() * 1e4) if n else np.nan}
    return rows


def up_down_test(states, R, block, n_boot=2000, seed=17, chunk=100):
    """D = P(up | UP) - P(up | DOWN) on time-ordered origins; two-sided p from a moving-block bootstrap
    (centred: share of |D* - D| >= |D|). Also the mean-return gap in bps."""
    ok = ~np.isnan(R) & (states != "NA")
    s, y, ret = states[ok], (R[ok] > 0).astype(float), R[ok]
    up, dn = s == "UP", s == "DOWN"
    if up.sum() < 30 or dn.sum() < 30:
        return {"D": np.nan, "p": np.nan, "gap_bps": np.nan, "n_up": int(up.sum()), "n_down": int(dn.sum())}
    D = y[up].mean() - y[dn].mean()
    gap = (ret[up].mean() - ret[dn].mean()) * 1e4
    ds = []
    for i in range(0, n_boot, chunk):
        idx = block_indices(len(s), block, min(chunk, n_boot - i), seed + i)
        u, d, yy = up[idx], dn[idx], y[idx]
        ds.append((yy * u).sum(1) / np.maximum(u.sum(1), 1) - (yy * d).sum(1) / np.maximum(d.sum(1), 1))
    ds = np.concatenate(ds)
    return {"D": float(D), "p": float(np.mean(np.abs(ds - D) >= abs(D))), "gap_bps": float(gap),
            "n_up": int(up.sum()), "n_down": int(dn.sum())}


# ---------------------------------------------------------------- L5 tolerance checks
def kupiec(n_exceed, n, p=0.01):
    """Kupiec (1995) unconditional coverage LR test; returns the p-value (chi-square 1 df)."""
    if n == 0:
        return np.nan
    x = n_exceed
    ph = x / n

    def ll(q):
        return (n - x) * math.log(1 - q) + (x * math.log(q) if x else 0.0)
    lr = -2 * (ll(p) - (ll(ph) if 0 < ph < 1 else 0.0))
    return 2 * norm_sf(math.sqrt(max(lr, 0.0)))


def grade_z2(x):
    (g_lo, g_hi), (r_lo, r_hi) = TOL_Z2
    return GREEN if g_lo <= x <= g_hi else RED if (x < r_lo or x > r_hi) else AMBER


def grade_cover(level, observed):
    g, r = TOL_COVER[level]
    dev = abs(observed - level) * 100
    return GREEN if dev <= g else RED if dev > r else AMBER


def grade_kupiec(p):
    return GREEN if p > 0.05 else RED if p < 0.01 else AMBER


def grade_touch(sim, obs):
    dev = abs(sim - obs) * 100
    return GREEN if dev <= TOL_TOUCH[0] else RED if dev > TOL_TOUCH[1] else AMBER


def mc_check(bars, r, v, p, tables, origins, n_bars_list, n_paths=1000, seed=17, lam=LAM_15, min_pool_days=250):
    """Coverage of central bands, 1 % lower-quantile exceedances and +/-1 sigma touch probabilities of the FHS paths
    at each horizon, for the given origins. Pool = standardized residuals of the 365 days before each origin."""
    e = residuals(r, v, p)
    ok = ~np.isnan(e)
    e_ok, t_ok = e[ok], r.index[ok]
    rng = np.random.default_rng(seed)
    maxn = max(n_bars_list)
    c = np.log(bars.close.to_numpy())
    pos_all = bars.index.get_indexer(origins)
    res = {n: {"inside": {b: [] for b in BANDS}, "below_1pct": [], "touch_sim": [], "touch_obs": []} for n in n_bars_list}
    for t, pos in zip(origins, pos_all):
        tab = table_at(tables, t)
        if tab is None or pos < 1 or pos + maxn > len(c) or t not in v.index or np.isnan(v.loc[t]):
            continue
        a, b = t_ok.searchsorted(t - pd.Timedelta("365D")), t_ok.searchsorted(t)
        if b - a < min_pool_days * PER_DAY:
            continue
        pf = tab[(week_slot(pd.DatetimeIndex([t]))[0] + np.arange(maxn)) % WEEK]
        paths = simulate(v.loc[t], pf, e_ok[a:b], n_paths, rng, lam)
        real = c[pos:pos + maxn] - c[pos - 1]
        for n in n_bars_list:
            x, R = paths[:, n - 1], real[n - 1]
            for lv in BANDS:
                lo, hi = band(x, lv)
                res[n]["inside"][lv].append(lo <= R <= hi)
            res[n]["below_1pct"].append(R < np.quantile(x, 0.01))
            s = math.sqrt(v.loc[t] * pf[:n].sum())
            seg = paths[:, :n]
            res[n]["touch_sim"].append(((seg.max(1) >= s) | (seg.min(1) <= -s)).mean())
            rp = real[:n]
            res[n]["touch_obs"].append(bool((rp.max() >= s) or (rp.min() <= -s)))
    out = {}
    for n, d in res.items():
        m = len(d["below_1pct"])
        if m == 0:
            continue
        x = int(np.sum(d["below_1pct"]))
        out[n] = {"origins": m, "coverage": {lv: float(np.mean(d["inside"][lv])) for lv in BANDS},
                  "below_1pct": x / m, "kupiec_p": kupiec(x, m),
                  "touch_sim": float(np.mean(d["touch_sim"])), "touch_obs": float(np.mean(d["touch_obs"]))}
    return out
