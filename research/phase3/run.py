"""Phase 3 runner (research/phase3/design.md): momentum (M), volatility 1-2 day (V), momentum x volatility (I),
price-path Monte Carlo (MCA). Each module of each asset logs one trial row.

Run: python -m research.phase3.run --asset BTC [--no-log]
     assets: BTC, QQQ, XAU (XAU refuses to run until research/gold data gate G1-G7 passes)
"""
import argparse
import hashlib
import json
import math
import time
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.data.store import PROCESSED
from lab.signals import volatility as vol
from lab.validation.evaluate import block_indices, holm
from research.article15.run import kupiec
from research.foundation import series
from research.foundation.momentum.run import BLOCKS, ewma_sigma, features, ic_bootstrap, spearman
from research.foundation.volatility import run as fv
from research.foundation.volatility.run_v1_1 import es_test, var_block
from research.phase3 import lib

HERE = Path(__file__).parent
OUT = HERE / "output"
DESIGN = HERE / "design.md"
VERSION = "1.0"
SEED = 20261210
NS, HS, HS_DESC = (130, 65, 14, 2), (1, 2), (5, 20)
SIGNALS = ("logroc", "z", "pct")
SPLIT = 0.6
COND_BLOCK, N_BOOT = 20, 2000
N_PATHS = 2000
SIMPLICITY = ("RW30", "EWMA94", "GJR-N", "HAR-RV")
INTERVALS = (0.5, 0.8, 0.9, 0.95, 0.98)
V1_1 = HERE.parent / "foundation" / "volatility" / "output_v1_1"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clean(o):
    """JSON-safe copy: numpy scalars to Python, NaN/inf to None."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return float(o) if math.isfinite(o) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


# ---------------------------------------------------------------- data
def _dated(df):
    """Loader frame (close_time index) -> naive UTC-day index of the bar (24/7 instruments: close_time - 1 day)."""
    out = df.copy()
    out.index = pd.DatetimeIndex((df.index - pd.Timedelta(days=1)).tz_localize(None).normalize(), name="date")
    return out


def btc_data():
    df = _dated(series.btc_perp(cut=True))
    fc = pd.read_csv(V1_1 / "forecasts_BTC.csv", index_col="date", parse_dates=True)
    params = pd.read_csv(V1_1 / "params_BTC_GJR-N.csv", index_col=0, parse_dates=True)
    rv15 = fv.rv15_btc()
    assert np.allclose(fc.r.dropna(), df.ret.reindex(fc.r.dropna().index), atol=1e-12), "forecast file vs loader"
    sources = [PROCESSED / "BTCUSDT_last_1d.parquet", PROCESSED / "BTCUSDT_last_15m.parquet",
               V1_1 / "forecasts_BTC.csv", V1_1 / "params_BTC_GJR-N.csv"]
    return {"asset": "BTC", "instrument": series.INSTRUMENTS["BTC"], "df": df, "fc": fc, "gjr_params": params,
            "rv_alt": rv15.rename("RV15"), "P": 365, "pct_window": 365, "oos": ("2022-01-01", "2025-12-02"),
            "sources": sources, "class": "(a)/(b) explored and reused pre-cutoff data", "max_label": "PARTIAL"}


def qqq_data():
    df = _dated(series.qqqusdt_perp())
    r = df.ret.dropna()
    fc = pd.DataFrame({"RW30": vol.rw_forecast(r), "EWMA94": vol.ewma_forecast(r, 0.94), "r": r})
    sources = sorted(p for p in series.QQQ_RAW.glob("*") if p.is_file())
    return {"asset": "QQQ", "instrument": series.INSTRUMENTS["QQQ_PERP"], "df": df, "fc": fc, "gjr_params": None,
            "rv_alt": None, "P": 365, "pct_window": 365, "oos": ("2000-01-01", "2100-01-01"), "sources": sources,
            "class": "post-cutoff only (245 returns): exploratory", "max_label": "EXPLORATORY",
            "blocked": {"GJR-N": "fewer than 365 returns", "HAR-RV": "fewer than 365 returns",
                        "MC FHS-GJR": "no GJR fit"}}


def xau_data():
    from research.phase3 import xau
    return xau.phase3_data()


LOAD = {"BTC": btc_data, "QQQ": qqq_data, "XAU": xau_data}


# ---------------------------------------------------------------- M: momentum
def min_detectable_ic(n_eff, z_alpha=1.959964):
    """IC detectable at 80 % power: atanh(IC) ~ N(., 1/(n-3)). Pass z_alpha = 2.865 for Holm over 24 (0.05/48)."""
    return float(math.tanh((z_alpha + 0.841621) / math.sqrt(max(n_eff - 3, 1))))


def cond_diff(signal, y, seed=SEED, block=COND_BLOCK, n_boot=N_BOOT):
    """mean(y | signal > 0) - mean(y | signal < 0) with a moving-block bootstrap CI (rows resampled jointly)."""
    d = pd.DataFrame({"s": signal, "y": y}).dropna()
    d = d[d.s != 0]
    pos, yy = (d.s > 0).to_numpy(), d.y.to_numpy()
    if pos.sum() < 5 or (~pos).sum() < 5:
        return {"diff": np.nan, "ci": [np.nan, np.nan], "n_pos": int(pos.sum()), "n_neg": int((~pos).sum())}
    idx = block_indices(len(d), block, n_boot, seed)
    p, v = pos[idx], yy[idx]
    with np.errstate(invalid="ignore", divide="ignore"):
        boot = (v * p).sum(1) / p.sum(1) - (v * ~p).sum(1) / (~p).sum(1)
    diff = yy[pos].mean() - yy[~pos].mean()
    return {"diff": float(diff), "ci": [float(np.nanquantile(boot, 0.025)), float(np.nanquantile(boot, 0.975))],
            "mean_pos": float(yy[pos].mean()), "mean_neg": float(yy[~pos].mean()),
            "n_pos": int(pos.sum()), "n_neg": int((~pos).sum())}


def mean_ci(x, seed=SEED, block=COND_BLOCK):
    x = pd.Series(x).dropna().to_numpy()
    if len(x) < 2 * block:   # fewer than two blocks: resamples barely differ from the sample, CI meaningless
        return {"n": len(x), "mean": float(x.mean()) if len(x) else np.nan, "ci": [np.nan, np.nan]}
    m = x[block_indices(len(x), min(block, len(x)), N_BOOT, seed)].mean(1)
    return {"n": len(x), "mean": float(x.mean()), "ci": [float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))]}


def state_table(states, y, df, z65, seed=SEED):
    """Forward outcomes per state label (descriptive)."""
    z65_fwd = z65.shift(-20)
    out = {}
    for s in sorted(states.dropna().unique()):
        m = states == s
        row = {"n": int(m.sum())}
        for h, yh in y.items():
            row[f"y{h}"] = mean_ci(yh[m], seed)
            v = yh[m].dropna()
            row[f"up_share_y{h}"] = float((v > 0).mean()) if len(v) else np.nan
        both = m & z65.notna() & z65_fwd.notna()
        row["p_z65_sign_flip_20d"] = float((np.sign(z65[both]) != np.sign(z65_fwd[both])).mean()) if both.any() else np.nan
        row["p_z65_positive_in_20d"] = float((z65_fwd[both] > 0).mean()) if both.any() else np.nan
        out[s] = row
    allm = states.notna()
    out["ALL"] = {"n": int(allm.sum()), **{f"y{h}": mean_ci(yh[allm], seed) for h, yh in y.items()},
                  **{f"up_share_y{h}": float((yh[allm].dropna() > 0).mean()) for h, yh in y.items()}}
    return out


def momentum_section(d):
    df = d["df"]
    split_at = df.index[int(len(df) * SPLIT)]
    disc, val = df.index < split_at, df.index >= split_at
    y = {h: lib.forward_return(df.ret, h) for h in HS + HS_DESC}
    sigs = {n: lib.momentum_signals(df, n, d["pct_window"]) for n in NS}
    equiv = max(abs(spearman(sigs[n].logroc, y[h]) - spearman(sigs[n].roc, y[h]))
                for n in NS for h in HS if np.isfinite(spearman(sigs[n].logroc, y[h])))
    cells = []
    for sig in SIGNALS:
        for n in NS:
            x = sigs[n][sig]
            for h in HS:
                v = ic_bootstrap(x[val], y[h][val])
                if v["n"] < 2 * max(BLOCKS):   # a block as long as the sample resamples it unchanged: p is meaningless
                    v.update(p=np.nan, ci=[np.nan, np.nan], p_invalid=f"n {v['n']} < 2 x block {max(BLOCKS)}")
                neff = v["n"] / h
                years = {str(yr): spearman(x[df.index.year == yr], y[h][df.index.year == yr])
                         for yr in sorted(set(df.index.year))}
                years = {k: float(w) for k, w in years.items() if np.isfinite(w)}
                cells.append({"signal": sig, "n": n, "h": h, "val_n": v["n"], "val_ic": v["ic"], "val_ci": v["ci"],
                              "p": v["p"], "p_invalid": v.get("p_invalid"), "disc_ic": spearman(x[disc], y[h][disc]),
                              "min_detectable_ic": min_detectable_ic(neff),
                              "min_detectable_ic_holm24": min_detectable_ic(neff, 2.865),
                              "class_val": lib.classification(x[val], y[h][val], h),
                              "cond_val": cond_diff(x[val], y[h][val]),
                              "by_year": years, "years_pos": sum(w > 0 for w in years.values()), "years": len(years)})
    ps = np.array([c["p"] if np.isfinite(c["p"]) else 1.0 for c in cells])
    for c, a in zip(cells, holm(ps)):
        c["p_holm"] = float(a)
        c["has_value"] = bool(c["val_ic"] > 0 and a < 0.05 and c["disc_ic"] > 0)
        c["verdict"] = ("PREDICTIVE (rule met)" if c["has_value"] else
                        "NOT VALIDATED" + (", underpowered" if c["min_detectable_ic"] > 0.10 else ""))
    persistence = {}
    for seg, mask in (("discovery", disc), ("validation", val)):
        persistence[seg] = {q: dict(zip(("vr", "z", "p"), lib.variance_ratio(df.ret[mask], q))) for q in (2, 5, 10, 20)}
    pv = [persistence["validation"][q]["p"] for q in (2, 5, 10, 20)]
    for q, a in zip((2, 5, 10, 20), holm(np.nan_to_num(pv, nan=1.0))):
        persistence["validation"][q]["p_holm"] = float(a)
    z65, z14 = sigs[65].z, sigs[14].z
    st = lib.momentum_states(z65, z14)
    cf = lib.conflict_states(sigs[130].logroc, sigs[65].logroc)
    states = {seg: state_table(st.where(mask), y, df, z65) for seg, mask in
              (("all", np.ones(len(df), bool)), ("discovery", disc), ("validation", val))}
    conflict = {seg: state_table(cf.where(mask), y, df, z65) for seg, mask in
                (("all", np.ones(len(df), bool)), ("discovery", disc), ("validation", val))}
    bench = {h: {"mean": float(y[h][val].mean()), "up_share": float((y[h][val].dropna() > 0).mean())} for h in HS}
    latest = {n: {k: float(sigs[n][k].dropna().iloc[-1]) if sigs[n][k].notna().any() else None
                  for k in ("logroc", "roc", "z", "pct")} for n in NS}
    return {"split_at": str(split_at), "rows": len(df), "val_rows": int(val.sum()), "roc_logroc_max_ic_diff": equiv,
            "cells": cells, "persistence": persistence, "states": states, "conflict_130_65": conflict,
            "benchmark_always_long_val": bench, "any_predictive": any(c["has_value"] for c in cells),
            "latest": latest}


# ---------------------------------------------------------------- V: volatility
def pool_tail(z, p=0.01, min_obs=250):
    """Per t, from z_s with s < t: empirical p-quantile and expected shortfall (mean of z below it)."""
    a = z.to_numpy(float)
    q, es = np.full(len(a), np.nan), np.full(len(a), np.nan)
    pool = []
    for t in range(len(a)):
        if len(pool) >= min_obs:
            arr = np.asarray(pool)
            q[t] = np.quantile(arr, p)
            es[t] = arr[arr <= q[t]].mean()
        if np.isfinite(a[t]):
            pool.append(a[t])
    return pd.Series(q, z.index), pd.Series(es, z.index)


def volatility_section(d):
    fc, (a, b) = d["fc"], d["oos"]
    models = [m for m in SIMPLICITY if m in fc]
    r = fc.r
    r2next = r.shift(-1)
    y = {1: r ** 2, 2: (r + r2next) ** 2}
    win = (fc.index >= a) & (fc.index <= b)
    common = win & fc[models].notna().all(axis=1) & r.notna() & r2next.notna()
    n = int(common.sum())
    res = {"models": models, "window": [a, b], "n_common": n,
           "first": str(fc.index[common][0]) if n else None, "last": str(fc.index[common][-1]) if n else None}
    loss = {}
    for h in HS:
        loss[h] = {m: {"qlike": vol.qlike(y[h][common], h * fc[m][common]),
                       "mse": (y[h][common] - h * fc[m][common]) ** 2} for m in models}
        res[f"h{h}"] = {m: {"qlike": float(loss[h][m]["qlike"].mean()), "mse": float(loss[h][m]["mse"].mean())}
                        for m in models}
    tests = []
    for h in HS:
        for m in models:
            if m == "RW30":
                continue
            g, stat, p1, p2 = fv.dm(loss[h]["RW30"]["qlike"], loss[h][m]["qlike"])
            tests.append({"h": h, "model": m, "gain_vs_rw30": g, "stat": stat, "p_one_sided": p1})
    for t, adj in zip(tests, holm(np.nan_to_num([t["p_one_sided"] for t in tests], nan=1.0))):
        t["p_holm"] = float(adj)
    res["dm_vs_rw30"] = tests
    pair = []
    for h in HS:
        for i, m1 in enumerate(models):
            for m2 in models[i + 1:]:
                g, stat, p1, p2 = fv.dm(loss[h][m1]["qlike"], loss[h][m2]["qlike"])
                pair.append({"h": h, "base": m1, "model": m2, "gain": g, "p_two_sided": p2})
    res["pairwise"] = pair
    res["recommended"], res["recommend_reason"] = recommend(models, res, tests, pair)
    # calibration, regimes, intervals, tails
    reg = fv.regimes(fc["EWMA94"]).reindex(fc.index)
    probs = sorted({(1 - c) / 2 for c in INTERVALS} | {1 - (1 - c) / 2 for c in INTERVALS})
    per = {}
    for m in models:
        h1 = fc[m]
        z = r / np.sqrt(h1)
        z2d = (r + r2next) / np.sqrt(2 * h1)
        q1 = lib.standardized_pool_quantiles(z, probs)
        q2 = lib.standardized_pool_quantiles(z2d.shift(1), probs)
        q2.index = fc.index
        zc, z2c = z[common], z2d[common]
        aa, bb, se_b, r2 = fv.nw_ols(y[1][common].to_numpy(), h1[common].to_numpy())
        cov = {}
        for c in INTERVALS:
            lo, hi = (1 - c) / 2, 1 - (1 - c) / 2
            qn = _norm_ppf(hi)
            for hz, zz, qq in ((1, zc, q1[common]), (2, z2c, q2[common])):
                ok = qq[lo].notna()
                k_n = int((zz.abs() <= qn).sum())
                k_f = int(((zz >= qq[lo]) & (zz <= qq[hi]) & ok).sum())
                neff = max(1, round(len(zz) / hz))
                cov[f"h{hz}_{c}"] = {"normal": k_n / len(zz), "normal_ci": lib.wilson(k_n / len(zz) * neff, neff),
                                     "fhs": k_f / ok.sum() if ok.sum() else np.nan,
                                     "fhs_ci": lib.wilson(k_f / ok.sum() * neff, neff) if ok.sum() else None,
                                     "fhs_n": int(ok.sum())}
        qt, est = pool_tail(z, 0.01)
        okf = qt[common].notna()
        hit_f = (zc < qt[common])[okf]
        lossf = -zc[okf][hit_f]
        per[m] = {"mean_z2": float((zc ** 2).mean()), "mz": {"a": aa, "b": bb, "se_b": se_b, "r2": r2},
                  "mean_z2_by_regime": {k: float((zc[reg[common] == k] ** 2).mean()) for k in ("LOW", "NORMAL", "HIGH")
                                        if (reg[common] == k).any()},
                  "coverage": cov,
                  "var1_normal": var_block(zc.to_numpy(), 0.01, "lower"),
                  "es1_normal": es_test(zc.to_numpy(), 0.01, n_sim=1000),
                  "var1_fhs": {"n": int(okf.sum()), "rate": float(hit_f.mean()), "kupiec_p": kupiec(hit_f.to_numpy(), 0.01),
                               "wilson95": lib.wilson(int(hit_f.sum()), int(okf.sum()))},
                  "es1_fhs_ratio": float(lossf.mean() / (-est[common][okf][hit_f]).mean()) if hit_f.any() else np.nan,
                  "uncertainty_abs_z_q10_q90": [float(zc.abs().quantile(0.1)), float(zc.abs().quantile(0.9))],
                  "by_year_qlike_gain_vs_rw30": {str(yr): float((loss[1]["RW30"]["qlike"] - loss[1][m]["qlike"])
                                                               [loss[1][m]["qlike"].index.year == yr].mean())
                                                  for yr in sorted(set(fc.index[common].year))}}
        g = per[m]["by_year_qlike_gain_vs_rw30"]
        per[m]["years_gain_pos"] = f"{sum(v > 0 for v in g.values())}/{len(g)}" if m != "RW30" else None
    res["per_model"] = per
    lags, events = lib.reaction_lags(r.fillna(0.0), {m: np.sqrt(fc[m]) for m in models})
    res["reaction_lag"] = {"events": events, **lags}
    if d.get("rv_alt") is not None:
        rv = d["rv_alt"].reindex(fc.index)
        okr = common & rv.notna()
        res["alt_target_rv"] = {m: float(vol.qlike(rv[okr], fc[m][okr]).mean()) for m in models}
        res["alt_target_n"] = int(okr.sum())
    return res


def _norm_ppf(p):
    from statistics import NormalDist
    return NormalDist().inv_cdf(p)


def recommend(models, res, tests, pair):
    winners = [m for m in models if m != "RW30" and all(
        t["p_holm"] < 0.05 for t in tests if t["model"] == m)]
    if not winners:
        return "RW30", "no model beats RW30 at h=1 and h=2 after Holm"
    both = [m for m in winners if all(res[f"h{h}"][m]["qlike"] == min(res[f"h{h}"][w]["qlike"] for w in winners)
                                      for h in HS)]
    best = both[0] if both else min(winners, key=lambda m: res["h1"][m]["qlike"] + res["h2"][m]["qlike"])
    for simpler in SIMPLICITY[:SIMPLICITY.index(best)]:
        if simpler not in models:
            continue
        ps = [p["p_two_sided"] for p in pair if {p["base"], p["model"]} == {simpler, best}]
        if simpler in winners or simpler == "RW30":
            if simpler != "RW30" and all(np.isfinite(x) and x >= 0.05 for x in ps):
                return simpler, f"{best} has the lowest QLIKE but is not significantly better than {simpler}"
    return best, "lowest mean QLIKE at h=1+2 among models Holm-better than RW30"


# ---------------------------------------------------------------- I: interaction
def interaction_section(d, mom):
    df = d["df"]
    split_at = pd.Timestamp(mom["split_at"])
    disc, val = df.index < split_at, df.index >= split_at
    z65 = features(df, 65).z
    sigma = ewma_sigma(df.ret)
    direction, level = lib.vol_states(sigma)
    st = lib.interaction_states(z65, direction, level)
    y = {h: lib.forward_return(df.ret, h) for h in (1, 2, 5)}
    mdd = lib.forward_max_drawdown(df.close, 20)
    sign = np.sign(z65)
    table = {}
    for seg, mask in (("discovery", disc), ("validation", val)):
        table[seg] = {}
        for s in sorted(st[mask].dropna().unique()):
            m = mask & (st == s).to_numpy()
            row = {"n": int(m.sum())}
            for h, yh in y.items():
                row[f"y{h}"] = mean_ci(yh[m])
                v = yh[m].dropna()
                row[f"y{h}_sd"] = float(v.std()) if len(v) > 1 else np.nan
            v5 = y[5][m].dropna()
            row["y5_skew"] = float(v5.skew()) if len(v5) > 2 else np.nan
            row["y5_q05"] = float(v5.quantile(0.05)) if len(v5) else np.nan
            if not s.startswith("WEAK"):
                for h in (1, 2):
                    hh = pd.DataFrame({"s": sign[m], "y": y[h][m]}).dropna()
                    hh = hh[hh.y != 0]
                    row[f"hit_mom_sign_h{h}"] = float((np.sign(hh.y) == hh.s).mean()) if len(hh) else np.nan
            mm = mdd[m].dropna()
            row["mdd20_median"], row["mdd20_p90"] = (float(mm.median()), float(mm.quantile(0.9))) if len(mm) else (np.nan, np.nan)
            table[seg][s] = row
    tests = []
    for h in (1, 2):
        dd = pd.DataFrame({"z": z65, "y": y[h], "dir": direction}).loc[val].dropna()
        rise = (dd.dir == "RISING").to_numpy()
        rz, ry = dd.z.to_numpy(), dd.y.to_numpy()

        def ic(zv, yv):
            return pd.Series(zv).rank().corr(pd.Series(yv).rank()) if len(zv) > 10 else np.nan
        diff = ic(rz[rise], ry[rise]) - ic(rz[~rise], ry[~rise])
        boot = np.array([ic(rz[i][rise[i]], ry[i][rise[i]]) - ic(rz[i][~rise[i]], ry[i][~rise[i]])
                         for i in block_indices(len(dd), COND_BLOCK, 500, SEED + h)], dtype=float)
        tests.append({"test": f"I-1 h{h}", "ic_rising": ic(rz[rise], ry[rise]), "ic_falling": ic(rz[~rise], ry[~rise]),
                      "diff": diff, "ci": [float(np.nanquantile(boot, 0.025)), float(np.nanquantile(boot, 0.975))],
                      "p": float(2 * min(np.nanmean(boot <= 0), np.nanmean(boot >= 0))),
                      "n": len(dd), "boot_draws": 500})
    for h in (1, 2):
        dd = pd.DataFrame({"s": sign, "y": y[h], "dir": direction})
        dd = dd[dd.s.notna() & (dd.s != 0) & dd.y.notna() & dd.dir.notna() & (dd.y != 0)]
        hit = (np.sign(dd.y) == dd.s)
        dsc, vl = dd.index < split_at, dd.index >= split_at
        rates = {k: float(hit[dsc & (dd.dir == k).to_numpy()].mean()) for k in ("RISING", "FALLING")}
        chosen = max(rates, key=rates.get)
        hv = hit[vl].to_numpy().astype(float)
        sel = (dd.dir[vl] == chosen).to_numpy()
        diff = hv[sel].mean() - hv.mean()
        idx = block_indices(len(hv), COND_BLOCK, N_BOOT, SEED + 10 + h)
        hb, sb = hv[idx], sel[idx]
        with np.errstate(invalid="ignore", divide="ignore"):
            boot = (hb * sb).sum(1) / sb.sum(1) - hb.mean(1)
        tests.append({"test": f"I-2 h{h}", "chosen_in_discovery": chosen, "disc_hit": rates,
                      "val_hit_all": float(hv.mean()), "val_hit_chosen": float(hv[sel].mean()), "diff": float(diff),
                      "ci": [float(np.nanquantile(boot, 0.025)), float(np.nanquantile(boot, 0.975))],
                      "p": float(2 * min(np.nanmean(boot <= 0), np.nanmean(boot >= 0))), "n_val": int(len(hv))})
    for t, a in zip(tests, holm(np.nan_to_num([t["p"] for t in tests], nan=1.0))):
        t["p_holm"] = float(a)
    improves = any(t["test"].startswith("I-2") and t["p_holm"] < 0.05 and t["diff"] > 0 for t in tests)
    latest = {"state": st.dropna().iloc[-1] if st.notna().any() else None,
              "date": str(st.dropna().index[-1]) if st.notna().any() else None}
    return {"table": table, "tests": tests, "combination_improves": improves, "latest": latest}


# ---------------------------------------------------------------- MCA: price paths
def gjr_h1_and_params(d, fc, t_next):
    p = d["gjr_params"]
    if p is None or "GJR-N" not in fc or not np.isfinite(fc["GJR-N"].get(t_next, np.nan)):
        return None
    p = p[p.index <= t_next]
    if p.empty:
        return None
    row = p.iloc[-1]
    return float(fc["GJR-N"][t_next]), (float(row.alpha), float(row.beta), float(row.gamma), float(row["var"]))


def montecarlo_section(d):
    df, fc, (a, b) = d["df"], d["fc"], d["oos"]
    r = df.ret
    sig = ewma_sigma(r)                                # known at t: forecast for t+1
    z_e = r / sig.shift(1)                             # EWMA standardized residual of day s
    z_g = r / np.sqrt(fc["GJR-N"].reindex(r.index)) if "GJR-N" in fc else None
    H = max(lib.MC_HORIZONS)
    rr = r.to_numpy()
    idx = np.flatnonzero((df.index >= a) & (df.index <= b))
    methods = ["N-EWMA", "T-EWMA", "FHS-EWMA", "SBB"] + (["FHS-GJR"] if d["gjr_params"] is not None else [])
    rows = {m: [] for m in methods}
    used = 0
    for k, t in enumerate(idx):
        if t + H >= len(rr) or not np.isfinite(rr[t + 1:t + 1 + H]).all() or not np.isfinite(sig.iloc[t]):
            continue
        pool = z_e.iloc[:t + 1].dropna().to_numpy()
        past = r.iloc[:t + 1].dropna().to_numpy()
        if len(pool) < 250:
            continue
        used += 1
        realized = rr[t + 1:t + 1 + H]
        s = float(sig.iloc[t])
        rng = np.random.default_rng(SEED + k)
        sims = {"N-EWMA": lib.sim_normal(s, H, N_PATHS, rng),
                "T-EWMA": lib.sim_student(s, lib.student_nu(pool), H, N_PATHS, rng),
                "FHS-EWMA": lib.sim_fhs_ewma(s * s, pool, H, N_PATHS, rng),
                "SBB": lib.sim_stationary_bootstrap(past, H, N_PATHS, rng)}
        if "FHS-GJR" in methods:
            g = gjr_h1_and_params(d, fc, df.index[t + 1])
            gp = z_g.iloc[:t + 1].dropna().to_numpy()
            if g is None or len(gp) < 250:
                sims["FHS-GJR"] = None
            else:
                sims["FHS-GJR"] = lib.sim_fhs_gjr(g[0], gp, g[1], H, N_PATHS, rng)
        for m in methods:
            if sims.get(m) is not None:
                rows[m].append((df.index[t], lib.path_metrics(sims[m], realized, s)))
    return summarize_mc(rows, used)


def summarize_mc(rows, used):
    out = {"origins": used, "n_paths": N_PATHS, "seed": f"{SEED} + origin index"}
    pin = {}
    for m, lst in rows.items():
        if not lst:
            out[m] = {"n": 0}
            continue
        dates = pd.DatetimeIndex([x[0] for x in lst])
        res = {"n": len(lst), "first": str(dates[0]), "last": str(dates[-1])}
        for H in lib.MC_HORIZONS:
            v = [x[1][H] for x in lst]
            neff = max(1, len(v) // H)
            pit = np.sort([x["pit"] for x in v])
            ks = float(np.max(np.abs(pit - (np.arange(1, len(pit) + 1) - 0.5) / len(pit))))
            hits5 = [x for x in v if x["var5_hit"]]
            pin[(m, H)] = pd.Series([x["pinball"] for x in v], index=dates)
            res[H] = {"pinball": float(np.mean([x["pinball"] for x in v])),
                      "cover90": float(np.mean([x["in90"] for x in v])), "cover98": float(np.mean([x["in98"] for x in v])),
                      "cover90_ci_neff": lib.wilson(np.mean([x["in90"] for x in v]) * neff, neff),
                      "var1_rate": float(np.mean([x["var1_hit"] for x in v])),
                      "var5_rate": float(np.mean([x["var5_hit"] for x in v])),
                      "es5_ratio": float(np.mean([-x["y"] for x in hits5]) / np.mean([-x["es5"] for x in hits5])) if hits5 else np.nan,
                      "pit_ks": ks, "p_touch_mean": float(np.mean([x["p_touch"] for x in v])),
                      "touch_rate": float(np.mean([x["touch"] for x in v]))}
        mv = [x[1]["mdd"] for x in lst]
        res["mdd20"] = {"pred_p_mdd_ge_10pct": float(np.mean([x["p_mdd"] for x in mv])),
                        "realized_rate": float(np.mean([x["mdd_hit"] for x in mv])),
                        "brier": float(np.mean([(x["p_mdd"] - x["mdd_hit"]) ** 2 for x in mv])),
                        "pred_mdd_p95_mean": float(np.mean([x["mdd_p95"] for x in mv])),
                        "realized_mdd_p95": float(np.quantile([x["realized"] for x in mv], 0.95))}
        out[m] = res
    live = [m for m in rows if rows[m]]
    common = set.intersection(*[{x[0] for x in rows[m]} for m in live]) if live else set()
    out["common_sample"] = {"n": len(common), "first": str(min(common)) if common else None}
    for m in live:
        v = [x[1] for x in rows[m] if x[0] in common]
        out["common_sample"][m] = {H: {"pinball": float(np.mean([x[H]["pinball"] for x in v])),
                                       "cover90": float(np.mean([x[H]["in90"] for x in v])),
                                       "cover98": float(np.mean([x[H]["in98"] for x in v])),
                                       "var1_rate": float(np.mean([x[H]["var1_hit"] for x in v])),
                                       "var5_rate": float(np.mean([x[H]["var5_hit"] for x in v]))}
                                   for H in lib.MC_HORIZONS}
    tests = []
    for m in rows:
        if m == "N-EWMA" or not rows[m]:
            continue
        for H in (1, 2, 5):
            base, mod = pin[("N-EWMA", H)], pin[(m, H)]
            j = base.index.intersection(mod.index)
            g, stat, p1 = vol.diebold_mariano(base[j].to_numpy(), mod[j].to_numpy(), lags=max(5, H))
            tests.append({"method": m, "H": H, "gain_vs_normal": float(g), "p_one_sided": float(p1), "n": len(j)})
    for t, a in zip(tests, holm(np.nan_to_num([t["p_one_sided"] for t in tests], nan=1.0))):
        t["p_holm"] = float(a)
    out["dm_pinball_vs_normal"] = tests
    return out


# ---------------------------------------------------------------- main
def log(d, module, status, params, other, error="", nolog=False):
    if nolog:
        return None
    df = d["df"]
    return log_trial({"strategy": f"phase3_{module}", "strategy_version": VERSION, "status": status, "timeframe": "1d",
                      "data_start": str(df.index[0].date()), "data_end": str(df.index[-1].date()),
                      "data_hash": data_hash(d["sources"]),
                      "params": {"asset": d["asset"], "design": "research/phase3/design.md",
                                 "design_sha256": sha256(DESIGN), "seed": SEED, **params},
                      "costs": "none (forecast / descriptive evaluation, no trades)", "gross": "", "net": "",
                      "other": json.dumps(clean(other), sort_keys=True)[:6000], "error": error})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True, choices=sorted(LOAD))
    ap.add_argument("--no-log", action="store_true")
    ap.add_argument("--only", default="M,V,I,MCA")
    a = ap.parse_args()
    d = LOAD[a.asset]()
    out = OUT / a.asset
    out.mkdir(parents=True, exist_ok=True)
    prev = json.loads((out / "results.json").read_text(encoding="utf-8")) if (out / "results.json").exists() else {}
    results = {**prev, "asset": a.asset, "instrument": d["instrument"], "data_class": d["class"], "max_label": d["max_label"],
               "blocked": d.get("blocked", {}), "run_utc": pd.Timestamp.now(tz="UTC").isoformat(),
               "design_sha256": sha256(DESIGN), "rows": len(d["df"]),
               "start": str(d["df"].index[0].date()), "end": str(d["df"].index[-1].date())}
    only = set(a.only.split(","))
    steps = [("M", "momentum", lambda: momentum_section(d)),
             ("V", "volatility", lambda: volatility_section(d)),
             ("I", "interaction", lambda: interaction_section(d, results["momentum"])),
             ("MCA", "montecarlo_paths", lambda: montecarlo_section(d))]
    for key, name, fn in steps:
        if key not in only:
            continue
        t0 = time.time()
        try:
            results[name] = fn()
            status, err = "ok", ""
        except Exception:
            err = traceback.format_exc()
            results[name] = {"error": err}
            status = "failed"
            print(err)
        results[name + "_seconds"] = round(time.time() - t0, 1)
        summary = summary_for_log(name, results[name]) if status == "ok" else {}
        tid = log(d, name, status, {"module": key}, summary, err[-1500:], a.no_log)
        results[name + "_trial"] = tid
        print(f"{a.asset} {name}: {status} in {results[name + '_seconds']} s, trial {tid}")
        (out / "results.json").write_text(json.dumps(clean(results), indent=1), encoding="utf-8")


def summary_for_log(name, r):
    if name == "momentum":
        best = sorted(r["cells"], key=lambda c: c["p_holm"])[:3]
        return {"any_predictive": r["any_predictive"], "split_at": r["split_at"],
                "best3": [{k: c[k] for k in ("signal", "n", "h", "val_ic", "p", "p_holm", "disc_ic")} for c in best],
                "tests": len(r["cells"])}
    if name == "volatility":
        return {"recommended": r["recommended"], "reason": r["recommend_reason"], "n": r["n_common"],
                "h1": r["h1"], "h2": r["h2"], "dm": r["dm_vs_rw30"]}
    if name == "interaction":
        return {"combination_improves": r["combination_improves"], "tests": r["tests"]}
    if name == "montecarlo_paths":
        return {"origins": r["origins"], "dm": r["dm_pinball_vs_normal"]}
    return {}


if __name__ == "__main__":
    main()
