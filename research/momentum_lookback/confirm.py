"""Confirmatory test on pre-1999 index closes (research/momentum_lookback/confirm_design.md). Run once.
Run: python -m research.momentum_lookback.confirm
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.data.qqq import fetch_raw, parse_yahoo
from lab.validation.evaluate import holm, norm_sf
from research.momentum_lookback import lib

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "yahoo" / "pre1999"
OUT = Path(__file__).parent / "output"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1={p1}&period2={p2}&interval=1d&events=div%2Csplit"
SERIES = {"SPX": ("%5EGSPC", "1950-01-03"), "NDX": ("%5ENDX", "1985-10-01")}
END = "1998-12-31"
TESTS = ([("C1", "SPX", 5, 5, "less"), ("C2", "NDX", 5, 5, "less")] +
         [(f"C{3 + i}", "SPX", n, 20, "two") for i, n in enumerate((130, 65, 14, 2))] +
         [(f"C{7 + i}", "NDX", n, 20, "two") for i, n in enumerate((130, 65, 14, 2))])


def checks(close):
    """Data checks of the design (never repairs). Returns (fatal list, notes)."""
    fatal, notes = [], []
    if close.index.has_duplicates:
        fatal.append("duplicate dates")
    if close.isna().any() or (close <= 0).any():
        fatal.append(f"{int(close.isna().sum())} NaN, {int((close <= 0).sum())} non-positive closes")
    gaps = close.index.to_series().diff()
    long_gaps = gaps[gaps > pd.Timedelta("5D")]
    notes.append({"gaps > 5 days": [f"{t.date()} ({g.days} d)" for t, g in long_gaps.items()]})
    r = np.log(close).diff()
    notes.append({"|log return| > 15%": [f"{t.date()} {v:+.3f}" for t, v in r[r.abs() > 0.15].items()]})
    return fatal, notes


def load(name):
    ticker, start = SERIES[name]
    p1 = int(pd.Timestamp(start, tz="America/New_York").timestamp()) - 86400
    p2 = int(pd.Timestamp("1999-01-01", tz="America/New_York").timestamp())
    dest = RAW / f"{name}_{start}_{END}.json"
    prices = parse_yahoo(fetch_raw(URL.format(t=ticker, p1=p1, p2=p2), dest))[0]
    close = prices.close[(prices.index >= pd.Timestamp(start, tz="UTC")) &
                         (prices.index < pd.Timestamp("1999-01-01", tz="UTC"))].dropna()
    return close, dest


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data, files, quality = {}, [], {}
    for name in SERIES:
        close, dest = load(name)
        fatal, notes = checks(close)
        quality[name] = {"first": str(close.index[0]), "last": str(close.index[-1]), "days": len(close),
                         "fatal": fatal, "notes": notes}
        files.append(dest)
        if not fatal:
            data[name] = close
    rows = []
    for tid, asset, n, h, alt in TESTS:
        if asset not in data:
            rows.append({"id": tid, "asset": asset, "n": n, "h": h, "status": "NOT RUN (data check failed)"})
            continue
        c = data[asset]
        r = lib.sign_slope(lib.mom(c, n), lib.fwd(c, h), lag=h)
        p = norm_sf(-r["t"]) if alt == "less" else 2 * norm_sf(abs(r["t"]))
        rows.append({"id": tid, "asset": asset, "lookback": n, "h": h, "alternative": alt, **r, "p": float(p)})
    ran = [x for x in rows if "p" in x]
    for x, padj in zip(ran, holm([x["p"] for x in ran])):
        x["p Holm"] = float(padj)
        x["reject at 5%"] = bool(padj < 0.05)
    desc = {}
    for name, c in data.items():
        ms, ml = lib.mom(c, 14), lib.mom(c, 130)
        ev = lib.cross_up_events(ms, ml)
        low = lib.new_low_within(c, 40)
        e, base = low.reindex(ev).dropna(), low[ml < 0].dropna()
        diff = e.mean() - base.mean()
        se = np.sqrt(e.mean() * (1 - e.mean()) / len(e) + base.mean() * (1 - base.mean()) / len(base))
        desc[name] = {"events": len(e), "P(new low | event)": e.mean(), "event CI": lib.wilson(int(e.sum()), len(e)),
                      "P(new low | m130<0)": base.mean(), "difference": diff,
                      "difference CI (normal approx.)": (diff - 1.96 * se, diff + 1.96 * se),
                      "inside ±0.15": bool(abs(diff) + 1.96 * se < 0.15),
                      "P(up 40d | event)": float((lib.fwd(c, 40).reindex(ev).dropna() > 0).mean())}
    res = {"quality": quality, "tests": rows, "descriptive": desc}
    tid = log_trial({"utc_time": pd.Timestamp.now(tz="UTC").isoformat(), "strategy": "mom_lookback_confirm",
                     "strategy_version": "0.1", "status": "ok", "timeframe": "1d", "data_start": "1950-01-03",
                     "data_end": END, "data_hash": data_hash(files),
                     "params": {"tests": [t[:5] for t in TESTS], "family": "Holm 10", "stage": "confirmatory"},
                     "costs": {"note": "predictive spreads, GROSS"}, "gross": {"tests": rows}, "other": desc})
    res["trial"] = tid
    (OUT / "confirm.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
