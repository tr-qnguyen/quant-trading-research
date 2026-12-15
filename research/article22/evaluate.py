"""Article 22 evaluation (design.md sections 4-8): touch Brier tests M1 vs M0, adoption rule, board error report.

Run once after research.article22.run:  python -m research.article22.evaluate  -> output/result.json, trials (first time).
"""
import json

from lab.backtest import trials
from lab.data.store import PROCESSED
from lab.validation.evaluate import holm
from research.article21 import evaluate as ev
from research.article21 import run as rn
from research.article21 import tails as tl
from research.article22 import run as r22

STRATEGY, VERSION = "a22_touch_m1_vs_m0", "1.0"
DECISION = ("24h", "72h", "120h")
CHALLENGER, SENSITIVITY = "M1_L3", ("M1_L1", "M1_L5")
NI_STOPS, NI_IS98 = 0.02, 0.03


def compare(model, truth, ckpt, tag="oos", m0_tag=None):
    """Per horizon: every score of `model` vs M0 on common origins (paired block bootstrap), B_pm1 also at 2b."""
    rows, m0 = ev.load_rows(tag, model, ckpt), ev.load_rows(m0_tag or tag, "M0", ckpt)
    out = {}
    for h in rn.H:
        dc, d0 = ev.frame(rows, truth, h), ev.frame(m0, truth, h)
        common = dc.index.intersection(d0.index)
        if len(common) < ev.MIN_ORIGINS:
            out[h] = {"origins": len(common), "not_evaluable": True}
            continue
        dc, d0 = dc.loc[common], d0.loc[common]
        sc, s0, b = ev.scores(dc, True), ev.scores(d0, True), ev.block_len(h)
        tests = {k: tl.paired_test(sc[k], s0[k], b, ev.N_BOOT, seed=22) for k in sc}
        tests["B_pm1_2b"] = tl.paired_test(sc.B_pm1, s0.B_pm1, 2 * b, ev.N_BOOT, seed=23)
        out[h] = {"origins": len(common), "mean": {k: float(sc[k].mean()) for k in sc},
                  "mean_M0": {k: float(s0[k].mean()) for k in sc}, "tests": tests,
                  "calibration": ev.calibration(dc, h), "calibration_M0": ev.calibration(d0, h)}
    return out


def decide(cmp):
    """Adoption rule, design section 6. `cmp` maps model -> compare() output. Pure."""
    c = cmp[CHALLENGER]
    if any(c[h].get("not_evaluable") for h in DECISION):
        return {"passes": False, "not_evaluable": [h for h in DECISION if c[h].get("not_evaluable")]}
    adj_b = dict(zip(DECISION, holm([c[h]["tests"]["B_pm1"]["p_better"] for h in DECISION])))
    adj_2b = dict(zip(DECISION, holm([c[h]["tests"]["B_pm1_2b"]["p_better"] for h in DECISION])))
    wins = [h for h in DECISION if adj_b[h] < 0.05 and adj_2b[h] < 0.05]
    r = {"1_wins_touch_pm1": wins, "holm_p": {h: [adj_b[h], adj_2b[h]] for h in DECISION},
         "2_stops_ok": all(c[h]["tests"][f"B_m{k}"]["rel_ci95"][1] < NI_STOPS for h in DECISION for k in rn.STOPS),
         "3_tails_ok": all(c[h]["tests"]["IS98"]["rel_ci95"][1] < NI_IS98 for h in DECISION),
         "4_block_length_robust": bool(wins) and all(
             cmp[s][h]["tests"]["B_pm1"]["diff"] < 0 and cmp[s][h]["tests"]["B_pm1"]["p_better"] < 0.10
             for s in SENSITIVITY for h in wins)}
    r["passes"] = len(wins) >= 2 and r["2_stops_ok"] and r["3_tails_ok"] and r["4_block_length_robust"]
    return r


def error_report(truth, rows_by_model):
    """Board error vs reality: calibration of each model at each horizon (descriptive)."""
    return {m: {h: ev.calibration(ev.frame(rows, truth, h), h) for h in rn.H} for m, rows in rows_by_model.items()}


def main():
    res_path = r22.OUT / "result.json"
    first_time = not res_path.exists()
    truth = ev.load_rows("oos", "M0", r22.CKPT)
    cmp = {m: compare(m, truth, r22.CKPT) for m in (CHALLENGER,) + SENSITIVITY}
    verdict = decide(cmp)
    truth21 = ev.load_rows("eval", "M0")
    report = {"test_2025_12_to_2026_11": error_report(truth, {m: ev.load_rows("oos", m, r22.CKPT) for m in ("M0", "M1_L3")}),
              "article21_2023_02_to_2025_11": error_report(truth21, {m: ev.load_rows("eval", m) for m in ("M0", "M1_L3")})}
    origins = sorted(truth)
    res = {"design_sha256": trials.data_hash([r22.HERE / "design.md"]), "origins": len(origins),
           "first_origin": origins[0], "last_origin": origins[-1], "adopted": CHALLENGER if verdict["passes"] else None,
           "verdict": verdict, "compare": cmp, "error_report": report}
    res_path.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    if first_time:
        base = {"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                "data_start": origins[0][:10], "data_end": str(r22.LAST_BAR.date()),
                "data_hash": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet"]), "costs": {}}
        for m in (CHALLENGER,) + SENSITIVITY:
            trials.log_trial({**base, "params": {"model": m, "role": "decision" if m == CHALLENGER else "sensitivity",
                                                 "paths": rn.N_PATHS, "seed": r22.SEED, "score": "touch_pm1_brier",
                                                 "period": "opened year 2025-12-03..2026-12-02 (not clean)"},
                              "other": {"verdict": verdict if m == CHALLENGER else None,
                                        "B_pm1_rel": {h: cmp[m][h]["tests"]["B_pm1"]["rel"] for h in rn.H
                                                      if not cmp[m][h].get("not_evaluable")}}})
        trials.log_trial({**base, "params": {"model": "M0", "role": "board error report", "seed": r22.SEED},
                          "other": {"calibration": report["test_2025_12_to_2026_11"]["M0"]}})
    print(json.dumps({"adopted": res["adopted"], "verdict": verdict}, indent=1, default=float))


if __name__ == "__main__":
    main()
