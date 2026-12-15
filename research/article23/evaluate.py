"""Article 23 evaluation (design.md section 4): M3c vs M0 under article 21's adoption rule, with a replication year.

Run once after research.article23.run:  python -m research.article23.evaluate  -> output/result.json, trials (first time).
"""
import json

import numpy as np

from lab.backtest import trials
from lab.data.store import PROCESSED
from lab.validation.evaluate import holm
from research.article21 import evaluate as ev
from research.article21 import run as rn
from research.article22 import run as r22
from research.article23 import run as r23

STRATEGY, VERSION = "a23_evt_corrected", "1.0"
DECISION = ("24h", "72h", "120h")


def decide(c, c_rep):
    """Article 21 rules 1, 2, 3, 5 (MAE), 6 for one challenger, Holm over 3, plus the replication veto. Pure."""
    if any(c[h].get("not_evaluable") for h in ("4h",) + DECISION):
        return {"passes": False, "not_evaluable": [h for h in c if c[h].get("not_evaluable")]}
    adj_b = dict(zip(DECISION, holm([c[h]["tests"]["IS98"]["p_better"] for h in DECISION])))
    adj_2b = dict(zip(DECISION, holm([c[h]["tests"]["IS98_2b"]["p_better"] for h in DECISION])))
    wins = [h for h in DECISION if adj_b[h] < 0.05 and adj_2b[h] < 0.05]
    cal = lambda h, side: c[h]["calibration"][side][1][0] <= 0.01 <= c[h]["calibration"][side][1][1]
    r = {"1_wins_IS98": wins, "holm_p": {h: [adj_b[h], adj_2b[h]] for h in DECISION},
         "2_centre_ok": all(c[h]["tests"]["IS80"]["rel_ci95"][1] < ev.NI_CENTRE for h in DECISION),
         "3_guardrail_4h_ok": c["4h"]["tests"]["IS98"]["rel_ci95"][1] < ev.NI_4H,
         "5_mae_ok": all(c[h]["tests"]["MAE"]["rel_ci95"][1] < ev.NI_RISK for h in DECISION),
         "6_calibration_ok": sum(cal(h, "lower_1pct") and cal(h, "upper_1pct") for h in DECISION) >= 2,
         "replication_worse": [h for h in DECISION if not c_rep[h].get("not_evaluable")
                               and 1 - c_rep[h]["tests"]["IS98"]["p_better"] < 0.05]}
    r["passes"] = (len(wins) >= 2 and all(r[k] for k in ("2_centre_ok", "3_guardrail_4h_ok", "5_mae_ok", "6_calibration_ok"))
                   and not r["replication_worse"])
    return r


def fit_summary(tag):
    """Per horizon and side: range of clusters, exceedances and xi over the monthly refits (from the checkpoints)."""
    out = {}
    for f in sorted((r23.CKPT / tag / r23.MODEL).glob("*.json")):
        for h, ft in json.loads(f.read_text(encoding="utf-8"))["fits"].items():
            if ft is None:
                continue
            for side, x in ft["fit"].items():
                out.setdefault(h, {}).setdefault(side, []).append((x["clusters"], x["exceedances"], x["xi"]))
    return {h: {s: {"refits": len(v), "clusters": [min(a[0] for a in v), max(a[0] for a in v)],
                    "xi": [float(np.min([a[2] for a in v])), float(np.max([a[2] for a in v]))]} for s, v in sides.items()}
            for h, sides in out.items()}


def main():
    res_path = r23.OUT / "result.json"
    first_time = not res_path.exists()
    truth21 = ev.load_rows("eval", "M0")
    truth22 = ev.load_rows("oos", "M0", r22.CKPT)
    c = ev.compare("eval", r23.MODEL, truth21, truth21, ckpt=r23.CKPT)
    c_rep = ev.compare("oos", r23.MODEL, truth22, truth22, ckpt=r23.CKPT)
    verdict = decide(c, c_rep)
    m0_cal = {h: ev.calibration(ev.frame(truth22, truth22, h), h) for h in rn.H}
    res = {"design_sha256": trials.data_hash([r23.HERE / "design.md"]), "adopted": r23.MODEL if verdict["passes"] else None,
           "verdict": verdict, "primary": c, "replication": c_rep, "M0_replication_calibration": m0_cal,
           "fits": {"eval": fit_summary("eval"), "oos": fit_summary("oos")}}
    res_path.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    if first_time:
        dh = trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet"])
        for tag, cmp, start, end in (("primary", c, sorted(truth21)[0][:10], "2025-12-02"),
                                     ("replication", c_rep, sorted(truth22)[0][:10], str(r22.LAST_BAR.date()))):
            trials.log_trial({"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                              "data_start": start, "data_end": end, "data_hash": dh, "costs": {},
                              "params": {"model": r23.MODEL, "sample": tag, "u_q": 0.90, "min_clusters": 30,
                                         "gpd_on": "all excesses", "theta_in_quantile": False},
                              "other": {"verdict": verdict if tag == "primary" else None,
                                        "IS98_rel": {h: cmp[h]["tests"]["IS98"]["rel"] for h in rn.H
                                                     if not cmp[h].get("not_evaluable")}}})
    print(json.dumps({"adopted": res["adopted"], "verdict": verdict}, indent=1, default=float))


if __name__ == "__main__":
    main()
