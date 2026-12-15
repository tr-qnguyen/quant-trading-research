"""Article 9 before/after the funding-timing fix (research/h1r/h1r_funding_audit.md).

Re-runs the three article 9 arms (unchanged data, forecasts and weights: research.article9.run.arms) with the fixed
lab.backtest.daily.run_daily, and rebuilds the OLD accounting on the same rows: old funding = w_d x (sum of all
funding rates stamped on day d), i.e. the 00:00 event charged at the new weight. Everything else is identical, so
the difference is the fix alone. Article 9 outputs and trials T00082-T00085 are not touched; one new trial per coin
(strategy a9_funding_fix_recheck) records both versions.
Run: python -m research.h1r.funding_fix_impact
"""
import json
from pathlib import Path

import pandas as pd

from lab.backtest import daily, trials
from lab.data.store import PROCESSED, load
from research.article9 import run as a9

OUT = Path(__file__).parent / "output"
CUT = pd.Timestamp(a9.CONFIG["oos_cut"], tz="UTC")


def old_funding(res, sym):
    f = load(f"{sym}_funding")
    per_day = f.rate.groupby(f.index.floor("D")).sum().reindex(res.index).fillna(0.0)
    return res.weight * per_day


def metrics(net, res, funding):
    s = daily.summary(net)
    return s | {"funding paid": float(funding.sum()), "IS Sharpe": daily.summary(net[net.index < CUT])["Sharpe"],
                "OOS Sharpe": daily.summary(net[net.index >= CUT])["Sharpe"], "days": len(net)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, ids = {}, []
    for sym in a9.SYMBOLS:
        per_coin = {}
        for arm, res in a9.arms(sym).items():
            f_old = old_funding(res, sym)
            net_old = res.net + res.funding - f_old
            new, old = metrics(res.net, res, res.funding), metrics(net_old, res, f_old)
            diff = res.funding - f_old
            per_coin[arm] = {"old": old, "new": new,
                             "days with a different funding charge": int((diff.abs() > 1e-15).sum()),
                             "funding diff total (new - old)": float(diff.sum()),
                             "funding diff per year": float(diff.sum() / len(diff) * 365),
                             "max |daily diff|": float(diff.abs().max()),
                             "days without any funding event": int((res.funding_events == 0).sum())}
            rows[f"{sym} — {arm}"] = {**{f"old {k}": v for k, v in old.items()},
                                     **{f"new {k}": v for k, v in new.items()},
                                     **{k: v for k, v in per_coin[arm].items() if k not in ("old", "new")}}
        names = [f"{sym}_last_1d", f"{sym}_funding"]
        ids.append(trials.log_trial({
            "strategy": "a9_funding_fix_recheck", "strategy_version": "0.1.0", "status": "ok", "timeframe": "1d",
            "data_start": str(res.index[0]), "data_end": str(res.index[-1]),
            "data_hash": trials.data_hash([PROCESSED / f"{n}.parquet" for n in names]),
            "params": {"symbol": sym, "recheck of": "tsmom_vt 0.1.0 (T00082-T00085)", "signal": a9.momentum.CFG,
                       "backtest": daily.CFG, "change": "funding charged at the position held at fundingTime"},
            "costs": daily.CFG | {"funding": "real fundingTime and rate"},
            "gross": {}, "net": {arm: v["new"] for arm, v in per_coin.items()},
            "other": {arm: {"old": v["old"]} for arm, v in per_coin.items()}}))
    table = pd.DataFrame(rows).T
    table.to_csv(OUT / "funding_fix_impact.csv")
    (OUT / "funding_fix_impact.json").write_text(json.dumps({"trials": ids, "rows": rows}, indent=1, default=float),
                                                 encoding="utf-8")
    print("logged", ids)
    print(table[["old Sharpe", "new Sharpe", "old CAGR", "new CAGR", "old max DD", "new max DD",
                 "funding diff per year", "days with a different funding charge"]].to_string())


if __name__ == "__main__":
    main()
