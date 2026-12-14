"""Foundation: validation of the dashboard volatility forecasts on the intended instruments (design.md, declared
before this run). Forecast evaluation only: no trading, no costs.

Run: python -m research.foundation.volatility.run   -> research/foundation/volatility/output/ (about 10 min, parallel)
     python -m research.foundation.volatility.run --no-log   (do not append to research/trials.csv)
"""
import argparse
import hashlib
import json
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import log_trial
from lab.data.store import load
from lab.live.presession import gold_sessions
from lab.signals import volatility as vol
from lab.validation.evaluate import block_bootstrap_means, holm, norm_sf
from research.article15.run import kupiec, loss
from research.foundation.series import INSTRUMENTS, LOADERS

OUT = Path(__file__).parent / "output"
VERSION = "1.0.0"
NY = "America/New_York"
DM_LAGS = 5
LEVELS = {"1.645": 0.10, "1.96": 0.05, "2.576": 0.01, "3.291": 0.001}
QUANTILES = [0.001, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 0.999]
REGIME_WINDOW, REGIME_MIN = 730, 250            # dashboard PCT_WINDOW / MIN_PCT_OBS; LOW < 20 < NORMAL < 80 < HIGH
OOS = {"BTC": ("2022-01-01", "2025-12-02"), "NQ_FUT": ("2010-01-01", "2025-12-02"), "ES_FUT": ("2010-01-01", "2025-12-02"),
       "NQ_CASH": ("2010-01-01", "2025-12-02"), "ES_CASH": ("2010-01-01", "2025-12-02"),
       "GOLD_FUT": ("2013-01-01", "2025-12-02"), "GOLD_ETF": ("2013-01-01", "2025-12-02"),
       "GOLD_PERP": ("2000-01-01", "2100-01-01")}          # GOLD_PERP: every scored session (all post-cutoff)
MIN_DAYS = {"BTC": 365, "NQ_FUT": 750, "ES_FUT": 750, "NQ_CASH": 750, "ES_CASH": 750}
HEAVY = [("BTC", "GJR-N"), ("NQ_FUT", "GJR-N"), ("NQ_FUT", "EGARCH-N"), ("ES_FUT", "GJR-N"), ("ES_FUT", "EGARCH-N"),
         ("NQ_CASH", "GJR-N"), ("ES_CASH", "GJR-N")]
DASHBOARD = {"BTC": "EWMA94", "NQ_FUT": "GJR-N", "ES_FUT": "GJR-N", "NQ_DEPLOYED": "GJR-N(cash)", "ES_DEPLOYED": "GJR-N(cash)",
             "GOLD_PERP": "EWMA94"}
FAMILY = {"BTC": "BTC", "NQ_FUT": "NQ", "NQ_DEPLOYED": "NQ", "NQ_CASH": "NQ", "ES_FUT": "ES", "ES_DEPLOYED": "ES",
          "ES_CASH": "ES", "GOLD_PERP": "GOLD", "GOLD_FUT": "GOLD", "GOLD_ETF": "GOLD"}
SECONDARY = [("BTC", "GJR-N", "EWMA94"), ("BTC", "HAR-RV", "EWMA94"), ("NQ_FUT", "EGARCH-N", "GJR-N"),
             ("NQ_FUT", "EWMA94", "GJR-N"), ("ES_FUT", "EGARCH-N", "GJR-N"), ("ES_FUT", "EWMA94", "GJR-N"),
             ("NQ_DEPLOYED", "GJR-N(cash)", "GJR-N(fut)"), ("ES_DEPLOYED", "GJR-N(cash)", "GJR-N(fut)")]


# ---------------------------------------------------------------- series
def returns(name):
    """Valid log returns of a loader (NaN dropped), indexed by the naive observation date: UTC day of the bar for BTC
    (close_time - 1 day), New York date of the close for Yahoo futures / cash / GLD."""
    r = LOADERS[name]().ret.dropna()
    t = r.index - pd.Timedelta(days=1) if name == "BTC" else r.index.tz_convert(NY)
    r.index = pd.DatetimeIndex(t.tz_localize(None).normalize(), name="date")
    assert r.index.is_unique and r.index.is_monotonic_increasing
    return r


def gold_session_frame(df):
    """XAUUSDT on the dashboard session clock. df: loader frame (close_time index). presession.gold_sessions expects
    the Binance open-time index, so close_time - 1 day is passed (otherwise Friday's bar would fold into Monday).
    Columns: v = session sum of daily r^2 (model input, method C), R = session return, days, complete."""
    close = df.close.copy()
    close.index = close.index - pd.Timedelta(days=1)
    v, session = gold_sessions(close)
    r = np.log(close).diff().dropna()
    out = pd.DataFrame({"v": v, "R": r.groupby(session).sum(), "days": r.groupby(session).size()})
    out["complete"] = out.days == np.where(out.index.day_of_week == 0, 3, 1)
    out.index = pd.DatetimeIndex(out.index.tz_localize(None).normalize(), name="date")
    return out


def rv15_btc():
    """BTC realised variance per UTC day from 15m last-price bars (secondary proxy), days 2021-01-01 .. 2025-12-02."""
    m15 = load("BTCUSDT_last_15m")
    m15 = m15[m15.index >= pd.Timestamp("2021-01-01", tz="UTC")]
    rv = vol.realized_variance(m15)
    rv.index = pd.DatetimeIndex(rv.index.tz_localize(None), name="date")
    return rv


def data_hash(s):
    return hashlib.sha256(s.to_csv().encode()).hexdigest()


# ---------------------------------------------------------------- forecasts (value at t uses returns before t only)
def rw30_sessions(v):
    return v.rolling(30).mean().shift(1)


def heavy_forecast(job):
    name, model = job
    r = returns(name)
    if model == "GJR-N":
        h, p = vol.garch_family_forecast(r, asym=True, dist="normal", min_days=MIN_DAYS[name])
    else:
        h, p = vol.egarch_forecast(r, min_days=MIN_DAYS[name])
    return name, model, h, p


def light_forecasts(r):
    return {"RW30": vol.rw_forecast(r), "EWMA94": vol.ewma_forecast(r, 0.94)}


# ---------------------------------------------------------------- metrics
def nw_ols(y, x, lags=DM_LAGS):
    """OLS of y on [1, x] with Newey-West (Bartlett) covariance; returns (a, b, se_b, r2)."""
    X = np.c_[np.ones(len(x)), x]
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    u = X * e[:, None]
    S = u.T @ u
    for k in range(1, lags + 1):
        g = u[k:].T @ u[:-k]
        S += (1 - k / (lags + 1)) * (g + g.T)
    inv = np.linalg.inv(X.T @ X)
    cov = inv @ S @ inv
    r2 = 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))
    return float(beta[0]), float(beta[1]), float(np.sqrt(cov[1, 1])), float(r2)


def wilson(k, n, z=1.96):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    w = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [float(c - w), float(c + w)]


def regimes(h):
    """Dashboard regime of each forecast: percentile of sigma_t among the previous REGIME_WINDOW forecasts
    (t excluded); UNDEFINED with fewer than REGIME_MIN earlier forecasts. Uses only forecasts made before t."""
    s = np.sqrt(h.dropna().to_numpy())
    lab = np.full(len(s), "UNDEFINED", dtype=object)
    for t in range(REGIME_MIN, len(s)):
        past = s[max(0, t - REGIME_WINDOW):t]
        pct = (past < s[t]).mean() * 100
        lab[t] = "LOW" if pct < 20 else "HIGH" if pct > 80 else "NORMAL"
    return pd.Series(lab, index=h.dropna().index)


def dm(lb, lm):
    """(mean gain, stat, one-sided p model better, two-sided p)."""
    g, stat, p1 = vol.diebold_mariano(lb, lm, DM_LAGS)
    return float(g), float(stat), float(p1), float(2 * min(p1, 1 - p1))


def evaluate(r, h, bench, window, extra_truth=None):
    """r: observed returns; h: variance forecasts of the model; bench: RW30 forecasts (same index). Scored on
    window days where r, h and bench are all defined."""
    d = pd.DataFrame({"r": r, "h": h, "b": bench}).dropna()
    reg = regimes(h).reindex(d.index)
    m = (d.index >= window[0]) & (d.index <= window[1])
    d, reg = d[m], reg[m]
    x, hh, bb, rr = (d.r ** 2).to_numpy(), d.h.to_numpy(), d.b.to_numpy(), d.r.to_numpy()
    z = rr / np.sqrt(hh)
    lm, lb = loss(x, hh), loss(x, bb)
    gain, stat, p1, p2 = dm(lb, lm)
    mse_gain, mse_stat, mse_p1, _ = dm((x - bb) ** 2, (x - hh) ** 2)
    a, b, se_b, r2 = nw_ols(x, hh)
    z2 = z ** 2
    boot = block_bootstrap_means(z2, 10, 5000, 0)
    pos = x > 0
    q = x[pos] / hh[pos]
    out = {"n": int(len(d)), "first": str(d.index[0].date()), "last": str(d.index[-1].date()),
           "qlike": float((q - np.log(q) - 1).mean()), "qlike_gain_vs_rw30": gain, "dm_stat": stat, "dm_p_better": p1,
           "dm_p_two_sided": p2, "mse_x1e8": float(((x - hh) ** 2).mean() * 1e8), "mse_gain_x1e8": mse_gain * 1e8,
           "mse_dm_p_better": mse_p1, "mean_z2": float(z2.mean()),
           "mean_z2_ci95": [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))],
           "mz": {"a": a, "b": b, "se_b_nw": se_b, "t_b_eq_1": (b - 1) / se_b,
                  "p_b_eq_1": float(2 * norm_sf(abs((b - 1) / se_b))), "r2": r2},
           "coverage": {k: {"nominal": p, "observed": float((np.abs(z) > float(k)).mean()),
                            "count": int((np.abs(z) > float(k)).sum()),
                            "wilson95": wilson(int((np.abs(z) > float(k)).sum()), len(z)),
                            "kupiec_p": kupiec(np.abs(z) > float(k), p)} for k, p in LEVELS.items()},
           "z_quantiles": {str(p): float(np.quantile(z, p)) for p in QUANTILES},
           "normal_quantiles": {str(p): float(v) for p, v in zip(QUANTILES, [-3.0902, -2.3263, -1.6449, -0.6745, 0.0,
                                                                              0.6745, 1.6449, 2.3263, 3.0902])},
           "excess_kurtosis_z": float(pd.Series(z).kurt())}
    top = np.argsort(-np.abs(z))[:10]
    out["top_abs_z"] = [{"date": str(d.index[i].date()), "ret": float(rr[i]), "sigma": float(np.sqrt(hh[i])),
                         "z": float(z[i])} for i in top]
    g = pd.DataFrame({"gain": lb - lm, "z2": z2, "x5": np.abs(z) > 1.96}, index=d.index)
    out["by_year"] = {int(y): {"n": int(len(s)), "gain": float(s.gain.mean()), "mean_z2": float(s.z2.mean()),
                               "exceed_1.96": float(s.x5.mean())} for y, s in g.groupby(g.index.year)}
    out["by_regime"] = {k: {"n": int(len(s)), "gain": float(s.gain.mean()), "mean_z2": float(s.z2.mean()),
                            "exceed_1.96": float(s.x5.mean())} for k, s in g.groupby(reg.to_numpy())}
    if extra_truth is not None:                    # BTC: RV15m proxy, QLIKE ranking only
        t = extra_truth.reindex(d.index)
        ok = t.notna().to_numpy()
        gx, sx, px, _ = dm(loss(t.to_numpy()[ok], bb[ok]), loss(t.to_numpy()[ok], hh[ok]))
        out["rv15m_proxy"] = {"n": int(ok.sum()), "qlike_gain_vs_rw30": gx, "dm_stat": sx, "dm_p_better": px}
    return out


def criteria(m, holm_p):
    years = [v for v in m["by_year"].values() if v["n"] >= 100]
    regs = [v for k, v in m["by_regime"].items() if k != "UNDEFINED" and v["n"] >= 50]
    c = {"N": m["n"] >= 500,
         "A": bool(m["qlike_gain_vs_rw30"] > 0 and holm_p < 0.05),
         "C1": 0.90 <= m["mean_z2"] <= 1.10,
         "C2": all(abs(m["coverage"][k]["observed"] / LEVELS[k] - 1) <= 0.25 for k in ("1.645", "1.96")),
         "S": bool(years) and np.mean([v["gain"] > 0 for v in years]) >= 0.6
              and all(0.80 <= v["mean_z2"] <= 1.25 for v in regs),
         "T": m["coverage"]["2.576"]["observed"] <= 0.02}
    worse = m["qlike_gain_vs_rw30"] < 0 and m["dm_p_two_sided"] < 0.05
    failed = [k for k, ok in c.items() if not ok]
    if not failed:
        status = "VALIDATED"
    elif c["N"] and not worse and (c["A"] or (c["C1"] and c["C2"])):
        status = "PARTIAL"
    else:
        status = "NOT VALIDATED"
    return {"criteria": c, "failed": failed, "worse_than_rw30": bool(worse), "status": status}


# ---------------------------------------------------------------- run
def build_forecasts():
    with ProcessPoolExecutor(max_workers=len(HEAVY)) as ex:
        heavy = list(ex.map(heavy_forecast, HEAVY))
    series, params = {}, {}
    for name in ("BTC", "NQ_FUT", "ES_FUT", "NQ_CASH", "ES_CASH", "GOLD_FUT", "GOLD_ETF"):
        r = returns(name)
        series[name] = {"r": r, "f": light_forecasts(r)}
    for name, model, h, p in heavy:
        series[name]["f"][model] = h
        params[(name, model)] = p
    rv = rv15_btc()
    series["BTC"]["rv"] = rv
    series["BTC"]["f"]["HAR-RV"] = vol.har_forecast(rv.reindex(series["BTC"]["r"].index))
    for a in ("NQ", "ES"):                                  # dashboard as deployed: cash-fitted GJR on futures returns
        fut, cash = series[f"{a}_FUT"], series[f"{a}_CASH"]
        series[f"{a}_DEPLOYED"] = {"r": fut["r"], "f": {"RW30": fut["f"]["RW30"],
                                                         "GJR-N(cash)": cash["f"]["GJR-N"].reindex(fut["r"].index),
                                                         "GJR-N(fut)": fut["f"]["GJR-N"]}}
    gold = gold_session_frame(LOADERS["GOLD_PERP"]())
    full = gold[gold.complete]
    series["GOLD_PERP"] = {"r": full.R, "f": {"RW30": rw30_sessions(gold.v).reindex(full.index),
                                              "EWMA94": vol.ewma_variance(gold.v, 0.94).reindex(full.index)},
                           "sessions": gold}
    return series, params


def run(log=True):
    OUT.mkdir(parents=True, exist_ok=True)
    series, params = build_forecasts()
    results = {}
    for name, s in series.items():
        window = OOS[name.replace("_DEPLOYED", "_FUT")]
        bench = s["f"]["RW30"]
        results[name] = {k: evaluate(s["r"], h, bench, window, s.get("rv")) for k, h in s["f"].items() if k != "RW30"}
        pd.DataFrame(s["f"]).assign(r=s["r"]).to_csv(OUT / f"forecasts_{name}.csv")
    for (name, model), p in params.items():
        p.to_csv(OUT / f"params_{name}_{model}.csv")
    primary = [(n, DASHBOARD[n]) for n in DASHBOARD]
    hp = holm([results[n][m]["dm_p_better"] for n, m in primary])
    decision = {}
    for (n, m), p in zip(primary, hp):
        results[n][m]["holm_p_primary"] = float(p)
        decision[n] = {"model": m, **criteria(results[n][m], p)}
    sec = []
    for n, a, b in SECONDARY:
        s = series[n]
        d = pd.DataFrame({"r": s["r"], "a": s["f"][a], "b": s["f"][b]}).dropna()
        w = OOS[n.replace("_DEPLOYED", "_FUT")]
        d = d[(d.index >= w[0]) & (d.index <= w[1])]
        x = d.r.to_numpy() ** 2
        g, stat, p1, p2 = dm(loss(x, d.b.to_numpy()), loss(x, d.a.to_numpy()))
        sec.append({"instrument": n, "model": a, "vs": b, "n": len(d), "qlike_gain": g, "dm_stat": stat, "p_two_sided": p2})
    for row, p in zip(sec, holm([r["p_two_sided"] for r in sec])):
        row["holm_p"] = float(p)
    diag = fut_cash_diagnostics(series)
    gold = series["GOLD_PERP"]["sessions"]
    meta = {"version": VERSION, "oos": OOS, "instruments": {k: INSTRUMENTS.get(k, "derived") for k in series},
            "data_hash": {k: data_hash(series[k]["r"]) for k in series},
            "gold_sessions": {"total": int(len(gold)), "complete": int(gold.complete.sum()),
                              "first": str(gold.index[0].date()), "last": str(gold.index[-1].date()),
                              "note": "XAUUSDT exists only after the holdout cutoff 2025-12-03: all post-cutoff data"},
            "params_summary": {f"{n} {m}": param_summary(p) for (n, m), p in params.items()}}
    out = {"meta": meta, "decision": decision, "secondary": sec, "fut_vs_cash": diag, "results": results}
    (OUT / "metrics.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    summary_table(results, decision).to_csv(OUT / "summary.csv")
    if log:
        log_families(meta, decision, results, sec, "ok")
    return out


def param_summary(p):
    pers = p.alpha + p.beta + (p.gamma / 2 if "c" not in p else 0)
    return {"refits": int(len(p)), "alpha": [float(p.alpha.min()), float(p.alpha.max())],
            "beta": [float(p.beta.min()), float(p.beta.max())], "gamma": [float(p.gamma.min()), float(p.gamma.max())],
            "persistence_max": float(pers.max()) if "c" not in p else None,
            "last": {k: float(v) for k, v in p.iloc[-1].items()}}


def fut_cash_diagnostics(series):
    """Futures minus cash return on the same New York date: roll jumps or data errors not flagged by the loader
    show as large differences (the 1 h close offset and the basis explain small ones)."""
    out = {}
    for a in ("NQ", "ES"):
        d = pd.DataFrame({"fut": series[f"{a}_FUT"]["r"], "cash": series[f"{a}_CASH"]["r"]}).dropna()
        diff = d.fut - d.cash
        top = diff.abs().sort_values(ascending=False).head(10)
        out[a] = {"n": int(len(d)), "corr": float(d.fut.corr(d.cash)), "std_diff": float(diff.std()),
                  "abs_diff_gt_1pct": int((diff.abs() > 0.01).sum()),
                  "top": [{"date": str(t.date()), "fut": float(d.fut[t]), "cash": float(d.cash[t])} for t in top.index]}
    return out


def summary_table(results, decision):
    rows = {}
    for n, models in results.items():
        for m, v in models.items():
            rows[f"{n} | {m}"] = {"n": v["n"], "first": v["first"], "last": v["last"], "QLIKE": v["qlike"],
                                  "gain vs RW30": v["qlike_gain_vs_rw30"], "DM p (1-sided)": v["dm_p_better"],
                                  "Holm p primary": v.get("holm_p_primary"), "MSE x1e8": v["mse_x1e8"],
                                  "mean z2": v["mean_z2"], "MZ b": v["mz"]["b"],
                                  **{f"exceed {k}": v["coverage"][k]["observed"] for k in LEVELS},
                                  "status": decision[n]["status"] if decision.get(n, {}).get("model") == m else ""}
    return pd.DataFrame(rows).T


def log_families(meta, decision, results, sec, status, error=""):
    for fam in ("BTC", "NQ", "ES", "GOLD"):
        names = [n for n, f in FAMILY.items() if f == fam]
        rec = {"strategy": "foundation_volatility", "strategy_version": VERSION, "status": status, "timeframe": "1d",
               "params": {"instruments": names, "dashboard_model": {n: DASHBOARD.get(n, "context") for n in names},
                          "models": ["RW30", "EWMA94", "GJR-N (grid+pattern-v2, monthly expanding refit)",
                                     "EGARCH-N", "HAR-RV"], "min_days": MIN_DAYS, "oos": {n: OOS.get(n.replace(
                                         "_DEPLOYED", "_FUT")) for n in names}, "dm_lags": DM_LAGS,
                          "proxy": "r^2 (BTC secondary RV15m)", "design": "research/foundation/volatility/design.md"},
               "costs": {"note": "not applicable: forecast evaluation, no trading"},
               "gross": {"note": "not applicable"}, "net": {"note": "not applicable"}, "error": error}
        if meta:
            rec["data_hash"] = hashlib.sha256("".join(meta["data_hash"][n] for n in names if n in meta["data_hash"])
                                              .encode()).hexdigest()
            firsts = [results[n][m]["first"] for n in names for m in results.get(n, {})]
            lasts = [results[n][m]["last"] for n in names for m in results.get(n, {})]
            rec["data_start"], rec["data_end"] = min(firsts), max(lasts)
            rec["other"] = {"decision": {n: decision[n] for n in names if n in decision},
                            "secondary": [s for s in sec if FAMILY[s["instrument"]] == fam],
                            "output": "research/foundation/volatility/output/metrics.json",
                            "holdout": "XAUUSDT data is all after the 2025-12-03 cutoff" if fam == "GOLD" else
                            "loader cut at 2025-12-03 (holdout opened 2026-12-07, not used)"}
        print(fam, log_trial(rec))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-log", action="store_true")
    args = ap.parse_args()
    try:
        res = run(log=not args.no_log)
        for n, d in res["decision"].items():
            print(n, d["model"], d["status"], d["failed"])
    except Exception:
        if not args.no_log:
            log_families(None, None, None, None, "failed", traceback.format_exc()[-2000:])
        raise
