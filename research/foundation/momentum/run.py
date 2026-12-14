"""Foundation audit of momentum (research/foundation/momentum/design.md). Run once:
python -m research.foundation.momentum.run

Timing: features use rows <= t; the outcome y_h,t covers rows t+2 .. t+1+h (one observation skipped); a rule's
position decided at row t is held over the return of row t+2. Outcome columns are labels only.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.data.store import PROCESSED, holdout_start, load
from lab.validation.evaluate import block_indices, holm, norm_sf
from research.foundation import series
from research.momentum_lookback.lib import sign_slope

OUT = Path(__file__).resolve().parent / "output"
NS, HS = (130, 65, 14, 2), (1, 5, 20)
LAM, N0, VALID_SHARE = 0.94, 30, 0.9
BLOCKS, N_BOOT, SEED, CI_BLOCK = (20, 65, 130), 2000, 20261209, 65
SPLIT = 0.6
INTENDED = ("BTC", "NQ_FUT", "ES_FUT")
REFERENCE = ("NQ_CASH", "ES_CASH", "GOLD_FUT", "GOLD_ETF")
FAMILY = {"BTC": ("BTC",), "NQ": ("NQ_FUT", "NQ_CASH"), "ES": ("ES_FUT", "ES_CASH"),
          "GOLD": ("GOLD_PERP", "GOLD_FUT", "GOLD_ETF")}
PERIODS = {"BTC": 365, "GOLD_PERP": 365}
SUBPERIODS = {"BTC": [("2021", "2022"), ("2023", "2025")]}
DEFAULT_SUB = [("2000", "2007"), ("2008", "2015"), ("2016", "2025")]
PERP_SIDE = 0.0005 + 0.0001                   # taker 0.05 % + slippage 0.01 % (lab/backtest/daily.py CFG)
MICRO = {"NQ": 2.0, "ES": 5.0}                # MNQ / MES point value; commission 0.62 USD, 1 tick 0.25 (futures_d1.CFG)
COMMISSION, TICK = 0.62, 0.25
SOURCES = {"BTC": [PROCESSED / "BTCUSDT_last_1d.parquet", PROCESSED / "BTCUSDT_funding.parquet"],
           "NQ_FUT": [series.YAHOO / "NQ=F_since1999_1d.json"], "NQ_CASH": [PROCESSED / "NDX_1d.parquet"],
           "ES_FUT": [series.YAHOO / "ES=F_since1999_1d.json"], "ES_CASH": [PROCESSED / "SPX_1d.parquet"],
           "GOLD_PERP": [series.BINANCE / "fapi_v1_klines_XAUUSDT_1d_from2019.json"],
           "GOLD_FUT": [series.YAHOO / "GC=F_since1999_1d.json"], "GOLD_ETF": [series.YAHOO / "GLD_since1999_1d.json"]}


# ---------------------------------------------------------------- formulas
def min_valid(n):
    return math.ceil(VALID_SHARE * n)


def window_sum(ret, n):
    """Sum of valid returns over rows t-n+1..t and their count; NaN if fewer than 90 % are valid."""
    s = ret.fillna(0.0).rolling(n).sum()
    m = ret.notna().astype(float).rolling(n).sum()
    return s.where(m >= min_valid(n)), m


def ewma_sigma(ret, lam=LAM, n0=N0):
    """sigma_t from returns <= t (forecast for t+1). A NaN return leaves the variance unchanged."""
    r = ret.to_numpy(float)
    out = np.full(len(r), np.nan)
    valid = np.flatnonzero(np.isfinite(r))
    if len(valid) < n0:
        return pd.Series(out, ret.index)
    start = valid[n0 - 1]
    v = np.mean(r[valid[:n0]] ** 2)
    out[start] = v
    for t in range(start + 1, len(r)):
        if np.isfinite(r[t]):
            v = lam * v + (1 - lam) * r[t] ** 2
        out[t] = v
    return pd.Series(np.sqrt(out), ret.index)


def features(df, n, sigma=None):
    """ROC_n,t (log, valid returns only), sigma_t and z_n,t = ROC / (sigma_t sqrt(m)), m = valid returns used."""
    roc, m = window_sum(df["ret"], n)
    sigma = ewma_sigma(df["ret"]) if sigma is None else sigma
    return pd.DataFrame({"roc": roc, "sigma": sigma, "z": roc / (sigma * np.sqrt(m))}, index=df.index)


def outcome(ret, h):
    """y_h,t = sum of returns over rows t+2..t+1+h (from close t+1 to close t+1+h); label, uses the future."""
    s, _ = window_sum(ret, h)
    return s.shift(-(h + 1))


def spearman(x, y):
    d = pd.DataFrame({"x": x, "y": y}).dropna()
    return float(d.x.rank().corr(d.y.rank())) if len(d) > 2 else np.nan


def ic_bootstrap(x, y, blocks=BLOCKS, n_boot=N_BOOT, seed=SEED):
    """Spearman IC with moving-block bootstrap of the rank pairs: two-sided p = share of |IC* - IC| >= |IC|."""
    d = pd.DataFrame({"x": x, "y": y}).dropna()
    n = len(d)
    if n < 30:
        return {"n": n, "ic": np.nan, "p": np.nan, "p_by_block": {}, "ci": [np.nan, np.nan]}
    rx, ry = d.x.rank().to_numpy(), d.y.rank().to_numpy()
    ic = float(np.corrcoef(rx, ry)[0, 1])
    p_by, ci = {}, [np.nan, np.nan]
    for b in blocks:
        idx = block_indices(n, b, n_boot, seed)
        a, c = rx[idx], ry[idx]
        a, c = a - a.mean(1, keepdims=True), c - c.mean(1, keepdims=True)
        ics = (a * c).sum(1) / np.sqrt((a * a).sum(1) * (c * c).sum(1))
        p_by[b] = float((np.abs(ics - ic) >= abs(ic)).mean())
        if b == CI_BLOCK:
            ci = [float(np.quantile(ics, 0.025)), float(np.quantile(ics, 0.975))]
    return {"n": n, "ic": ic, "p": max(p_by.values()), "p_by_block": p_by, "ci": ci}


# ---------------------------------------------------------------- costs and rules
def side_cost(name, df):
    """Cost of one side as a fraction of price, per row (price = close of that row)."""
    if name in ("BTC",) or name.startswith("GOLD"):
        return pd.Series(PERP_SIDE, index=df.index)
    pv = MICRO[name.split("_")[0]]
    return (COMMISSION / pv + TICK) / df["close"]


def daily_funding(df):
    """BTCUSDT funding summed per return row: an event in UTC day D belongs to the row closing at D + 1 day."""
    f = load("BTCUSDT_funding")
    per_day = f["rate"].groupby(f.index.floor("D") + pd.Timedelta(days=1)).sum()
    return per_day.reindex(df.index).fillna(0.0)


def rule_returns(df, position, cost, funding, cost_mult=1.0):
    """Per-row GROSS and NET of a position decided at row t, held over the return of row t+2. Roll / gap rows held
    with a position pay one extra side (futures); NaN returns earn nothing."""
    held = position.shift(2).fillna(0.0)
    r = df["ret"]
    gross = held * r.fillna(0.0)
    trade = (held - held.shift(1).fillna(0.0)).abs() * cost.shift(1).bfill()
    roll = (held != 0) & r.isna() & (np.arange(len(r)) > 0)
    cst = cost_mult * (trade + roll * cost.shift(1).bfill() * held.abs())
    net = gross - cst - held * funding
    return pd.DataFrame({"gross": gross, "net": net})


def perf(rr, periods, entry_exit=0.0):
    """Annualised mean and Sharpe of GROSS and NET rows; entry_exit = one-off cost subtracted from NET total."""
    out = {}
    for k in ("gross", "net"):
        x = rr[k].to_numpy(float).copy()
        if k == "net" and len(x):
            x[0] -= entry_exit / 2
            x[-1] -= entry_exit / 2
        sd = x.std(ddof=1)
        out[k] = {"mean_ann": float(x.mean() * periods), "sharpe": float(x.mean() / sd * math.sqrt(periods)) if sd > 0 else np.nan,
                  "total_log": float(x.sum())}
    return out


# ---------------------------------------------------------------- per series
def describe(x):
    x = x.dropna()
    q = x.quantile([0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99])
    return {"count": int(len(x)), "mean": float(x.mean()), "sd": float(x.std()), **{f"q{int(k * 100):02d}": float(v) for k, v in q.items()},
            "skew": float(x.skew()), "excess_kurtosis": float(x.kurt())}


def regimes(df, sigma):
    vol_pct = sigma.expanding(min_periods=250).rank(pct=True)
    vol = pd.Series(np.select([vol_pct < 1 / 3, vol_pct > 2 / 3], ["low", "high"], "mid"), index=df.index).where(vol_pct.notna())
    up = window_sum(df["ret"], 250)[0]
    market = pd.Series(np.where(up > 0, "up", "down"), index=df.index).where(up.notna())
    return vol, market


def analyse(name, df):
    periods = PERIODS.get(name, 252)
    split_at = df.index[int(len(df) * SPLIT)]
    disc, val = df.index < split_at, df.index >= split_at
    sigma = ewma_sigma(df["ret"])
    cost = side_cost(name, df)
    funding = daily_funding(df) if name == "BTC" else pd.Series(0.0, index=df.index)
    vol_reg, mkt_reg = regimes(df, sigma)
    subs = SUBPERIODS.get(name, DEFAULT_SUB)
    long_only = pd.Series(1.0, index=df.index)
    bench = {}
    for seg, mask in (("discovery", disc), ("validation", val)):
        rr = rule_returns(df, long_only, cost, funding)[mask].iloc[2:]  # first held row inside the segment
        bench[seg] = perf(rr, periods, entry_exit=2 * float(cost[mask].mean()))
    cells, stats, last = [], {}, []
    for n in NS:
        f = features(df, n, sigma)
        stats[n] = {"roc": describe(f.roc), "z": describe(f.z)}
        tail = f.dropna(subset=["z"]).iloc[-20:]
        last += [{"series": name, "n": n, "close_time": str(t), "roc_log": r.roc, "roc_simple": math.expm1(r.roc), "z": r.z,
                  "sigma": r.sigma} for t, r in tail.iterrows()]
        rules = {}
        for rule, pos in (("long_flat", (f.roc > 0).astype(float)), ("long_short", np.sign(f.roc).fillna(0.0))):
            rules[rule] = {}
            for seg, mask in (("discovery", disc), ("validation", val)):
                rules[rule][seg] = perf(rule_returns(df, pos, cost, funding)[mask], periods)
                rules[rule][seg]["net_2x_cost"] = perf(rule_returns(df, pos, cost, funding, 2.0)[mask], periods)["net"]
        for h in HS:
            y = outcome(df["ret"], h)
            cell = {"series": name, "n": n, "h": h, "split_at": str(split_at),
                    "validation": ic_bootstrap(f.z[val], y[val]), "discovery_ic": spearman(f.z[disc], y[disc]),
                    "full_ic": spearman(f.z, y), "validation_roc_ic": spearman(f.roc[val], y[val]),
                    "full_roc_ic": spearman(f.roc, y)}
            ss = sign_slope(f.roc[val], y[val], n + h)
            ss["p"] = 2 * norm_sf(abs(ss["t"])) if np.isfinite(ss["t"]) else np.nan
            cell["validation_sign_slope"] = ss
            years = {str(yr): spearman(f.z[df.index.year == yr], y[df.index.year == yr]) for yr in sorted(set(df.index.year))}
            years = {k: v for k, v in years.items() if np.isfinite(v)}
            cell["by_year"] = years
            cell["share_years_ic_pos"] = float(np.mean([v > 0 for v in years.values()])) if years else np.nan
            cell["by_vol_tercile"] = {k: spearman(f.z[vol_reg == k], y[vol_reg == k]) for k in ("low", "mid", "high")}
            cell["by_market"] = {k: spearman(f.z[mkt_reg == k], y[mkt_reg == k]) for k in ("up", "down")}
            cell["by_subperiod"] = {f"{a}-{b}": spearman(f.z[(df.index.year >= int(a)) & (df.index.year <= int(b))],
                                                         y[(df.index.year >= int(a)) & (df.index.year <= int(b))]) for a, b in subs}
            cell["independent_windows_full"] = int(len(df) // n)
            cell["independent_windows_validation"] = int(val.sum() // n)
            cell["rules"] = rules
            cells.append(cell)
    return {"series": name, "instrument": series.INSTRUMENTS[name], "rows": len(df), "start": str(df.index[0]),
            "end": str(df.index[-1]), "valid_returns": int(df.ret.notna().sum()), "split_at": str(split_at),
            "attrs": dict(df.attrs), "benchmark_always_long": bench, "momentum_stats": stats,
            "post_holdout_cutoff": bool(df.index[0] >= holdout_start())}, cells, last


def verdict(cell):
    v = cell["validation"]
    ok = (v["ic"] > 0 and cell.get("p_holm", 1.0) < 0.05 and cell["discovery_ic"] > 0
          and cell["rules"]["long_short"]["validation"]["net"]["mean_ann"] > 0)
    return "directional signal with demonstrated predictive value" if ok else "descriptive market-state indicator only"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta, cells, last, failed = {}, [], [], {}
    for name in series.LOADERS:
        try:
            m, c, lv = analyse(name, series.LOADERS[name](cut=True))
            meta[name], cells, last = m, cells + c, last + lv
        except Exception as e:  # a failed series is logged, not hidden
            failed[name] = repr(e)
    for fam in (INTENDED, REFERENCE):
        sel = [c for c in cells if c["series"] in fam]
        for c, p in zip(sel, holm([c["validation"]["p"] for c in sel])):
            c["p_holm"] = float(p)
            c["holm_family"] = "I (intended)" if fam is INTENDED else "R (reference)"
    for c in cells:  # asset x n verdict: any h meeting the declared rule (design section 7)
        same = [verdict(d) for d in cells if d["series"] == c["series"] and d["n"] == c["n"]]
        c["conclusion"] = max(same, key=lambda v: v.startswith("directional")) if c["series"] in INTENDED else (
            "NOT VALIDATED (descriptive only, sample insufficient)" if c["series"] == "GOLD_PERP" else "reference only")
    flat = [{"series": c["series"], "n": c["n"], "h": c["h"], "family": c.get("holm_family", "none"),
             "val_n": c["validation"]["n"], "val_ic": c["validation"]["ic"], "val_ci_lo": c["validation"]["ci"][0],
             "val_ci_hi": c["validation"]["ci"][1], "p": c["validation"]["p"], "p_holm": c.get("p_holm", np.nan),
             **{f"p_L{b}": c["validation"]["p_by_block"].get(b, np.nan) for b in BLOCKS},
             "disc_ic": c["discovery_ic"], "full_ic": c["full_ic"], "val_roc_ic": c["validation_roc_ic"],
             "val_spread": c["validation_sign_slope"]["spread"], "val_nw_t": c["validation_sign_slope"]["t"],
             "share_years_ic_pos": c["share_years_ic_pos"], **{f"ic_vol_{k}": v for k, v in c["by_vol_tercile"].items()},
             **{f"ic_mkt_{k}": v for k, v in c["by_market"].items()}, **{f"ic_{k}": v for k, v in c["by_subperiod"].items()},
             "ls_val_gross_sharpe": c["rules"]["long_short"]["validation"]["gross"]["sharpe"],
             "ls_val_net_sharpe": c["rules"]["long_short"]["validation"]["net"]["sharpe"],
             "ls_val_net_mean_ann": c["rules"]["long_short"]["validation"]["net"]["mean_ann"],
             "ls_val_net2x_sharpe": c["rules"]["long_short"]["validation"]["net_2x_cost"]["sharpe"],
             "lf_val_net_sharpe": c["rules"]["long_flat"]["validation"]["net"]["sharpe"],
             "lf_disc_net_sharpe": c["rules"]["long_flat"]["discovery"]["net"]["sharpe"],
             "ls_disc_net_sharpe": c["rules"]["long_short"]["discovery"]["net"]["sharpe"],
             "indep_windows_val": c["independent_windows_validation"], "conclusion": c["conclusion"]} for c in cells]
    pd.DataFrame(flat).to_csv(OUT / "cells.csv", index=False)
    pd.DataFrame(last).to_csv(OUT / "last_values.csv", index=False)
    pd.DataFrame([{"series": s, "n": n, "measure": k, **d} for s, m in meta.items() for n, st in m["momentum_stats"].items()
                  for k, d in st.items()]).to_csv(OUT / "momentum_stats.csv", index=False)
    (OUT / "summary.json").write_text(json.dumps({"design": "research/foundation/momentum/design.md", "series": meta,
                                                  "cells": cells, "failed": failed}, indent=1, default=str), encoding="utf-8")
    params = {"n": NS, "h": HS, "ewma_lambda": LAM, "ewma_n0": N0, "valid_share": VALID_SHARE, "skip": 1,
              "split": SPLIT, "blocks": BLOCKS, "n_boot": N_BOOT, "seed": SEED, "primary": "Spearman IC of z, validation",
              "family_I": "36 tests Holm (BTC, NQ_FUT, ES_FUT)", "family_R": "48 tests Holm (references)"}
    for fam, names in FAMILY.items():
        sel = [c for c in cells if c["series"] in names]
        bad = {k: v for k, v in failed.items() if k in names}
        starts = [meta[s]["start"] for s in names if s in meta]
        ends = [meta[s]["end"] for s in names if s in meta]
        tid = log_trial({
            "strategy": "foundation_momentum", "strategy_version": "1.0", "status": "failed" if bad else "ok",
            "timeframe": "1d", "data_start": min(starts)[:10] if starts else "", "data_end": max(ends)[:10] if ends else "",
            "data_hash": data_hash([p for s in names for p in SOURCES[s]]),
            "params": dict(params, family=fam, series=list(names)),
            "costs": {"BTC/GOLD per side": PERP_SIDE, "BTC funding": "actual BTCUSDT_funding", "GOLD funding": "NOT modelled",
                      "NQ/ES per side": "(0.62 USD / point value + 0.25 pt) / close, MNQ pv 2, MES pv 5; one side per roll/gap row held",
                      "stress": "2x"},
            "gross": {f"{c['series']} n{c['n']} h{c['h']} LS val sharpe": round(c["rules"]["long_short"]["validation"]["gross"]["sharpe"], 3)
                      for c in sel if c["h"] == 1},
            "net": {f"{c['series']} n{c['n']} LS val sharpe": round(c["rules"]["long_short"]["validation"]["net"]["sharpe"], 3)
                    for c in sel if c["h"] == 1},
            "other": {"output": "research/foundation/momentum/output/summary.json",
                      "val_ic": {f"{c['series']} n{c['n']} h{c['h']}": [round(c["validation"]["ic"], 4), round(c.get("p_holm", np.nan), 4)]
                                 for c in sel},
                      "conclusions": sorted({f"{c['series']} n{c['n']}: {c['conclusion']}" for c in sel})},
            "error": json.dumps(bad) if bad else ""})
        print(fam, tid, "failed" if bad else "ok")


if __name__ == "__main__":
    main()
