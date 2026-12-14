"""Research article 14, step 1: event study of Liquidity Breakout and Absorption Rejection on BTC without order book
data (design: research/article14/design.md). Run: python -m research.article14.run --run (logs 18 trials).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import trials
from lab.data.store import PROCESSED, load
from lab.signals import entry, momentum
from lab.signals.mtf import align_closed
from lab.validation import evaluate
from research.article1.run import fmt

ROOT = Path(__file__).parents[1]
HERE = Path(__file__).parent
STRATEGY, VERSION = "a14_event", "0.1.0"
NY = "America/New_York"
TFS = {"M5": "5min", "M15": "15min", "H1": "1h"}
SETUPS = [(s, v) for s in ("LB", "AR") for v in (0, 1, 2)]
H_MAIN, H_DESC = "4h", ("1h", "24h")
HURDLE_BPS = 12.0
WINDOW_MIN = (9 * 60, 12 * 60)                  # event bar close within 09:00-12:00 New York
SPLIT = pd.Timestamp("2024-01-01", tz="UTC")
BLOCKS, N_BOOT, SEED = (5, 10, 20), 10000, 0
FILES = ["BTCUSDT_last_1d", "BTCUSDT_last_4h", "BTCUSDT_last_15m", "BTCUSDT_flow_15m", "BTCUSDT_flow_5m"]


def inputs(holdout=False):
    ld = lambda n: load(n, include_holdout=holdout)
    d1, h4 = ld("BTCUSDT_last_1d"), ld("BTCUSDT_last_4h")
    m15 = ld("BTCUSDT_last_15m").join(ld("BTCUSDT_flow_15m")[["taker_buy_volume"]], how="inner")
    m5 = ld("BTCUSDT_flow_5m")
    h1 = m15.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum",
                                 "taker_buy_volume": "sum"}).dropna(subset=["open"])
    return d1, h4, {"M5": m5, "M15": m15, "H1": h1}, m5.open


def events_for(bars, freq, pool, bias_d1, setup, variant):
    ev = entry.setup_events(bars, freq, pool, setup, variant)
    bias = align_closed(bias_d1, "1D", bars.index, freq)       # bias seen at the close of each entry bar
    ev["bias"] = bias.reindex(ev.bar).to_numpy()
    ny = ev.time.dt.tz_convert(NY)
    minute = ny.dt.hour * 60 + ny.dt.minute
    ev["in_window"] = (minute >= WINDOW_MIN[0]) & (minute <= WINDOW_MIN[1])
    ev["ny_date"] = ny.dt.date
    return ev


def first_per_day(ev):
    return ev.drop_duplicates("ny_date", keep="first")


def returns(ev, opens, h):
    """direction x log(open at entry + h / open at entry) in bps; entry = open of the bar after the event bar."""
    p0 = opens.reindex(ev.time).to_numpy()
    p1 = opens.reindex(ev.time + pd.Timedelta(h)).to_numpy()
    return ev.direction.to_numpy() * np.log(p1 / p0) * 1e4


def summarize(ev, opens):
    r = returns(ev, opens, H_MAIN)
    ok = ~np.isnan(r)
    ev, r = ev[ok], r[ok]
    train = r[(ev.time < SPLIT).to_numpy()]
    val = r[(ev.time >= SPLIT).to_numpy()]
    ps = ({b: float((evaluate.block_bootstrap_means(r - HURDLE_BPS, b, N_BOOT, SEED) <= 0).mean()) for b in BLOCKS}
          if len(r) > 1 else {0: 1.0})        # no or one event: nothing to test
    out = {"events": len(r), "mean bps 4h": r.mean(), "median bps": np.median(r), "hit rate": (r > 0).mean(),
           "mean train": train.mean(), "mean validation": val.mean(), "n train": len(train), "n validation": len(val),
           "p vs 12 bps (max over blocks)": max(ps.values())}
    for h in H_DESC:
        out[f"mean bps {h}"] = np.nanmean(returns(ev, opens, h))
    return out, r


def run_all(period=None):
    """period = (start, end) keeps only events whose entry time falls inside it (holdout evaluation)."""
    d1, h4, bars, opens = inputs(holdout=period is not None)
    pool = entry.liquidity_pool(d1, h4, bars["M15"])
    bias = momentum.mtf_direction(d1.close)
    rows, details = {}, {}
    for tf, freq in TFS.items():
        for setup, var in SETUPS:
            ev = events_for(bars[tf], freq, pool, bias, setup, var)
            if period is not None:
                ev = ev[(ev.time >= period[0]) & (ev.time < period[1])]
            cond = first_per_day(ev[ev.in_window & (ev.direction == ev.bias)])
            uncond = first_per_day(ev[ev.in_window])
            s, r = summarize(cond, opens)
            su, ru = summarize(uncond, opens)
            lo, hi, _ = evaluate.bootstrap_diff(r, ru, 10, N_BOOT, SEED) if len(r) > 1 and len(ru) > 1 else (np.nan,) * 3
            s.update({"unconditional mean": su["mean bps 4h"], "unconditional events": su["events"],
                      "bias - uncond CI low": lo, "bias - uncond CI high": hi,
                      "all-hours mean (bias)": summarize(first_per_day(ev[ev.direction == ev.bias]), opens)[0]
                      ["mean bps 4h"]})
            key = f"{tf} {setup}{var}"
            rows[key] = s
            details[key] = cond.assign(r4h=returns(cond, opens, H_MAIN)).groupby("source").r4h.agg(["count", "mean"])
    return rows, details, pool


HOLDOUT = (pd.Timestamp("2025-12-03", tz="UTC"), pd.Timestamp("2026-12-03", tz="UTC"))   # research/holdout_opening.md


def run(period=None):
    rows, details, pool = run_all(period)
    pvals = [rows[k]["p vs 12 bps (max over blocks)"] for k in rows]
    holm = evaluate.holm(pvals)
    data_hash = trials.data_hash([PROCESSED / f"{f}.parquet" for f in FILES])
    for (key, s), ph in zip(rows.items(), holm):
        s["p Holm (18)"] = ph
        tf, sv = key.split()
        tid = trials.log_trial({
            "strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": tf,
            "data_start": "2021-01-01" if period is None else "2025-12-03",
            "data_end": "2025-12-02" if period is None else "2026-12-02", "data_hash": data_hash,
            "params": {"setup": sv[:2], "variant": int(sv[2]), "tf": tf, "cfg": entry.CFG, "bias": "B+L article 13",
                       "period": "in-sample" if period is None else "holdout",
                       "window_ny": WINDOW_MIN, "horizon": H_MAIN},
            "costs": {"hurdle_bps": HURDLE_BPS, "note": "GROSS event study vs cost hurdle"},
            "gross": {k: s[k] for k in ("events", "mean bps 4h", "hit rate")},
            "net": {"mean minus hurdle bps": s["mean bps 4h"] - HURDLE_BPS},
            "other": {"p": s["p vs 12 bps (max over blocks)"], "p_holm": ph}})
        print(tid, key, "events", s["events"], "mean 4h", round(float(s["mean bps 4h"]), 1), "p", round(ph, 3),
              flush=True)
    report(rows, details, pool, "report.md" if period is None else "holdout_report.md", period)


def report(rows, details, pool, name="report.md", period=None):
    t = pd.DataFrame(rows)
    lines = ["# Article 14 step 1 — entry events on BTC without order book data (GROSS event study)"
             + ("" if period is None else " — HOLDOUT 2025-12-03 → 2026-12-02, opened once "
                "(`research/holdout_opening.md`); train/validation rows are not meaningful here") + "\n",
             "Design: `research/article14/design.md` (declared before results). BTCUSDT 2021-01-01 → 2025-12-02, "
             + ("holdout excluded. " if period is None else "") + "Returns are GROSS bps in the trade direction from the open after the event; the "
             f"cost hurdle is {HURDLE_BPS:.0f} bps. Events: bias-aligned (article 13 primary bias), event bar closing "
             "09:00-12:00 New York, first per day. Limit-order parts of both setups: UNVERIFIED (no L2 history).\n",
             f"Liquidity pool: {len(pool)} levels — " + ", ".join(f"{k} {v}" for k, v in
                                                                  pool.source.value_counts().items()) + "\n",
             fmt(t), "", "## Events by level type (bias-aligned, 4h mean bps; descriptive)\n"]
    for k, d in details.items():
        lines.append(f"- {k}: " + ", ".join(f"{src} {int(r['count'])} / {r['mean']:+.1f}" for src, r in d.iterrows()))
    (HERE / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", HERE / name)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--holdout", action="store_true")
    a = ap.parse_args()
    if a.run:
        run()
    if a.holdout:
        run(HOLDOUT)
