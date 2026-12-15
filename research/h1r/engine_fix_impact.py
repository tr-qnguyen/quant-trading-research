"""Impact of the two funding-timing fixes outside lab/backtest/daily.py (research/h1r/h1r_funding_engine_audit.md).

1. lab/backtest/engine.py (M15 setup engine): a funding stamped at the entry bar's open (00/08/16 UTC + ms) was
   charged although the fill happens after the signal bar has closed. Measured on every saved trade log that has
   `qty` and `funding` (read-only): the removed charge is side × rate × qty × mark at that event, so the corrected
   net R of a trade = old net R + side × rate × qty × mark / risk. Per-trade R is exact; equity-path effects of the
   sizing (2 % of equity) are second order and not re-simulated.
2. lab/backtest/stops.py via research/article12/run.py (BTC only): all three funding events of a day were charged to
   the position held overnight. Article 12 BTC is re-run with old and new funding inputs (same engine otherwise) and
   logged as one new trial linked to T00100; T00100 and its files are not touched.
Run: python -m research.h1r.engine_fix_impact              (engine part only; writes output, logs nothing)
     python -m research.h1r.engine_fix_impact --article12  (re-runs article 12 BTC and LOGS a trial: done once,
                                                             T00298, 2026-12-08; do not repeat)
"""
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import stops, trials
from lab.data.store import PROCESSED
from research.article12 import run as a12

OUT = Path(__file__).parent / "output"


def symbol_of(params):
    p = json.loads(params) if isinstance(params, str) and params.startswith("{") else {}
    stack = [p]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("symbol", "sym") and isinstance(v, str) and v.endswith("USDT"):
                    return v
                stack.append(v)
    return None


def funding_with_mark(sym):
    f = pd.read_parquet(PROCESSED / f"{sym}_funding.parquet")
    m = pd.read_parquet(PROCESSED / f"{sym}_mark_15m.parquet")
    mp = f.mark_price.to_numpy(float).copy()
    miss = np.isnan(mp)
    pos = m.index.searchsorted(f.index[miss], side="right") - 1
    mp[miss] = np.where(pos >= 0, m.open.to_numpy()[np.clip(pos, 0, None)], np.nan)
    return pd.DataFrame({"rate": f.rate.to_numpy(), "mark": mp}, index=f.index)


def engine_part():
    log = pd.read_csv(Path(__file__).parents[1] / "trials.csv").set_index("trial_id")
    fund, rows = {}, []
    for p in sorted(glob.glob(str(Path(__file__).parents[1] / "trades" / "T*.parquet"))):
        tr = pd.read_parquet(p)
        if not {"qty", "funding", "entry_time", "risk_amount", "side"} <= set(tr.columns):
            continue
        tid = Path(p).stem.split("_")[0]
        sym = symbol_of(log.loc[tid, "params"]) if tid in log.index else None
        sym = sym or "BTCUSDT"
        if sym not in fund:
            fund[sym] = funding_with_mark(sym)
        f = fund[sym]
        t0 = pd.DatetimeIndex(tr.entry_time)
        lo = f.index.searchsorted(t0, side="left")
        hi = f.index.searchsorted(t0 + pd.Timedelta("1min"), side="left")
        removed = np.array([(f.rate.iloc[a:b] * f.mark.iloc[a:b]).sum() for a, b in zip(lo, hi)]) * tr.qty * tr.side
        d_r = removed / tr.risk_amount                       # change of net R (positive = the trade was over-charged)
        rows.append({"trial": tid, "strategy": log.loc[tid, "strategy"] if tid in log.index else "?", "symbol": sym,
                     "trades": len(tr), "trades affected": int((hi > lo).sum()),
                     "mean net R old": float(tr.net_r.mean()), "mean net R new": float((tr.net_r + d_r).mean()),
                     "mean ΔR": float(d_r.mean()), "max |ΔR| one trade": float(np.abs(d_r).max()),
                     "sum Δ funding (account units)": float(removed.sum())})
    return pd.DataFrame(rows)


def article12_part():
    b, mark, cost, cl, cs, files, per_year = a12.inputs("BTC")
    var, _ = a12.volatility.garch_forecast(a12.volatility.daily_returns(b))
    sigma_next = np.sqrt(var.reindex(b.index).shift(-1))
    direction = np.sign(a12.momentum.tsmom_signal(b.close, a12.CONFIG["lookbacks"]))
    b = b[b.index >= sigma_next.first_valid_index()]
    full = cl[0] + cl[1]
    old, old_tr = stops.run_risk_stops(b, direction, sigma_next, cost, full, -full, trigger=mark,
                                       stop_slip=stops.NO_SLIP)   # frozen convention of T00298
    new, new_tr = stops.run_risk_stops(b, direction, sigma_next, cost, cl[0], cs[0], trigger=mark,
                                       carry_long_intraday=cl[1], carry_short_intraday=cs[1],
                                       stop_slip=stops.NO_SLIP)
    so, sn = a12.summary(old, old_tr, per_year), a12.summary(new, new_tr, per_year)
    same = {c: bool(np.allclose(old[c], new[c])) for c in ("gross", "cost", "leverage")}
    tid = trials.log_trial({
        "strategy": "a12_funding_fix_recheck", "strategy_version": "0.1.0", "status": "ok", "timeframe": "1d",
        "data_start": str(new.index[0]), "data_end": str(new.index[-1]),
        "data_hash": trials.data_hash([PROCESSED / f"{f}.parquet" for f in files]),
        "params": {"market": "BTC", "recheck of": "T00100 (mom_risk2)", "risk": stops.CFG,
                   "change": "funding: 00:00 event on the overnight position, 08/16 events on the position after the open"},
        "costs": {"cost_rate": cost, "funding": "real fundingTime and rate, split at open + 1 min"},
        "gross": {}, "net": {k: v for k, v in sn.items() if np.isscalar(v)},
        "other": {"old": {k: v for k, v in so.items() if np.isscalar(v)}, "unchanged columns": same}})
    return tid, so, sn, same, float(old.carry.sum()), float(new.carry.sum())


def main():
    import sys
    OUT.mkdir(parents=True, exist_ok=True)
    if "--article12" in sys.argv:
        print(article12_part())
        return
    eng = engine_part()
    eng.to_csv(OUT / "engine_fix_impact.csv", index=False)
    res = {"engine trials": len(eng), "engine trades": int(eng["trades"].sum()),
           "engine trades affected": int(eng["trades affected"].sum()),
           "engine max |mean ΔR| per trial": float(eng["mean ΔR"].abs().max()),
           "engine max |ΔR| one trade": float(eng["max |ΔR| one trade"].max())}
    (OUT / "engine_fix_impact.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print(json.dumps(res, indent=1, default=float))
    print(eng.sort_values("mean ΔR", key=abs, ascending=False).head(10).to_string())


if __name__ == "__main__":
    main()
