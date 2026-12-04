"""Descriptive statistics for Module 2 (data exploration). Pure functions: inputs are never modified."""
import math

import numpy as np
import pandas as pd

RULE_BARS = {"4h": 4, "1D": 24}  # number of 1h bars in one higher-timeframe bar


def log_returns(close):
    """r_t = ln(P_t / P_{t-1})."""
    return np.log(close).diff().dropna()


def resample_ohlc(df, rule):
    """Aggregate 1h bars to a higher timeframe (label = open time). Drop bars missing any 1h bar, no filling."""
    g = df.resample(rule, label="left", closed="left")
    out = g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return out[g.size() == RULE_BARS[rule]]


def hill_alpha(r, tail_frac=0.05):
    """Hill tail index on |r|: tail P(|r|>x) ~ x^-alpha. Smaller alpha = fatter tail (normal: alpha = infinity)."""
    x = np.sort(np.abs(np.asarray(r)))[::-1]
    k = int(len(x) * tail_frac)
    return 1.0 / np.mean(np.log(x[:k] / x[k]))


def describe_returns(r, periods_per_year):
    """Describe the return distribution and compare it with a normal of the same mean/std."""
    n, s = len(r), r.std()
    skew, kurt = r.skew(), r.kurt()  # kurt = excess kurtosis (normal = 0)
    jb = n / 6 * (skew**2 + kurt**2 / 4)
    z = ((r - r.mean()) / s).abs()
    out = {
        "n": n, "mean": r.mean(), "std": s, "ann_vol": s * math.sqrt(periods_per_year),
        "skew": skew, "excess_kurt": kurt, "jarque_bera": jb,
        # χ² with 2 degrees of freedom has a closed-form CDF: p = e^(-JB/2)
        "jb_pvalue": math.exp(-jb / 2), "hill_alpha": hill_alpha(r),
        "min": r.min(), "q0.1%": r.quantile(0.001), "q1%": r.quantile(0.01),
        "q99%": r.quantile(0.99), "q99.9%": r.quantile(0.999), "max": r.max(),
    }
    for k in (3, 4, 5):
        out[f">{k}sd_obs"] = int((z > k).sum())
        out[f">{k}sd_normal"] = n * math.erfc(k / math.sqrt(2))  # P(|Z|>k) under normality
    return out


def acf(x, lags):
    """rho_k = sum (x_t - m)(x_{t-k} - m) / sum (x_t - m)^2, k = 1..lags."""
    e = np.asarray(x, dtype=float) - np.mean(x)
    d = np.sum(e**2)
    return pd.Series([np.sum(e[k:] * e[:-k]) / d for k in range(1, lags + 1)], index=range(1, lags + 1))


def acf_bands(x, lags, z=1.96):
    """95% bands for rho_k under the null of no autocorrelation.
    standard: z/sqrt(n) — valid only for i.i.d. returns.
    robust:   z*sqrt(sum e_t^2 e_{t-k}^2)/sum e_t^2 — still valid under changing variance (volatility clustering).
    """
    e = np.asarray(x, dtype=float) - np.mean(x)
    d = np.sum(e**2)
    robust = [z * math.sqrt(np.sum(e[k:] ** 2 * e[:-k] ** 2)) / d for k in range(1, lags + 1)]
    return pd.DataFrame({"standard": z / math.sqrt(len(e)), "robust": robust}, index=range(1, lags + 1))


def spell_lengths(labels):
    """Length of each run of consecutive identical states: DataFrame(label, length)."""
    s = labels.dropna()
    spell_id = (s != s.shift()).cumsum()
    g = s.groupby(spell_id)
    return pd.DataFrame({"label": g.first().values, "length": g.size().values})


def markov_counts(labels, order=1, step=pd.Timedelta("1D")):
    """Count state transitions. Rows = state `order` steps back (order 2: (t-2, t-1)), columns = state at t.
    Only counted when observations are exactly `step` apart — a data gap is never counted as a transition.
    """
    s = labels.dropna()
    t = s.index.to_series()
    ok = pd.Series(True, index=s.index)
    for k in range(1, order + 1):
        ok &= (t - t.shift(k)) == k * step
    lags = [s.shift(k)[ok].rename(f"t-{k}") for k in range(order, 0, -1)]
    return pd.crosstab(lags, s[ok].rename("t"))


def transition_probs(counts):
    """P(state_t = k | row) = transition count / total count from the origin state."""
    return counts.div(counts.sum(axis=1), axis=0)


def dwell_time(P):
    """Expected dwell time = 1/(1 - P_ii): time spent in a state is geometric with exit probability 1 - P_ii."""
    P = P.reindex(columns=P.index, fill_value=0.0)
    return pd.Series(1.0 / (1.0 - np.diag(P.values)), index=P.index)


def chi2_sf(x, df):
    """P(χ²_df > x) for integer df, closed form (no scipy needed).
    even df: e^(-y) Σ_{m<df/2} y^m/m!;  odd df: erfc(√y) + e^(-y) Σ_{m=1}^{(df-1)/2} y^(m-1/2)/Γ(m+1/2), where y = x/2.
    """
    y = x / 2.0
    if df % 2 == 0:
        term, total = 1.0, 1.0
        for m in range(1, df // 2):
            term *= y / m
            total += term
        return math.exp(-y) * total
    term, total = math.sqrt(y) / math.gamma(1.5), 0.0
    for m in range(1, (df - 1) // 2 + 1):
        total += term
        term *= y / (m + 0.5)
    return math.erfc(math.sqrt(y)) + math.exp(-y) * total


def markov_order_test(labels, step=pd.Timedelta("1D")):
    """Likelihood-ratio test of H0: first-order Markov chain (state at t-2 does not change next-state probabilities).
    G² = 2 Σ n_ijk ln( P̂(k|i,j) / P̂(k|j) ), i = t-2, j = t-1, k = t; both P̂ are estimated on the same triples.
    Under H0, G² ~ χ²(df), df = Σ_j (#observed i − 1)(#observed k − 1) (structural zeros excluded).
    """
    n = markov_counts(labels, order=2, step=step)
    p2 = transition_probs(n)
    n_jk = n.groupby(level="t-1").sum()
    p1 = transition_probs(n_jk).reindex(n.index.get_level_values("t-1"))
    p1.index = n.index
    mask = n.values > 0
    g2 = 2.0 * float(np.sum(n.values[mask] * np.log(p2.values[mask] / p1.values[mask])))
    df = 0
    for j, sub in n.groupby(level="t-1"):
        df += max((sub.sum(axis=1) > 0).sum() - 1, 0) * max((sub.sum(axis=0) > 0).sum() - 1, 0)
    return {"G2": g2, "df": int(df), "p_value": chi2_sf(g2, df) if df > 0 else float("nan"), "n": int(n.values.sum())}
