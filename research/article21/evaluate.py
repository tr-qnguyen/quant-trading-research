"""Article 21 evaluation (design.md v2 sections 5-8): scores, paired tests, adoption rule, stress table, trials.

Run once, after `python -m research.article21.run` has finished every checkpoint:
    python -m research.article21.evaluate   -> output/result.json; 5 trials logged on the first evaluation only.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import trials
from lab.data.store import PROCESSED
from lab.live import state
from lab.validation.evaluate import holm
from research.article21 import run as rn
from research.article21 import tails as tl

STRATEGY, VERSION = "a21_tail_risk", "2.0"
CHALLENGERS = ("M1_L3", "M2", "M3")
DECISION = ("24h", "72h", "120h")
PATH_ONLY = ("M0", "M1_L3", "M1_L1", "M1_L5", "M2")
N_BOOT = 5000
NI_CENTRE, NI_4H, NI_RISK = 0.02, 0.03, 0.02
MIN_ORIGINS = 100       # fewer common origins at a horizon = not evaluable (design section 7: stop and report)


def block_len(h):
    """2 x (horizon in twice-daily origins) + 2: 4h 4, 24h 6, 72h 14, 120h 22."""
    return 2 * math.ceil(rn.H[h] / 4 / 12) + 2


def load_rows(tag, model, ckpt=None):
    rows = {}
    for f in sorted(((ckpt or rn.CKPT) / tag / model).glob("*.json")):
        rows.update(json.loads(f.read_text(encoding="utf-8"))["rows"])
    return rows


def frame(rows, truth, h):
    """One row per origin: forecasts of `rows` at horizon h joined with the realised values from `truth`."""
    keys = sorted(k for k in set(rows) & set(truth) if h in rows[k]["f"])
    f = pd.DataFrame([rows[k]["f"][h] for k in keys], index=pd.DatetimeIndex(keys))
    y = pd.DataFrame([truth[k]["y"][h] for k in keys], index=f.index)
    return f.join(y)


def scores(d, path_model):
    s = {"IS98": tl.interval_score(d.q01, d.q99, d.R, 0.98), "IS80": tl.interval_score(d.q10, d.q90, d.R, 0.80),
         "MAE": tl.pinball(d.mae_q01, d.MAE, 0.01)}
    if path_model:
        for k in rn.STOPS:
            s[f"B_m{k}"] = tl.brier(d[f"p_m{k}"], d[f"touch_m{k}"])
        s["B_pm1"] = tl.brier(d.p_pm1, d.touch_pm1)
    return pd.DataFrame(s, index=d.index)


def calibration(d, h):
    b = block_len(h)
    lo = tl.rate_ci((d.R < d.q01).to_numpy(), b, N_BOOT)
    hi = tl.rate_ci((d.R > d.q99).to_numpy(), b, N_BOOT)
    mae = tl.rate_ci((d.MAE < d.mae_q01).to_numpy(), b, N_BOOT)
    n = len(d)
    out = {"origins": n, "lower_1pct": lo, "upper_1pct": hi, "mae_1pct": mae,
           "cover98": float(((d.R >= d.q01) & (d.R <= d.q99)).mean()),
           "cover80": float(((d.R >= d.q10) & (d.R <= d.q90)).mean()),
           "kupiec_lower_p_info_only": state.kupiec(int((d.R < d.q01).sum()), n)}
    if "p_pm1" in d:
        out["touch_pm1"] = {"pred": float(d.p_pm1.mean()), "obs": float(d.touch_pm1.mean())}
        for k in rn.STOPS:
            out[f"touch_m{k}"] = {"pred": float(d[f"p_m{k}"].mean()), "obs": float(d[f"touch_m{k}"].mean())}
    return out


def compare(tag, model, truth, m0_rows, ckpt=None):
    """Per horizon: paired tests of every score (challenger vs M0) on common origins, both block lengths."""
    rows = load_rows(tag, model, ckpt)
    out = {}
    for h in rn.H:
        dc, d0 = frame(rows, truth, h), frame(m0_rows, truth, h)
        common = dc.index.intersection(d0.index)
        dc, d0 = dc.loc[common], d0.loc[common]
        if len(common) < MIN_ORIGINS:
            out[h] = {"origins": len(common), "not_evaluable": True}
            continue
        sc, s0 = scores(dc, model in PATH_ONLY), scores(d0, True)
        b = block_len(h)
        tests = {k: tl.paired_test(sc[k], s0[k], b, N_BOOT, seed=21) for k in sc}
        tests["IS98_2b"] = tl.paired_test(sc.IS98, s0.IS98, 2 * b, N_BOOT, seed=22)
        out[h] = {"origins": len(common), "mean": {k: float(sc[k].mean()) for k in sc},
                  "mean_M0": {k: float(s0[k].mean()) for k in sc}, "tests": tests, "calibration": calibration(dc, h)}
    return out


def decide(cmp):
    """Adoption rule (design section 7) on the `compare` output of each model. Pure: tested on hand-built input."""
    pv = {}
    for m in CHALLENGERS:
        for h in DECISION:
            ok = not cmp[m][h].get("not_evaluable")     # an untestable cell keeps its place in Holm with p = 1
            pv[(m, h, "b")] = cmp[m][h]["tests"]["IS98"]["p_better"] if ok else 1.0
            pv[(m, h, "2b")] = cmp[m][h]["tests"]["IS98_2b"]["p_better"] if ok else 1.0
    keys_b = [k for k in pv if k[2] == "b"]
    keys_2b = [k for k in pv if k[2] == "2b"]
    adj = {**dict(zip(keys_b, holm([pv[k] for k in keys_b]))), **dict(zip(keys_2b, holm([pv[k] for k in keys_2b])))}
    verdict = {}
    for m in CHALLENGERS:
        c = cmp[m]
        if any(c[h].get("not_evaluable") for h in ("4h",) + DECISION):
            verdict[m] = {"not_evaluable": [h for h in c if c[h].get("not_evaluable")], "passes": False}
            continue
        wins = [h for h in DECISION if adj[(m, h, "b")] < 0.05 and adj[(m, h, "2b")] < 0.05]
        r = {"1_wins_IS98": wins,
             "2_centre_ok": all(c[h]["tests"]["IS80"]["rel_ci95"][1] < NI_CENTRE for h in DECISION),
             "3_guardrail_4h_ok": c["4h"]["tests"]["IS98"]["rel_ci95"][1] < NI_4H,
             "5_stop_risk_ok": all(t["rel_ci95"][1] < NI_RISK for h in DECISION
                                   for k, t in c[h]["tests"].items() if k == "MAE" or k.startswith("B_")),
             "6_calibration_ok": sum(c[h]["calibration"]["lower_1pct"][1][0] <= 0.01 <= c[h]["calibration"]["lower_1pct"][1][1]
                                     and c[h]["calibration"]["upper_1pct"][1][0] <= 0.01 <= c[h]["calibration"]["upper_1pct"][1][1]
                                     for h in DECISION) >= 2}
        if m == "M1_L3":
            r["4_block_length_robust"] = all(cmp[s][h]["tests"]["IS98"]["diff"] < 0 and cmp[s][h]["tests"]["IS98"]["p_better"] < 0.10
                                             for s in ("M1_L1", "M1_L5") for h in wins) if wins else False
        r["holm_p"] = {h: [float(adj[(m, h, "b")]), float(adj[(m, h, "2b")])] for h in DECISION}
        r["passes"] = len(wins) >= 2 and all(v for k, v in r.items() if k[0] in "23456")
        verdict[m] = r
    passing = [m for m in CHALLENGERS if verdict[m]["passes"]]
    best = min(passing, key=lambda m: np.mean([cmp[m][h]["mean"]["IS98"] for h in DECISION])) if passing else None
    return verdict, best


def withheld_by_2022(cmp22, model):
    """True if the 2022 sub-sample has the challenger significantly WORSE on IS98 at a decision horizon."""
    return any(1 - cmp22[model][h]["tests"]["IS98"]["p_better"] < 0.05 for h in DECISION
               if not cmp22[model][h].get("not_evaluable"))


def stress(truth_by_tag):
    out = {}
    for tag, truth in truth_by_tag.items():
        out[tag] = {}
        for model in ("M0", "M1_L3", "M2", "M3"):
            rows = load_rows(tag, model)
            per = {}
            for h in rn.H:
                d = frame(rows, truth, h)
                if d.empty:
                    per[h] = "undefined"
                    continue
                per[h] = {"origins": len(d), "below_q01": int((d.R < d.q01).sum()), "above_q99": int((d.R > d.q99).sum()),
                          "mae_below_q01": int((d.MAE < d.mae_q01).sum()),
                          "worst_R_over_q01": float((d.R / d.q01).max()), "worst_MAE_over_q01": float((d.MAE / d.mae_q01).max())}
            out[tag][model] = per
    return out


def main():
    res_path = rn.OUT / "result.json"
    first_time = not res_path.exists()
    stamp_files = [rn.HERE / "design.md", PROCESSED / "BTCUSDT_last_15m.parquet"]
    truth = {t: load_rows(t, "M0") for t in ("eval", "sub2022")}
    models = ("M1_L3", "M1_L1", "M1_L5", "M2", "M3")
    cmp = {m: compare("eval", m, truth["eval"], truth["eval"]) for m in models}
    cmp22 = {m: compare("sub2022", m, truth["sub2022"], truth["sub2022"]) for m in CHALLENGERS}
    verdict, best = decide(cmp)
    if best and withheld_by_2022(cmp22, best):
        verdict["withheld"] = f"{best} significantly worse in the 2022 sub-sample"
        best = None
    m0 = {h: calibration(frame(truth["eval"], truth["eval"], h), h) for h in rn.H}
    st = stress({t: load_rows(t, "M0") for t in (f"stress_{k}" for k in rn.STRESS)})
    res = {"design_sha256": trials.data_hash([rn.HERE / "design.md"]), "adopted": best, "verdict": verdict,
           "M0_calibration": m0, "eval": cmp, "sub2022": cmp22, "stress": st}
    rn.OUT.mkdir(parents=True, exist_ok=True)
    res_path.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    if first_time:
        origins = sorted(truth["eval"])
        for m in models:
            v = verdict.get(m, {})
            trials.log_trial({"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                              "data_start": origins[0][:10], "data_end": "2025-12-02",
                              "data_hash": trials.data_hash(stamp_files), "costs": {},
                              "params": {"model": m, "role": "decision" if m in CHALLENGERS else "sensitivity",
                                         "paths": rn.N_PATHS, "seed": rn.SEED, "horizons": list(rn.H),
                                         "walk_forward": "monthly refit, data before origin", "period": "evaluation"},
                              "other": {"rules": v, "adopted": best,
                                        "IS98_rel": {h: cmp[m][h]["tests"]["IS98"]["rel"] for h in rn.H}}})
    print(json.dumps({"adopted": best, "verdict": verdict}, indent=1, default=float))


if __name__ == "__main__":
    main()
