"""Foundation volatility v1.1 (design_v1_1.md): v1.0 re-run with the fixed loader plus VaR / ES backtests,
explicit segments, regime calibration and parameter stability. Forecast evaluation only: no trading, no costs.

python -m research.foundation.volatility.run_v1_1            full run (v1.0 forecasts recomputed, ~10 min), logged
python -m research.foundation.volatility.run_v1_1 --smoke    added measures on the v1.0 BTC forecast file, no log
"""
import argparse
import hashlib
import json
import math
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import log_trial
from lab.validation.evaluate import holm, norm_sf
from research.article15.run import kupiec
from research.foundation.volatility import run as fv

OUT = Path(__file__).parent / "output_v1_1"
VERSION = "1.1.0"
RERUN_OF = {"BTC": "T00311", "NQ": "T00312", "ES": "T00313", "GOLD": "T00314"}
VAR_Q = {0.01: 2.3263478740408408, 0.05: 1.6448536269514722}     # standard normal upper quantiles
IN_SAMPLE = {"BTC": ("2021-01-01", "2021-12-31"), "NQ_FUT": ("1999-01-01", "2009-12-31"),
             "ES_FUT": ("1999-01-01", "2009-12-31"), "NQ_CASH": ("1999-01-01", "2009-12-31"),
             "ES_CASH": ("1999-01-01", "2009-12-31"), "GOLD_FUT": ("1999-01-01", "2012-12-31"),
             "GOLD_ETF": ("1999-01-01", "2012-12-31")}
N_BOOT, N_SIM, SEED = 5000, 5000, 0


# ---------------------------------------------------------------- VaR / ES formulas
def es_normal(p):
    """Expected shortfall of N(0,1) beyond the p-quantile, in sigma units: phi(q_p) / p."""
    q = VAR_Q[p]
    return math.exp(-q * q / 2) / math.sqrt(2 * math.pi) / p


def _ll(k, n, p):
    return (k * math.log(p) if k else 0.0) + ((n - k) * math.log(1 - p) if n - k else 0.0)


def lr_uc(hits, p):
    """Kupiec unconditional coverage LR statistic (chi2_1)."""
    n, k = len(hits), int(np.sum(hits))
    return max(2 * (_ll(k, n, k / n) - _ll(k, n, p)), 0.0)


def christoffersen(hits):
    """Christoffersen (1998) independence test: first-order Markov chain of hits vs i.i.d. hits, LR ~ chi2_1."""
    h = np.asarray(hits, bool)
    a, b = h[:-1], h[1:]
    n00, n01, n10, n11 = (int(((a == i) & (b == j)).sum()) for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)))
    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0
    pi = (n01 + n11) / max(len(a), 1)
    lr = max(2 * (_ll(n01, n00 + n01, pi01) + _ll(n11, n10 + n11, pi11) - _ll(n01 + n11, len(a), pi)), 0.0)
    return {"n00": n00, "n01": n01, "n10": n10, "n11": n11, "pi01": pi01, "pi11": pi11, "lr_ind": lr,
            "p_ind": float(2 * norm_sf(math.sqrt(lr)))}


def var_block(z, p, tail):
    """Exceedances of the normal VaR at level p: lower tail z < -q (long loss), upper tail z > q (short loss)."""
    z = np.asarray(z, float)
    hits = z < -VAR_Q[p] if tail == "lower" else z > VAR_Q[p]
    c = christoffersen(hits)
    uc = lr_uc(hits, p)
    return {"n": int(len(z)), "count": int(hits.sum()), "rate": float(hits.mean()), "nominal": p,
            "wilson95": fv.wilson(int(hits.sum()), len(z)), "kupiec_p": kupiec(hits, p), "lr_uc": uc,
            "lr_ind": c["lr_ind"], "p_ind": c["p_ind"], "pi11": c["pi11"], "p_cc": float(math.exp(-(uc + c["lr_ind"]) / 2))}


def es_test(z, p, n_boot=N_BOOT, n_sim=N_SIM, seed=SEED):
    """Lower-tail ES backtest in sigma units under the model's Normal distribution.
    ratio = mean(-z | z < -q) / ES_p (1 = correct, > 1 = losses beyond VaR under-stated), i.i.d. bootstrap CI.
    Acerbi-Szekely Z2 = sum(z * hit) / (T p ES_p) + 1 (0 under the model, < 0 = risk under-stated); one-sided p from
    simulations of i.i.d. N(0,1) z."""
    z = np.asarray(z, float)
    q, es, T = VAR_Q[p], es_normal(p), len(z)
    hit = z < -q
    loss = -z[hit]
    rng = np.random.default_rng(seed)
    ratio = float(loss.mean() / es) if len(loss) else np.nan
    ci = [np.nan, np.nan]
    if len(loss) >= 2:
        boot = rng.choice(loss, (n_boot, len(loss))).mean(1) / es
        ci = [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))]
    z2 = float((z * hit).sum() / (T * p * es) + 1)
    sims = []
    for k in range(0, n_sim, 500):
        s = rng.standard_normal((min(500, n_sim - k), T))
        sims.append((s * (s < -q)).sum(1) / (T * p * es) + 1)
    sims = np.concatenate(sims)
    return {"n_exceed": int(hit.sum()), "ratio": ratio, "ci": ci, "z2": z2, "z2_p": float((sims <= z2).mean())}


def diagnostics(r, h, bench, window):
    """Added measures on rows where r, the model forecast h and the RW30 benchmark are all defined (as v1.0
    evaluate) inside window. h_t is the forecast made before t; regimes use past forecasts only (fv.regimes)."""
    d = pd.DataFrame({"r": r, "h": h, "b": bench}).dropna()
    reg = fv.regimes(h).reindex(d.index)
    m = (d.index >= window[0]) & (d.index <= window[1])
    d, reg = d[m], reg[m]
    if len(d) < 30:
        return {"n": int(len(d))}
    z = (d.r / np.sqrt(d.h)).to_numpy()
    out = {"n": int(len(d)), "first": str(d.index[0].date()), "last": str(d.index[-1].date()),
           "mean_z2": float((z ** 2).mean()),
           "var": {tail: {str(p): var_block(z, p, tail) for p in VAR_Q} for tail in ("lower", "upper")},
           "es_lower": {str(p): es_test(z, p) for p in VAR_Q},
           "z_q0.001": float(np.quantile(z, 0.001)), "z_q0.999": float(np.quantile(z, 0.999)),
           "by_regime": {}}
    for k in ("LOW", "NORMAL", "HIGH", "UNDEFINED"):
        zz = z[reg.to_numpy() == k]
        if len(zz):
            out["by_regime"][k] = {"n": int(len(zz)), "mean_z2": float((zz ** 2).mean()),
                                   **{f"var{int(p * 100)}_rate": float((zz < -VAR_Q[p]).mean()) for p in VAR_Q},
                                   **{f"var{int(p * 100)}_kupiec_p": kupiec(zz < -VAR_Q[p], p) for p in VAR_Q}}
    v1, es1 = out["var"]["lower"]["0.01"], out["es_lower"]["0.01"]
    out["understates_extremes"] = bool((v1["rate"] > 0.01 and v1["kupiec_p"] < 0.05) or es1["ci"][0] > 1 or es1["z2_p"] < 0.05)
    return out


# ---------------------------------------------------------------- parameter stability
def persistence(p):
    """GJR: alpha + beta + gamma / 2 (Normal innovations); EGARCH: beta (log-variance persistence)."""
    return p["beta"].copy() if "c" in p.columns else p["alpha"] + p["beta"] + p["gamma"] / 2


def param_stability(p):
    s = persistence(p)
    mean = float(s.mean())
    return {"refits": int(len(s)), "range": [float(s.min()), float(s.max())], "mean": mean,
            "half_life_at_mean": float(math.log(0.5) / math.log(mean)) if 0 < mean < 1 else np.inf,
            "by_year": {str(y): {"min": float(g.min()), "mean": float(g.mean()), "max": float(g.max())}
                        for y, g in s.groupby(s.index.year)}}


# ---------------------------------------------------------------- run
def segments(name):
    base = name.replace("_DEPLOYED", "_FUT")
    seg = {"validation": fv.OOS[base]}
    if base in IN_SAMPLE:
        seg["in_sample"] = IN_SAMPLE[base]
    return seg


def extras(folder, names):
    out = {}
    for name in names:
        f = pd.read_csv(folder / f"forecasts_{name}.csv", index_col=0, parse_dates=True)
        out[name] = {m: {seg: diagnostics(f["r"], f[m], f["RW30"], w) for seg, w in segments(name).items()}
                     for m in f.columns if m not in ("r", "RW30")}
        print(name, "diagnostics done", flush=True)
    stab = {p.stem.replace("params_", ""): param_stability(pd.read_csv(p, index_col=0, parse_dates=True))
            for p in sorted(folder.glob("params_*.csv"))}
    return out, stab


def label(name, decision):
    if name == "GOLD_PERP":
        return "BLOCKED (n < 500 by construction; all data after the holdout cutoff)"
    s = decision["status"]
    if s == "VALIDATED":
        return "VALIDATED (reused validation segment; no clean OOS exists)"
    return f"NOT VALIDATED ({'PARTIAL, ' if s == 'PARTIAL' else ''}failed {', '.join(decision['failed'])})"


def var_family(diag):
    """24 diagnostic tests: dashboard model x {1 %, 5 %} x {Kupiec, Christoffersen} lower tail, validation; Holm."""
    rows = []
    for n, m in fv.DASHBOARD.items():
        for p in ("0.01", "0.05"):
            v = diag[n][m]["validation"]["var"]["lower"][p]
            rows += [{"instrument": n, "model": m, "level": p, "test": "kupiec", "p": v["kupiec_p"]},
                     {"instrument": n, "model": m, "level": p, "test": "christoffersen_ind", "p": v["p_ind"]}]
    for row, ph in zip(rows, holm([r["p"] for r in rows])):
        row["holm_p"] = float(ph)
    return rows


def main(log=True):
    OUT.mkdir(parents=True, exist_ok=True)
    fv.OUT, fv.VERSION = OUT, VERSION      # v1.0 pipeline writes its own outputs into output_v1_1
    res = fv.run(log=False)
    diag, stab = extras(OUT, list(res["results"]))
    vfam = var_family(diag)
    labels = {n: label(n, d) for n, d in res["decision"].items()}
    v11 = {"design": "research/foundation/volatility/design_v1_1.md", "version": VERSION, "labels": labels,
           "segments": {n: segments(n) for n in res["results"]}, "diagnostics": diag, "param_stability": stab,
           "var_family_holm": vfam, "decision_v1_rule": res["decision"], "secondary_dm": res["secondary"]}
    (OUT / "metrics_v1_1.json").write_text(json.dumps(v11, indent=1, default=str), encoding="utf-8")
    if log:
        log_families(res, diag, stab, labels, vfam)
    return res, v11


def log_families(res, diag, stab, labels, vfam, status="ok", error=""):
    for fam in ("BTC", "NQ", "ES", "GOLD"):
        names = [n for n, f in fv.FAMILY.items() if f == fam]
        rec = {"strategy": "foundation_volatility", "strategy_version": VERSION, "status": status, "timeframe": "1d",
               "params": {"instruments": names, "rerun_of": RERUN_OF[fam], "design": "research/foundation/volatility/design_v1_1.md",
                          "loader": "series.py with holiday-roll, unclosed-bar and reference_flags fixes",
                          "dashboard_model": {n: fv.DASHBOARD.get(n, "context") for n in names}, "min_days": fv.MIN_DAYS,
                          "segments": {n: segments(n) for n in names}, "dm_lags": fv.DM_LAGS, "var_levels": [0.01, 0.05],
                          "es": f"ratio (iid bootstrap {N_BOOT}) + Acerbi-Szekely Z2 ({N_SIM} sims), seed {SEED}"},
               "costs": {"note": "not applicable: forecast evaluation, no trading"},
               "gross": {"note": "not applicable"}, "net": {"note": "not applicable"}, "error": error}
        if res is not None:
            rec["data_hash"] = hashlib.sha256("".join(res["meta"]["data_hash"][n] for n in names if n in res["meta"]["data_hash"])
                                              .encode()).hexdigest()
            spans = [(v["first"], v["last"]) for n in names for v in res["results"].get(n, {}).values()]
            rec["data_start"], rec["data_end"] = min(s[0] for s in spans), max(s[1] for s in spans)
            dash = {n: diag[n][fv.DASHBOARD[n]]["validation"] for n in names if n in fv.DASHBOARD}
            rec["other"] = {"labels": {n: labels[n] for n in names if n in labels},
                            "decision": {n: res["decision"][n] for n in names if n in res["decision"]},
                            "var1_lower": {n: [round(d["var"]["lower"]["0.01"]["rate"], 4), round(d["var"]["lower"]["0.01"]["kupiec_p"], 4),
                                               round(d["var"]["lower"]["0.01"]["p_ind"], 4)] for n, d in dash.items()},
                            "es1_ratio_ci_z2p": {n: [round(d["es_lower"]["0.01"]["ratio"], 3), d["es_lower"]["0.01"]["ci"],
                                                     round(d["es_lower"]["0.01"]["z2_p"], 4)] for n, d in dash.items()},
                            "var_family_holm": [r for r in vfam if fv.FAMILY[r["instrument"]] == fam],
                            "persistence_range": {k: v["range"] for k, v in stab.items() if fv.FAMILY.get(k.rsplit("_", 1)[0]) == fam},
                            "output": "research/foundation/volatility/output_v1_1/metrics_v1_1.json"}
        print(fam, log_trial(rec))


def smoke():
    diag, stab = extras(fv.OUT, ["BTC"])
    v = diag["BTC"]["EWMA94"]["validation"]
    print(json.dumps({"n": v["n"], "var_lower": v["var"]["lower"], "es": v["es_lower"], "regimes": v["by_regime"],
                      "understates": v["understates_extremes"], "stab": stab["BTC_GJR-N"]["range"]}, indent=1, default=str))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-log", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    if a.smoke:
        smoke()
    else:
        try:
            res, v11 = main(log=not a.no_log)
            for n, lab in v11["labels"].items():
                print(n, lab)
        except Exception:
            if not a.no_log:
                log_families(None, None, None, None, None, "failed", traceback.format_exc()[-2000:])
            raise
