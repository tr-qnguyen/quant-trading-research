"""Volatility benchmark v3 (design declared in research/asset_data_model_review.md G.v3 before any result).

v2 forecasts (RW30, EWMA94, EWMA-opt, GARCH-N, GARCH-t, GJR-N, HAR-RV for BTC) are read unchanged from output/v2;
GJR-t and EGARCH-N are added with the same data, min_days and monthly expanding refit. Same loss, DM/Holm and
decision rule as article 15. Extra columns: MAE, 95 % CI of the loss gain vs EWMA94, DM status, gain by volatility
tercile. If v3 picks another model than v2, the dashboard is not changed (selection-bias rule, G.v3).

Outputs research/article15/output/v3/; trials: one row per asset x new model (a15_vol_benchmark_v3 0.3.0).
Run: python -m research.article15.benchmark_v3   (about 30 min, one process per asset and new model)
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from lab.backtest.trials import log_trial
from lab.signals import volatility as vol
from research.article15 import log_trials as lt
from research.article15 import run
from research.article15.rerun_v2 import boundary_flags

VERSION = "0.3.0"
OUT = run.OUT / "v3"
V2 = run.OUT / "v2"
NEW = ("GJR-t", "EGARCH-N")


def egarch_flags(p):
    b = vol.EGARCH_BOUNDS
    return pd.DataFrame({f"{k} at bound": (p[k] <= b[k][0] + 1e-9) | (p[k] >= b[k][1] - 1e-9) for k in b})


def new_forecast(job):
    asset, model = job
    df = run.series(asset)
    rs = pd.Series(df.r.to_numpy(), index=df.index)
    md = run.ASSETS[asset]["min_days"]
    if model == "GJR-t":
        return asset, model, *vol.garch_family_forecast(rs, asym=True, dist="t", min_days=md)
    return asset, model, *vol.egarch_forecast(rs, min_days=md)


def extra(df, f, period, models):
    """Columns added in v3, on exactly the evaluation days of run.evaluate."""
    m = run.in_period(df.index, period) & f[models].notna().all(axis=1).to_numpy() & df.x.notna().to_numpy()
    e, fx = df[m], f[m]
    x = e.x.to_numpy()
    L = {k: run.loss(x, fx[k].to_numpy()) for k in models}
    rw = fx[run.BENCH].to_numpy()
    q1, q2 = np.quantile(rw, [1 / 3, 2 / 3])          # reporting split only; RW30 at t is known before day t
    terc = {"low": rw < q1, "mid": (rw >= q1) & (rw < q2), "high": rw >= q2}
    rows = {}
    for k in models:
        h = fx[k].to_numpy()
        gain = L[run.INCUMBENT] - L[k]
        row = {"MAE var x1e4": float(np.abs(x - h).mean() * 1e4)}
        if k != run.INCUMBENT:
            mean, stat, _ = vol.diebold_mariano(L[run.INCUMBENT], L[k], run.DM_LAGS)
            se = mean / stat if np.isfinite(stat) and stat != 0 else np.nan
            row.update({"DM status vs EWMA94": vol.dm_status(L[run.INCUMBENT], L[k]),
                        "gain vs EWMA94 CI95 low": mean - 1.96 * se, "gain vs EWMA94 CI95 high": mean + 1.96 * se})
        for name, mask in terc.items():
            row[f"gain vs EWMA94 {name}-vol tercile"] = float(gain[mask].mean())
        rows[k] = row
    return pd.DataFrame(rows).T


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sha = json.loads((run.OUT / "data_audit.json").read_text(encoding="utf-8"))["sha256"]
    v2sum = json.loads((V2 / "summary.json").read_text(encoding="utf-8"))
    jobs = [(a, m) for a in run.ASSETS for m in NEW]
    with ProcessPoolExecutor(max_workers=len(jobs)) as ex:
        done = {(a, m): (f, p) for a, m, f, p in ex.map(new_forecast, jobs)}
    summary, ids = {}, []
    for asset, cfg in run.ASSETS.items():
        df = run.series(asset)
        df.attrs["truth"] = "RV" if asset == "BTC" else "r2"
        old = pd.read_csv(V2 / f"forecasts_{asset}.csv", index_col=0, parse_dates=True)
        assert (old.index == df.index).all() and np.allclose(old.r, df.r) and np.allclose(old.x, df.x, equal_nan=True)
        f = old.drop(columns=["r", "x"])
        for m in NEW:
            f[m] = done[asset, m][0].to_numpy()
        models = list(f.columns)
        val = run.evaluate(df, f, cfg["val"], models).join(extra(df, f, cfg["val"], models))
        test = run.evaluate(df, f, run.TEST, models).join(extra(df, f, run.TEST, models))
        choice, reason = run.decide(val, test)
        f.assign(r=df.r, x=df.x).to_csv(OUT / f"forecasts_{asset}.csv")
        val.to_csv(OUT / f"validation_{asset}.csv")
        test.to_csv(OUT / f"test_{asset}.csv")
        pg = done[asset, "GJR-t"][1]
        pe = done[asset, "EGARCH-N"][1]
        pd.concat({"GJR-t": pg.join(boundary_flags(pg)), "EGARCH-N": pe.join(egarch_flags(pe))},
                  names=["model", "refit day"]).to_csv(OUT / f"params_full_{asset}.csv")
        changed = choice != v2sum[asset]["choice"]
        summary[asset] = {"obs": len(df), "eval days": int(val["days"].iloc[0]), "choice": choice, "reason": reason,
                          "v2 choice": v2sum[asset]["choice"],
                          "dashboard": "PENDING OWNER APPROVAL (selection-bias rule G.v3)" if changed else "unchanged",
                          "refits": {"GJR-t": len(pg), "EGARCH-N": len(pe)},
                          "boundary refits": {"GJR-t": int(boundary_flags(pg).any(axis=1).sum()),
                                              "EGARCH-N": int(egarch_flags(pe).any(axis=1).sum())}}
        print(f"## {asset} v3 -> {choice}: {reason} (v2: {v2sum[asset]['choice']})", flush=True)
        for model in NEW:
            p = {"asset": asset, "model": model, "data": lt.DATA[asset], "train": cfg["train"], "validation": cfg["val"],
                 "test (opened holdout)": run.TEST, "refit": "monthly, expanding window", "min_days": cfg["min_days"],
                 "truth": "15m realized variance" if asset == "BTC" else "squared daily log return",
                 "estimator": vol.ESTIMATOR_VERSION if model == "GJR-t" else "egarch grid+pattern (fit_egarch)",
                 "models in Holm family": models}
            ids.append(log_trial({
                "strategy": "a15_vol_benchmark_v3", "strategy_version": VERSION, "status": "ok", "timeframe": "1d",
                "data_start": str(df.index[0].date()), "data_end": str(df.index[-1].date()),
                "data_hash": "+".join(sha[k][:16] for k in lt.HASH[asset]), "params": p,
                "costs": "n/a: forecast evaluation, no trading",
                "other": {"validation": {m: val.loc[model, m] for m in lt.METRICS if m in val},
                          "test": {m: test.loc[model, m] for m in lt.METRICS if m in test},
                          "decision": f"{choice}: {reason}"}}))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print("logged", ids[0], "->", ids[-1])


if __name__ == "__main__":
    main()
