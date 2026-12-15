"""Funding valuation precision of lab/backtest/daily.run_daily (research/h1r/h1r_funding_precision_audit.md). Read-only,
logs no trial: the article 9 weights are reused, nothing is re-optimised.

run_daily charges a funding event as weight × rate (a fraction of equity at the day's open). Binance charges
rate × position notional at the mark price at fundingTime. With quantity fixed at the open,
    exact fraction = w × rate × mark_τ / P_ref,   error = exact − approx = w × rate × (mark_τ / P_ref − 1),
P_ref = the open at which the weight was set (the previous day's open for the 00:00 event, paid by w_{d−1};
the day's open for 08/16 events). For the 00:00 event the cost is a fraction of day d's opening equity
E_d = E_{d−1}(1 + w_{d−1} r_{d−1}), so exact = w_{d−1} × rate × (mark_τ / open_{d−1}) / (1 + w_{d−1} r_{d−1}).
(Version 1 of this script also multiplied by 1 + r_{d−1}, counting day d−1's move twice; fixed 2026-12-08.)
Mark price: the funding file's own mark_price where present (from 2023-10-31), else the open of the mark 15m bar
containing τ (SPEC section 9 rule, owner-approved). Rows where neither exists are dropped and counted, never filled.
Run: python -m research.h1r.funding_precision
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import load
from research.article9 import run as a9

OUT = Path(__file__).parent / "output"


def exact_fraction(w, rate, mark, p_ref, w_r_prev):
    """Exact funding cost as a fraction of the equity the weight refers to; w_r_prev = w_{d-1} r_{d-1} for the
    00:00 event (equity moved since the quantity was set), 0 for events after the open."""
    return w * rate * mark / p_ref / (1 + w_r_prev)


def events(sym, res):
    f = load(f"{sym}_funding")
    m = load(f"{sym}_mark_15m")
    d = load(f"{sym}_last_1d")
    f = f[(f.index >= res.index[0]) & (f.index < res.index[-1] + pd.Timedelta("1D"))]
    pos = m.index.searchsorted(f.index, side="right") - 1
    m15 = np.where(pos >= 0, m.open.to_numpy()[np.clip(pos, 0, None)], np.nan)
    actual = f.mark_price.notna().to_numpy()
    mark = np.where(actual, f.mark_price.to_numpy(float), m15)
    day = f.index.floor("D")
    early = f.index < day + pd.Timedelta("1min")
    w = res.weight
    w_prev = w.shift(1, fill_value=0.0)
    r = res.asset_ret
    prev_day = day - pd.Timedelta("1D")
    w_ev = np.where(early, w_prev.reindex(day).to_numpy(), w.reindex(day).to_numpy())
    p_ref = np.where(early, d.open.reindex(prev_day).to_numpy(), d.open.reindex(day).to_numpy())
    w_r_prev = np.where(early, (w_prev * r.shift(1)).reindex(day).to_numpy(), 0.0)
    approx = w_ev * f.rate.to_numpy()
    exact = exact_fraction(w_ev, f.rate.to_numpy(), mark, p_ref, w_r_prev)
    ev = pd.DataFrame({"approx": approx, "exact": exact, "err": exact - approx, "w": w_ev, "actual_mark": actual,
                       "absret_day": np.abs(r.reindex(day).to_numpy())}, index=f.index)
    return ev


def stats(ev, days):
    e = ev.err.dropna()
    years = days / 365
    return {"events": int(len(ev)), "events dropped (no mark or reference price)": int(ev.err.isna().sum()),
            "events with actual mark_price": int(ev.actual_mark.sum()),
            "max |err| per event": float(e.abs().max()), "median |err| per event": float(e.abs().median()),
            "cumulative err (sum)": float(e.sum()), "cumulative |approx| (sum)": float(ev.approx.abs().sum()),
            "annualised err": float(e.sum() / years), "relative err of total funding": float(e.sum() / ev.approx.sum())
            if ev.approx.sum() else None,
            "long events mean err": float(e[ev.w > 0].mean()) if (ev.w > 0).any() else None,
            "short events mean err": float(e[ev.w < 0].mean()) if (ev.w < 0).any() else None,
            "corr(|err|, |daily return|)": float(np.corrcoef(e.abs(), ev.absret_day.loc[e.index])[0, 1]),
            "corr(|err|, |w|)": float(np.corrcoef(e.abs(), ev.w.loc[e.index].abs())[0, 1])}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    out = {}
    for sym in a9.SYMBOLS:
        for arm, res in a9.arms(sym).items():
            ev = events(sym, res)
            out[f"{sym} — {arm}"] = stats(ev, len(res)) | {
                "actual-mark subset": stats(ev[ev.actual_mark], ev.actual_mark.sum() / 3) if ev.actual_mark.any() else None}
    (OUT / "funding_precision.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    t = pd.DataFrame({k: {c: v for c, v in s.items() if not isinstance(v, dict)} for k, s in out.items()}).T
    print(t[["events", "events dropped (no mark or reference price)", "max |err| per event", "median |err| per event",
             "annualised err", "relative err of total funding", "long events mean err", "short events mean err",
             "corr(|err|, |daily return|)"]].to_string())


if __name__ == "__main__":
    main()
