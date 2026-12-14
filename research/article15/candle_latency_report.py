"""Summary of data/raw/live/latency/candles_*.jsonl (probe research/article15/candle_latency.py). Read-only.

Candle delay is only counted for candles whose previous poll is known (first_poll_after_gap false), so every value has
a lower and an upper bound. Each candle is put in the window of its scheduled close:
  CME holiday/closed | weekend | US cash session (NYSE 09:30-16:00 New York) | US pre-open (04:00-09:30) |
  other CME hours (Asia/Europe overnight).
Binance (binance_candles_*.jsonl) is summarised separately from Yahoo/CME: different provider, clock (Binance server
time), polling schedule (burst around each close) and market (24/7: weekday / weekend UTC).
Percentiles are reported only when the sample can support them: n >= 10 / (1 - q) (P90: 100, P95: 200, P99: 1000);
otherwise null with the sample size.
Run: python -m research.article15.candle_latency_report [--json out.json]
"""
import argparse
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import cme_calendar
from lab.live.checks import cme_open

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "live" / "latency"
NY, VN = "America/New_York", "Asia/Ho_Chi_Minh"
CASH = {"%5ENDX", "%5EGSPC"}


def pct(x, q):
    """Quantile q of x, or None when n < 10 / (1 - q) (too few observations for a meaningful tail percentile)."""
    return float(x.quantile(q)) if len(x) >= 10 / (1 - q) else None


def window(t, ticker):
    if ticker.startswith("BINANCE:"):
        return "Binance weekend (UTC Sat/Sun)" if t.day_of_week >= 5 else "Binance weekday"
    ny = t.tz_convert(NY)
    h = ny.hour + ny.minute / 60
    if ny.day_of_week >= 5 and ticker in CASH:
        return "weekend"
    if ticker not in CASH and cme_calendar.in_closure(pd.DatetimeIndex([t]))[0]:
        return "CME published closure"
    if ticker not in CASH and not cme_open(t)[0]:
        return "weekend" if ny.day_of_week >= 4 else "CME daily halt"
    if 9.5 < h <= 16:
        return "US cash session"
    if 4 <= h <= 9.5:
        return "US pre-open"
    return "other CME hours"


def load(paths):
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    return rows


def revisions(rows):
    """Per ticker: closed candles seen in more than one poll, how many had more than one OHLCV version, how many went
    back to an earlier version (alternating provider versions), the largest close and high/low differences, and how
    many reached two consecutive identical observations (the 'stable' rule)."""
    seen = {}
    for r in rows:
        cands = ((r.get("closed_rows") or r.get("last_two_closed") or []) if r["kind"] == "poll"
                 else [r["candle"]] if r["kind"] == "candle_first_closed" else [])
        t = r.get("recv_utc_s") or r.get("first_seen_recv_s")
        for c in cands:
            seen.setdefault((r["ticker"], c["open_s"]), []).append((t, (c["o"], c["h"], c["l"], c["c"], c["v"])))
    out = {}
    for (k, _), obs in seen.items():
        v = [x for _, x in sorted(obs)]
        d = out.setdefault(k, {"candles seen twice+": 0, "with >1 version": 0, "returned to an earlier version": 0,
                               "max close diff": 0.0, "max high/low diff": 0.0, "stable (2 identical in a row)": 0})
        if len(v) < 2:
            continue
        d["candles seen twice+"] += 1
        d["stable (2 identical in a row)"] += any(a == b for a, b in zip(v, v[1:]))
        if len(set(v)) > 1:
            d["with >1 version"] += 1
            d["returned to an earlier version"] += any(v[i] in v[:i - 1] and v[i] != v[i - 1] for i in range(2, len(v)))
            d["max close diff"] = max(d["max close diff"], max(x[3] for x in v) - min(x[3] for x in v))
            d["max high/low diff"] = max(d["max high/low diff"], max(x[1] for x in v) - min(x[1] for x in v),
                                         max(x[2] for x in v) - min(x[2] for x in v))
    return out


def summarize(rows):
    polls = pd.DataFrame([r for r in rows if r["kind"] == "poll"])
    ev = pd.DataFrame([r for r in rows if r["kind"] == "candle_first_closed"])
    out = {"polls": len(polls)}
    if polls.empty:
        return out
    t = pd.to_datetime(polls.recv_utc_s, unit="s", utc=True)
    out["first_poll_utc"], out["last_poll_utc"] = str(t.min()), str(t.max())
    out["first_poll_vn"], out["last_poll_vn"] = str(t.min().tz_convert(VN)), str(t.max().tz_convert(VN))
    out["http_status"] = polls.http_status.fillna(-1).astype(int).astype(str).value_counts().to_dict()
    out["errors"] = int(polls.error.notna().sum())
    ok = polls[polls.provider_data_time_s.notna()] if "provider_data_time_s" in polls else polls.iloc[:0]
    out["data_age_min"] = {k: {"n": len(g), "median": float(g.data_age_s.median() / 60), "p90": pct(g.data_age_s / 60, .9),
                               "max": float(g.data_age_s.max() / 60)} for k, g in ok.groupby("ticker")}         if "data_age_s" in ok else {}
    out["revisions"] = revisions(rows)
    out["delay_field_values"] = sorted({str(x) for x in ok.get("delay_field", pd.Series(dtype=object)).unique()})
    miss = [r for r in rows if r["kind"] == "candles_not_observed"]
    out["candles_not_observed"] = sum(len(r["candle_opens_s"]) for r in miss)
    out["stopped"] = [r for r in rows if r["kind"] == "stopped"]
    clk = pd.DataFrame([r for r in rows if r["kind"] == "clock"])
    if not clk.empty and "offset_s" in clk:
        out["clock"] = {"checks": len(clk), "failed": int(clk.offset_s.isna().sum()),
                        "offset median s": float(clk.offset_s.median()), "rtt median s": float(clk.rtt_s.median()),
                        "rtt max s": float(clk.rtt_s.max())}
    if ev.empty:
        return out
    ev = ev[~ev.first_poll_after_gap.astype(bool)].copy()
    ev["close"] = pd.to_datetime(ev.expected_close_s, unit="s", utc=True)
    ev["window"] = [window(c, k) for c, k in zip(ev.close, ev.ticker)]
    tab = {}
    unit = 60 if not ev.ticker.str.startswith("BINANCE:").any() else 1          # Yahoo in minutes, Binance in seconds
    out["delay_unit"] = "min" if unit == 60 else "s"
    for (k, w), g in ev.groupby(["ticker", "window"]):
        lo, hi = g.delay_lower_s / unit, g.delay_upper_s / unit
        tab[f"{k} | {w}"] = {"candles": len(g), "lower median": float(lo.median()), "upper median": float(hi.median()),
                             "upper p90": pct(hi, .9), "upper p95": pct(hi, .95), "upper p99": pct(hi, .99),
                             "upper max": float(hi.max()), "interval width median": float((hi - lo).median()),
                             "share upper > 15 min": float((hi * unit > 900).mean()),
                             "share lower > 60 min": float((lo * unit > 3600).mean()),
                             "first close utc": str(g.close.min()), "last close utc": str(g.close.max())}
    if "clock_uncertainty_s" in ev:
        for (k, w), g in ev.groupby(["ticker", "window"]):
            tab[f"{k} | {w}"]["clock uncertainty median s"] = float(g.clock_uncertainty_s.median())
    out["candle_delay"] = tab
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--json")
    args = a.parse_args()
    paths = sorted(glob.glob(str(RAW / "candles_*.jsonl")))
    bpaths = sorted(glob.glob(str(RAW / "binance_candles_*.jsonl")))
    res = {"yahoo_cme": dict(summarize(load(paths)), files=[Path(p).name for p in paths]),
           "binance": dict(summarize(load(bpaths)), files=[Path(p).name for p in bpaths])}
    print(json.dumps(res, indent=1))
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
