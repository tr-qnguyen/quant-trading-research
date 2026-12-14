"""NQ volatility-model sensitivity to the 2001-2005 ^NDX data question (research/asset_data_model_review.md section L).

Scenarios (everything else identical to article 15, design E.0: models, refits, loss, DM/Holm, decision rule):
  A  Yahoo ^NDX (data/processed/NDX_1d), as used in article 15.
  B  history starts 2006-01-03: 1999-2005 removed (no return is built across the hole). Train (lambda) 2006-2009;
     GARCH-family first fit after 750 returns (late 2008). Validation unchanged.
  C  official Nasdaq closes (indexes.nasdaqomx.com /Index/HistoryData, raw data/raw/nasdaq/) for 1999-2012 on the
     Yahoo trading dates, Yahoo after 2012.
The test year is the OPENED holdout: reported only because the declared rule needs its sign; nothing is chosen on it.
Run: python -m research.article15.ndx_sensitivity   (about 5 min; appends one trials.csv row per scenario and model)
Version 0.1.0 = estimator grid-v1 (outputs research/article15/output/sens_NQ_*); 0.2.0 = grid+pattern-v2
(outputs research/article15/output/v2/sens_NQ_*). Older outputs are never overwritten.
"""
import glob
import json

import numpy as np
import pandas as pd

from lab.backtest.trials import log_trial
from lab.data.store import load
from lab.signals import volatility as vol
from research.article15 import run

VERSION = "0.2.0"
OUT = run.OUT / "v2"
NASDAQ_RAW = "data/raw/nasdaq/NDX_HistoryData_1999-2012_*.json"


def nasdaq_closes():
    path = sorted(glob.glob(NASDAQ_RAW))[-1]
    o = json.loads(json.load(open(path, encoding="utf-8"))["result"])
    rows = [(r["TradeDate"][:10], r["Value"]) for c in o["chunks"] if c["http_status"] == 200
            for r in json.loads(c["body"])["aaData"]]
    s = pd.Series(dict(rows), dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index(), path


def scenario(name):
    """(df as run.series, train period, notes). df: index = NY trading date, r = log return, x = r2 = r**2."""
    a = run.series("NQ")
    if name == "A":
        return a, run.ASSETS["NQ"]["train"], "Yahoo ^NDX"
    if name == "B":
        b = a[a.index >= "2006-01-04"]                 # first return inside 2006 (2006-01-03 close -> 01-04)
        return b, ("2006-01-01", "2009-12-31"), "1999-2005 removed"
    yahoo = load("NDX_1d", include_holdout=True).close.dropna()
    yahoo.index = yahoo.index.tz_convert(run.NY).tz_localize(None).normalize()
    nq, path = nasdaq_closes()
    closes = yahoo.copy()
    on = closes.index[(closes.index <= "2012-12-31") & closes.index.isin(nq.index)]
    closes.loc[on] = nq.loc[on].to_numpy()
    r = np.log(closes).diff().dropna()
    c = pd.DataFrame({"r": r, "x": r ** 2, "r2": r ** 2})
    c = c[c.index <= run.LAST_DAY]
    n_changed = int((np.abs(yahoo.loc[on] / nq.loc[on] - 1) > 5e-4).sum())
    return c, run.ASSETS["NQ"]["train"], f"Nasdaq official 1999-2012 ({len(on)} dates, {n_changed} differ > 5 bp), {path}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary, ids = {}, []
    for name in "ABC":
        df, train, note = scenario(name)
        df.attrs["truth"] = "r2"
        run.ASSETS[f"NQ-{name}"] = dict(run.ASSETS["NQ"], train=train)
        f, params, runtime, lam, _ = run.forecasts(f"NQ-{name}", df, vol.ESTIMATOR_VERSION)
        models = list(f.columns)
        val = run.evaluate(df, f, run.ASSETS["NQ"]["val"], models)
        test = run.evaluate(df, f, run.TEST, models)
        choice, reason = run.decide(val, test)
        ps = run.param_summary(params)
        for k, t in (("validation", val), ("test", test), ("params", ps)):
            t.to_csv(OUT / f"sens_NQ_{name}_{k}.csv")
        rank = val.drop(index=run.BENCH)["gain vs RW30"].astype(float).sort_values(ascending=False)
        summary[name] = {"note": note, "returns": len(df), "first": str(df.index[0].date()), "last": str(df.index[-1].date()),
                         "train": train, "validation": run.ASSETS["NQ"]["val"], "test (opened holdout)": run.TEST,
                         "lambda_opt": lam, "choice": choice, "reason": reason, "ranking": list(rank.index)}
        print(f"## NQ-{name}: {note}\n   returns {len(df)}  lambda {lam}  -> {choice}: {reason}\n   ranking {list(rank.index)}",
              flush=True)
        for model in val.index:
            ids.append(log_trial({
                "strategy": "a15_ndx_sensitivity", "strategy_version": VERSION, "status": "ok", "timeframe": "1d",
                "data_start": summary[name]["first"], "data_end": summary[name]["last"],
                "data_hash": "NDX_1d 02fe47d822e3b8bd" + ("" if name != "C" else " + nasdaq HistoryData raw"),
                "params": {"asset": "NQ", "scenario": name, "scenario_note": note, "model": model, "train": train,
                           "validation": run.ASSETS["NQ"]["val"], "test (opened holdout)": run.TEST,
                           "refit": "monthly, expanding window", "estimator": vol.ESTIMATOR_VERSION, "min_days": run.ASSETS["NQ"]["min_days"],
                           "truth": "squared daily log return"},
                "costs": "n/a: forecast evaluation, no trading",
                "other": {"validation": {m: val.loc[model, m] for m in ("QLIKE (x>0)", "gain vs RW30", "gain vs EWMA94",
                          "Holm p vs RW30", "Holm p vs EWMA94", "exceed 2.576 (1%)", "Kupiec p 1%") if m in val},
                          "test": {m: test.loc[model, m] for m in ("gain vs EWMA94",) if m in test},
                          "decision": f"{choice}: {reason}"}}))
    (OUT / "sens_NQ_summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print("logged", ids[0], "->", ids[-1])


if __name__ == "__main__":
    main()
