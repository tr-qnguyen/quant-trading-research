"""Article 16 / H1-R confirmatory run on E1b (research/article16_preregistration.md). Hashed at freeze, together with
h1r.py, forward.py and lab/signals/volatility.py: the code that produces the decision is fixed before it runs.

Run ONCE, after the freeze: python -m research.article16.run   (writes output/e1b.json and logs one trial)
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from research.article16 import h1r

ROOT = Path(__file__).resolve().parents[2]
PRE = ROOT / "data" / "processed" / "h1r_pre2021"
OUT = Path(__file__).parent / "output"
EWMA_START = pd.Timestamp("2019-09-30", tz="UTC")             # first close; first return 2019-10-01
E1B = (pd.Timestamp("2020-01-06", tz="UTC"), pd.Timestamp("2020-12-21", tz="UTC"))   # Mondays of first/last week
MIN_WEEKS = 45                                                 # fewer complete weeks -> no decision (data)


def load_e1b():
    """Daily closes from EWMA_START and 15m closes of the E1b weeks (+ the bar before), last price, VERIFIED/
    PARTIALLY_VERIFIED archive data only. Any flagged row inside these ranges aborts (never repaired)."""
    d = pd.read_parquet(PRE / "BTCUSDT_last_1d.parquet", columns=["close", "flag"])
    m = pd.read_parquet(PRE / "BTCUSDT_last_15m.parquet", columns=["close", "flag"])
    d = d[(d.index >= EWMA_START) & (d.index < E1B[1] + pd.Timedelta("7D"))]
    m = m[(m.index >= E1B[0] - pd.Timedelta("15min")) & (m.index < E1B[1] + pd.Timedelta("7D"))]
    flagged = list(d.index[d.flag != ""]) + list(m.index[m.flag != ""])
    if flagged:
        raise ValueError(f"flagged rows inside the E1b ranges: {flagged[:5]}")
    files = [PRE / "BTCUSDT_last_1d.parquet", PRE / "BTCUSDT_last_15m.parquet"]
    return d.close, m.close, data_hash(files)


def evaluate(daily_close, m15_close, first_monday, last_monday, p=h1r.PARAMS):
    """Primary metric and decision for one set of weeks (preregistration sections 3-4)."""
    w = h1r.weights(daily_close, p)
    w0 = pd.Series(p["benchmark_weight"], index=w.index)
    y_m, ex_m = h1r.weekly_log_vol(m15_close, w)
    y_b, ex_b = h1r.weekly_log_vol(m15_close, w0)
    span = lambda y: y[(y.index >= first_monday) & (y.index <= last_monday)]
    y_m, y_b = span(y_m), span(y_b)
    weeks = y_m.index.intersection(y_b.index)
    expected = pd.date_range(first_monday, last_monday, freq="7D")
    res = {"weeks expected": len(expected), "weeks complete": len(weeks),
           "weeks excluded": [t.date().isoformat() for t in expected.difference(weeks)]}
    if len(weeks) < MIN_WEEKS:
        return res | {"decision": "NO DECISION (fewer than MIN_WEEKS complete weeks)"}
    y_m, y_b = y_m[weeks], y_b[weeks]
    r_hat = h1r.ratio(y_m, y_b)
    blocks = {}
    for b in p["block_lengths"]:
        boot = h1r.block_bootstrap_ratio(y_m, y_b, b, p["n_boot"], p["seed"])
        q = np.percentile(boot, [2.5, 50, 95, 97.5])           # numpy default (linear interpolation)
        blocks[b] = {"q2.5": q[0], "median": q[1], "q95 (decision)": q[2], "q97.5": q[3],
                     "bootstrap mean - R_hat": float(boot.mean() - r_hat)}
    return res | {"D managed": h1r.dispersion(y_m), "D benchmark": h1r.dispersion(y_b), "R_hat": r_hat,
                  "blocks": blocks, "share of days at cap": float((w.loc[weeks[0]:] == 1).mean()),
                  "decision": h1r.decide(r_hat, [v["q95 (decision)"] for v in blocks.values()])}


def main():
    daily_close, m15_close, dhash = load_e1b()
    res = evaluate(daily_close, m15_close, *E1B)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "e1b.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    tid = log_trial({"utc_time": pd.Timestamp.now(tz="UTC").isoformat(), "strategy": "a16_h1r",
                     "strategy_version": "1.0", "status": "ok", "timeframe": "1d weights, 15m RV, weekly metric",
                     "data_start": str(E1B[0].date()), "data_end": "2020-12-27", "data_hash": dhash,
                     "params": h1r.PARAMS | {"set": "E1b", "min_weeks": MIN_WEEKS},
                     "costs": {"note": "primary metric is risk only; costs enter secondary measures"},
                     "other": res})
    print(tid, json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
