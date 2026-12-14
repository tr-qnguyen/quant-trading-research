"""Foundation momentum v1.1 (design_v1_1.md): v1.0 re-run with the fixed loader plus added measures.
python -m research.foundation.momentum.run_v1_1                   full run, one trial row per family
python -m research.foundation.momentum.run_v1_1 --only NQ_FUT --no-log --draws 5   smoke run

Timing as v1.0: features use rows <= t; outcomes are labels from rows t+2 .. t+1+h (no-skip variant t+1 .. t+h).
"""
import argparse
import json
import math
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.validation.evaluate import block_indices, holm
from research.foundation import series
from research.foundation.momentum import run as v10
from research.foundation.volatility.run import wilson

OUT = Path(__file__).resolve().parent / "output_v1_1"
VERSION = "1.1"
RERUN_OF = {"BTC": "T00306", "NQ": "T00307", "ES": "T00308", "GOLD": "T00309"}
BURN_IN_YEARS, NULL_DRAWS, NULL_SEED = 5, 200, 20261211
TSMOM_N, COND_BLOCK = 252, 65


# ---------------------------------------------------------------- added formulas
def hit_rate(signal, y, h=1):
    """Share of rows where sign(signal) == sign(y) (zeros dropped); Wilson CI on N_eff = N / h (overlapping y).
    baseline_up = share of up outcomes = hit rate of always predicting 'up'."""
    d = pd.DataFrame({"s": np.sign(signal), "y": np.sign(y)}).dropna()
    d = d[(d.s != 0) & (d.y != 0)]
    n = len(d)
    if n < 30:
        return {"n": n, "n_eff": n / h, "hit": np.nan, "ci": [np.nan, np.nan], "baseline_up": np.nan,
                "expected_indep": np.nan, "excess": np.nan}
    hit, up, q = float((d.s == d.y).mean()), float((d.y > 0).mean()), float((d.s > 0).mean())
    return {"n": n, "n_eff": n / h, "hit": hit, "ci": wilson(hit * n / h, n / h), "baseline_up": up,
            "expected_indep": q * up + (1 - q) * (1 - up), "excess": hit - up}


def _diff(pos, y):
    return y[pos].mean() - y[~pos].mean()


def conditional_means(signal, y, block=COND_BLOCK, n_boot=v10.N_BOOT, seed=v10.SEED):
    """mean(y | signal > 0) - mean(y | signal < 0) in bp, moving-block bootstrap CI / two-sided p, Cohen-style d."""
    d = pd.DataFrame({"s": signal, "y": y}).dropna()
    d = d[d.s != 0]
    pos, yy = (d.s > 0).to_numpy(), d.y.to_numpy()
    n1, n2 = int(pos.sum()), int((~pos).sum())
    if n1 < 10 or n2 < 10:
        return {"n_pos": n1, "n_neg": n2, "mean_pos_bp": np.nan, "mean_neg_bp": np.nan, "diff_bp": np.nan,
                "ci_bp": [np.nan, np.nan], "p": np.nan, "d": np.nan}
    diff = _diff(pos, yy)
    pooled = math.sqrt(((n1 - 1) * yy[pos].var(ddof=1) + (n2 - 1) * yy[~pos].var(ddof=1)) / (n1 + n2 - 2))
    idx = block_indices(len(yy), block, n_boot, seed)
    P, Y = pos[idx], yy[idx]
    with np.errstate(invalid="ignore", divide="ignore"):
        diffs = (Y * P).sum(1) / P.sum(1) - (Y * ~P).sum(1) / (~P).sum(1)
    diffs = diffs[np.isfinite(diffs)]
    return {"n_pos": n1, "n_neg": n2, "mean_pos_bp": float(yy[pos].mean() * 1e4), "mean_neg_bp": float(yy[~pos].mean() * 1e4),
            "diff_bp": float(diff * 1e4), "ci_bp": [float(np.quantile(diffs, 0.025) * 1e4), float(np.quantile(diffs, 0.975) * 1e4)],
            "p": float((np.abs(diffs - diff) >= abs(diff)).mean()), "d": float(diff / pooled)}


def eval_years(index, burn_in=BURN_IN_YEARS):
    """Calendar years starting on or after first row + burn_in years (rolling-origin evaluation years)."""
    start = index[0] + pd.DateOffset(years=burn_in)
    return [y for y in sorted(set(index.year)) if pd.Timestamp(f"{y}-01-01", tz=index.tz) >= start]


def _rank_ic(a, b):
    return float(np.corrcoef(pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy())[0, 1])


def year_ics(z, y, year, years):
    ok = np.isfinite(z) & np.isfinite(y)
    return np.array([_rank_ic(z[m], y[m]) if (m := ok & (year == yr)).sum() > 2 else np.nan for yr in years])


def binom_sf(k, m):
    """P(X >= k), X ~ Binomial(m, 0.5): one-sided p of k 'positive' years out of m."""
    return sum(math.comb(m, i) for i in range(k, m + 1)) / 2 ** m


def null_year_ics(df, years, draws=NULL_DRAWS, seed=NULL_SEED):
    """Per-year IC under no predictability: valid returns permuted (NaN positions kept), z and y recomputed.
    Returns {(n, h): array (draws, len(years))}. Shuffling also removes volatility clustering (approximate null)."""
    rng = np.random.default_rng(seed)
    r = df["ret"].to_numpy(float)
    ok = np.flatnonzero(np.isfinite(r))
    year = df.index.year.to_numpy()
    out = {(n, h): np.full((draws, len(years)), np.nan) for n in v10.NS for h in v10.HS}
    for d in range(draws):
        s = r.copy()
        s[ok] = rng.permutation(r[ok])
        sh = pd.DataFrame({"ret": s}, index=df.index)
        sigma = v10.ewma_sigma(sh["ret"])
        ys = {h: v10.outcome(sh["ret"], h).to_numpy() for h in v10.HS}
        for n in v10.NS:
            z = v10.features(sh, n, sigma).z.to_numpy()
            for h in v10.HS:
                out[(n, h)][d] = year_ics(z, ys[h], year, years)
    return out


def tsmom_position(df, n=TSMOM_N):
    """Classic time-series momentum: sign of the n-row log return known at close t (NaN -> flat)."""
    return np.sign(v10.window_sum(df["ret"], n)[0]).fillna(0.0)


def outcome_noskip(ret, h):
    """y'_h,t = sum of returns over rows t+1..t+h (label, no skipped observation)."""
    return v10.window_sum(ret, h)[0].shift(-h)


# ---------------------------------------------------------------- per series
def subperiod_labels(name, index):
    lab = pd.Series(np.nan, index=index, dtype=object)
    for a, b in v10.SUBPERIODS.get(name, v10.DEFAULT_SUB):
        lab[(index.year >= int(a)) & (index.year <= int(b))] = f"{a}-{b}"
    return lab


def regime_cell(signal, y, h):
    hr = hit_rate(signal, y, h)
    d = pd.DataFrame({"s": signal, "y": y}).dropna()
    pos, neg = d.y[d.s > 0], d.y[d.s < 0]
    diff = (pos.mean() - neg.mean()) * 1e4 if len(pos) >= 10 and len(neg) >= 10 else np.nan
    return {"n": hr["n"], "hit_excess": hr["excess"], "diff_bp": float(diff)}


def extras(name, df, draws=NULL_DRAWS):
    periods = v10.PERIODS.get(name, 252)
    split_at = df.index[int(len(df) * v10.SPLIT)]
    val = df.index >= split_at
    disc = ~val
    sigma = v10.ewma_sigma(df["ret"])
    vol_reg, mkt_reg = v10.regimes(df, sigma)
    groups = {"vol": vol_reg, "mkt": mkt_reg, "sub": subperiod_labels(name, df.index)}
    cost = v10.side_cost(name, df)
    funding = v10.daily_funding(df) if name == "BTC" else pd.Series(0.0, index=df.index)
    tpos = tsmom_position(df)
    tsmom = {seg: v10.perf(v10.rule_returns(df, tpos, cost, funding)[m], periods) for seg, m in
             (("discovery", disc), ("validation", val))}
    tsmom["validation_net_2x"] = v10.perf(v10.rule_returns(df, tpos, cost, funding, 2.0)[val], periods)["net"]
    years = eval_years(df.index)
    null = null_year_ics(df, years, draws) if years else {}
    year = df.index.year.to_numpy()
    rows = []
    for n in v10.NS:
        f = v10.features(df, n, sigma)
        for h in v10.HS:
            y = v10.outcome(df["ret"], h)
            y0 = outcome_noskip(df["ret"], h)
            row = {"series": name, "n": n, "h": h, "hit": hit_rate(f.roc[val], y[val], h),
                   "cond": conditional_means(f.roc[val], y[val]),
                   "sens": {"ic_z_skip": v10.spearman(f.z[val], y[val]), "ic_roc_skip": v10.spearman(f.roc[val], y[val]),
                            "ic_z_noskip": v10.spearman(f.z[val], y0[val]), "ic_roc_noskip": v10.spearman(f.roc[val], y0[val])}}
            if years:
                obs = year_ics(f.z.to_numpy(), y.to_numpy(), year, years)
                ref = np.nanmean(null[(n, h)], axis=0)
                ok = np.isfinite(obs) & np.isfinite(ref)
                k, m = int((obs[ok] > ref[ok]).sum()), int(ok.sum())
                row["rolling"] = {"years": [int(v) for v in np.array(years)[ok]], "n_years": m, "ic": obs[ok].tolist(),
                                  "null_mean": ref[ok].tolist(), "share_above_null": k / m if m else np.nan,
                                  "binom_p": binom_sf(k, m) if m else np.nan,
                                  "share_above_0": float((obs[ok] > 0).mean()) if m else np.nan}
            else:
                row["rolling"] = {"n_years": 0, "note": "not applicable: no calendar year after a 5-year burn-in"}
            row["regimes"] = {g: {str(k): regime_cell(f.roc[lab == k], y[lab == k], h) for k in lab.dropna().unique()}
                              for g, lab in groups.items()}
            rows.append(row)
    return {"tsmom_252": tsmom, "eval_years": years, "null_draws": draws if years else 0}, rows


def asset_conclusion(name, cells):
    """design_v1_1.md section 4 (intended instruments); references are labelled, never validated."""
    if name == "GOLD_PERP":
        return "BLOCKED (XAUUSDT ~1 year, all after the holdout cutoff; v1.0: NOT VALIDATED, sample insufficient)"
    if name not in v10.INTENDED:
        return "reference only"
    if any(v10.verdict(c).startswith("directional") for c in cells):
        return "VALIDATED"
    if any(c["validation"]["ic"] > 0 and c["validation"]["p"] < 0.05 and c["discovery_ic"] > 0 for c in cells):
        return "INCONCLUSIVE"
    return "NOT VALIDATED"


def flat_row(c, e, meta):
    v, hr, cm, rr = c["validation"], e["hit"], e["cond"], e["rolling"]
    ls = c["rules"]["long_short"]["validation"]
    return {"series": c["series"], "n": c["n"], "h": c["h"], "split_at": c["split_at"], "val_n": v["n"], "val_ic": v["ic"],
            "val_ci_lo": v["ci"][0], "val_ci_hi": v["ci"][1], "p": v["p"], "p_holm": c.get("p_holm", np.nan),
            "family": c.get("holm_family", "none"), "disc_ic": c["discovery_ic"],
            "hit": hr["hit"], "hit_ci_lo": hr["ci"][0], "hit_ci_hi": hr["ci"][1], "baseline_up": hr["baseline_up"],
            "hit_expected_indep": hr["expected_indep"], "hit_excess": hr["excess"], "hit_n_eff": hr["n_eff"],
            "mean_pos_bp": cm["mean_pos_bp"], "mean_neg_bp": cm["mean_neg_bp"], "diff_bp": cm["diff_bp"],
            "diff_ci_lo_bp": cm["ci_bp"][0], "diff_ci_hi_bp": cm["ci_bp"][1], "diff_p": cm["p"], "cohen_d": cm["d"],
            "roll_years": rr["n_years"], "roll_share_above_null": rr.get("share_above_null", np.nan),
            "roll_binom_p": rr.get("binom_p", np.nan), "roll_share_above_0": rr.get("share_above_0", np.nan),
            **{k: e["sens"][k] for k in ("ic_z_skip", "ic_roc_skip", "ic_z_noskip", "ic_roc_noskip")},
            "ls_val_net_sharpe": ls["net"]["sharpe"], "ls_val_net_mean_ann": ls["net"]["mean_ann"],
            "always_long_val_net_sharpe": meta["benchmark_always_long"]["validation"]["net"]["sharpe"],
            "tsmom252_val_net_sharpe": meta["v1_1"]["tsmom_252"]["validation"]["net"]["sharpe"],
            "conclusion": c["conclusion"]}


def run(names, draws, log):
    OUT.mkdir(parents=True, exist_ok=True)
    meta, cells, ext, failed = {}, [], {}, {}
    for name in names:
        try:
            df = series.LOADERS[name](cut=True)
            m, c, _ = v10.analyse(name, df)
            m["v1_1"], rows = extras(name, df, draws)
            meta[name], cells = m, cells + c
            ext.update({(r["series"], r["n"], r["h"]): r for r in rows})
            print(name, "done", flush=True)
        except Exception:  # a failed series is logged, not hidden
            failed[name] = traceback.format_exc()[-1500:]
            print(name, "FAILED", failed[name])
    for fam in (v10.INTENDED, v10.REFERENCE):
        sel = [c for c in cells if c["series"] in fam]
        for c, p in zip(sel, holm([c["validation"]["p"] for c in sel]) if sel else []):
            c["p_holm"] = float(p)
            c["holm_family"] = "I (intended)" if fam is v10.INTENDED else "R (reference)"
    conclusions = {s: asset_conclusion(s, [c for c in cells if c["series"] == s]) for s in meta}
    for c in cells:
        c["conclusion"] = conclusions[c["series"]]
    flat = pd.DataFrame([flat_row(c, ext[(c["series"], c["n"], c["h"])], meta[c["series"]]) for c in cells])
    flat.to_csv(OUT / "cells_v1_1.csv", index=False)
    (OUT / "summary_v1_1.json").write_text(json.dumps({
        "design": "research/foundation/momentum/design_v1_1.md", "version": VERSION, "conclusions": conclusions,
        "series": meta, "cells": cells, "added": [ext[k] for k in sorted(ext)], "failed": failed},
        indent=1, default=str), encoding="utf-8")
    if log:
        log_families(meta, cells, conclusions, failed, names)
    return conclusions, flat, failed


def log_families(meta, cells, conclusions, failed, names):
    params = {"n": v10.NS, "h": v10.HS, "ewma_lambda": v10.LAM, "skip": 1, "split": v10.SPLIT, "blocks": v10.BLOCKS,
              "n_boot": v10.N_BOOT, "seed": v10.SEED, "family_I": "36 tests Holm", "family_R": "48 tests Holm",
              "added": "hit rate (Wilson, N/h), conditional means (block 65), rolling origin (5y burn-in, shuffled-null "
                       f"reference, {NULL_DRAWS} draws seed {NULL_SEED}), sensitivity, TSMOM 252 benchmark",
              "loader": "series.py with holiday-roll, unclosed-bar and reference_flags fixes",
              "design": "research/foundation/momentum/design_v1_1.md"}
    for fam, fam_names in v10.FAMILY.items():
        fam_names = [s for s in fam_names if s in names]
        if not fam_names:
            continue
        sel = [c for c in cells if c["series"] in fam_names]
        bad = {k: v for k, v in failed.items() if k in fam_names}
        starts = [meta[s]["start"] for s in fam_names if s in meta]
        ends = [meta[s]["end"] for s in fam_names if s in meta]
        tid = log_trial({
            "strategy": "foundation_momentum", "strategy_version": VERSION, "status": "failed" if bad else "ok",
            "timeframe": "1d", "data_start": min(starts)[:10] if starts else "", "data_end": max(ends)[:10] if ends else "",
            "data_hash": data_hash([p for s in fam_names for p in v10.SOURCES[s]]),
            "params": dict(params, family=fam, series=fam_names, rerun_of=RERUN_OF[fam]),
            "costs": {"BTC/GOLD per side": v10.PERP_SIDE, "BTC funding": "actual BTCUSDT_funding", "GOLD funding": "NOT modelled",
                      "NQ/ES per side": "(0.62 USD / point value + 0.25 pt) / close; one side per roll/gap row held", "stress": "2x"},
            "gross": {f"{c['series']} n{c['n']} LS val sharpe": round(c["rules"]["long_short"]["validation"]["gross"]["sharpe"], 3)
                      for c in sel if c["h"] == 1},
            "net": {**{f"{c['series']} n{c['n']} LS val sharpe": round(c["rules"]["long_short"]["validation"]["net"]["sharpe"], 3)
                       for c in sel if c["h"] == 1},
                    **{f"{s} TSMOM252 val sharpe": round(meta[s]["v1_1"]["tsmom_252"]["validation"]["net"]["sharpe"], 3)
                       for s in fam_names if s in meta},
                    **{f"{s} always-long val sharpe": round(meta[s]["benchmark_always_long"]["validation"]["net"]["sharpe"], 3)
                       for s in fam_names if s in meta}},
            "other": {"output": "research/foundation/momentum/output_v1_1/summary_v1_1.json",
                      "conclusions": {s: conclusions.get(s) for s in fam_names},
                      "val_ic_pholm": {f"{c['series']} n{c['n']} h{c['h']}": [round(c["validation"]["ic"], 4),
                                                                             round(c.get("p_holm", np.nan), 4)] for c in sel}},
            "error": json.dumps(bad) if bad else ""})
        print(fam, tid, "failed" if bad else "ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=list(series.LOADERS))
    ap.add_argument("--draws", type=int, default=NULL_DRAWS)
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    try:
        conclusions, flat, failed = run(a.only, a.draws, not a.no_log)
    except Exception:
        if not a.no_log:
            for fam, names in v10.FAMILY.items():
                if set(names) & set(a.only):
                    print(fam, log_trial({"strategy": "foundation_momentum", "strategy_version": VERSION, "status": "failed",
                                          "timeframe": "1d", "params": {"family": fam, "rerun_of": RERUN_OF[fam]},
                                          "error": traceback.format_exc()[-2000:]}))
        raise
    print(json.dumps(conclusions, indent=1))
    pd.set_option("display.width", 250)
    print(flat[["series", "n", "h", "val_n", "val_ic", "p_holm", "disc_ic", "hit", "baseline_up", "hit_excess", "diff_bp",
                "diff_ci_lo_bp", "diff_ci_hi_bp", "cohen_d", "roll_years", "roll_share_above_null", "roll_binom_p",
                "ic_z_noskip", "ls_val_net_sharpe", "tsmom252_val_net_sharpe", "always_long_val_net_sharpe"]].round(3).to_string())


if __name__ == "__main__":
    main()
