"""Article 15 re-run with the corrected GARCH-family estimator "grid+pattern-v2" (research/asset_data_model_review.md
F.3, G). Same data, periods, models, loss, DM/Holm and declared decision rule (E.0) as the 2026-12-07 run; only the
fitting procedure of GARCH-N, GARCH-t and GJR-N changes (the grid could stop short of the likelihood maximum).
Declared before running: the dashboard follows whatever the declared rule decides on v2; v1 results stay on file
(research/article15/output/*.csv) and in trials.csv.

Outputs: research/article15/output/v2/ (forecasts_, validation_, test_, params_, params_full_<asset>.csv, summary.json,
v1_vs_v2.csv). Trials: one row per (asset, model), strategy a15_vol_forecast, version 0.2.0.
Run: python -m research.article15.rerun_v2   (about 40 min)
"""
import json

import numpy as np
import pandas as pd

from lab.backtest.trials import log_trial
from lab.signals import volatility as vol
from research.article15 import log_trials as lt
from research.article15 import run

VERSION = "0.2.0"
OUT = run.OUT / "v2"


def boundary_flags(p):
    """Per refit: which constraint is active (the estimate lies on it)."""
    pers = p.alpha + p.beta + p.gamma / 2
    return pd.DataFrame({"alpha=0": p.alpha <= 1e-12, "alpha=0.3": p.alpha >= 0.3 - 1e-12, "beta=0.5": p.beta <= 0.5 + 1e-12,
                         "gamma=0.3": p.gamma >= 0.3 - 1e-12, "persistence>=0.997": pers >= 0.997,
                         "nu at grid end": p.nu.isin([4.0, 60.0])})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary, rows, ids = {}, [], []
    sha = json.loads((run.OUT / "data_audit.json").read_text(encoding="utf-8"))["sha256"]
    for asset, cfg in run.ASSETS.items():
        df = run.series(asset)
        df.attrs["truth"] = "RV" if asset == "BTC" else "r2"
        f, params, runtime, lam, scores = run.forecasts(asset, df, vol.ESTIMATOR_VERSION)
        models = list(f.columns)
        val, test = run.evaluate(df, f, cfg["val"], models), run.evaluate(df, f, run.TEST, models)
        val["runtime s"] = pd.Series(runtime)
        choice, reason = run.decide(val, test)
        f.assign(r=df.r, x=df.x).to_csv(OUT / f"forecasts_{asset}.csv")
        val.to_csv(OUT / f"validation_{asset}.csv")
        test.to_csv(OUT / f"test_{asset}.csv")
        run.param_summary(params).to_csv(OUT / f"params_{asset}.csv")
        full = pd.concat({m: p.join(boundary_flags(p)) for m, p in params.items()}, names=["model", "refit day"])
        full.to_csv(OUT / f"params_full_{asset}.csv")
        v1 = pd.read_csv(run.OUT / f"validation_{asset}.csv", index_col=0)
        v1_sum = json.loads((run.OUT / "summary.json").read_text(encoding="utf-8"))[asset]
        for m in models:
            rows.append({"asset": asset, "model": m, "QLIKE v1": float(v1.loc[m, "QLIKE (x>0)"]),
                         "QLIKE v2": float(val.loc[m, "QLIKE (x>0)"]),
                         "gain vs EWMA94 v1": float(v1.loc[m, "gain vs EWMA94"]), "gain vs EWMA94 v2": float(val.loc[m, "gain vs EWMA94"]),
                         "Holm p vs EWMA94 v1": v1.loc[m].get("Holm p vs EWMA94"), "Holm p vs EWMA94 v2": val.loc[m].get("Holm p vs EWMA94"),
                         "refits": len(params[m]) if m in params else 0,
                         "boundary refits v2": int(boundary_flags(params[m]).any(axis=1).sum()) if m in params else 0})
        summary[asset] = {"obs": len(df), "first": str(df.index[0].date()), "last": str(df.index[-1].date()),
                          "estimator": vol.ESTIMATOR_VERSION, "lambda_opt": lam, "choice": choice, "reason": reason,
                          "v1 choice": v1_sum["choice"], "fit failures": 0}
        print(f"## {asset} v2 -> {choice}: {reason} (v1: {v1_sum['choice']})", flush=True)
        for model in val.index:
            p = {"asset": asset, "model": model, "data": lt.DATA[asset], "train": cfg["train"], "validation": cfg["val"],
                 "test (opened holdout)": run.TEST, "refit": "monthly, expanding window", "min_days": cfg["min_days"],
                 "truth": "15m realized variance" if asset == "BTC" else "squared daily log return",
                 "estimator": vol.ESTIMATOR_VERSION if model in params else "n/a (no fitted parameters)"}
            ids.append(log_trial({
                "strategy": "a15_vol_forecast", "strategy_version": VERSION, "status": "ok", "timeframe": "1d",
                "data_start": summary[asset]["first"], "data_end": summary[asset]["last"],
                "data_hash": "+".join(sha[k][:16] for k in lt.HASH[asset]), "params": p,
                "costs": "n/a: forecast evaluation, no trading",
                "other": {"validation": {m: val.loc[model, m] for m in lt.METRICS if m in val},
                          "test": {m: test.loc[model, m] for m in lt.METRICS if m in test},
                          "decision": f"{choice}: {reason}"}}))
    pd.DataFrame(rows).to_csv(OUT / "v1_vs_v2.csv", index=False)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print("logged", ids[0], "->", ids[-1])


if __name__ == "__main__":
    main()
