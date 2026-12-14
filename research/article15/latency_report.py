"""Summarise the latency probe (latency_probe.py) -> research/article15/output/latency.json and a printed table.

Yahoo delay = receive time - meta.regularMarketTime (the provider's data time), counted only while the venue trades
(CME Globex schedule for futures; NYSE 09:30-16:00 New York for ^NDX, ^GSPC, GLD). Binance: server clock minus local
receive time (clock offset, includes one extra round trip because /time is called after /klines) and whether the last
kline returned is the bar still trading. One probe window is a single sample of days and hours: the verdict is
MEASURED, never VALIDATED.
Run: python -m research.article15.latency_report
"""
import json
from pathlib import Path

import pandas as pd

from lab.live.checks import cme_open
from research.article15.run import OUT

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "data" / "raw" / "live" / "latency"
CASH = {"%5ENDX", "%5EGSPC", "GLD"}


def nyse_open(t):
    ny = t.tz_convert("America/New_York")
    h = ny.hour + ny.minute / 60
    return (ny.day_of_week < 5) & (h >= 9.5) & (h < 16)


def load():
    rows = [json.loads(line) for f in sorted(PROBE.glob("*.jsonl")) for line in f.read_text().splitlines() if line]
    return pd.DataFrame(rows)


def summarize(df):
    out = {"files": [str(f.relative_to(ROOT)) for f in sorted(PROBE.glob("*.jsonl"))]}
    y = df[df.source == "yahoo"].dropna(subset=["regular_market_time_s"]).copy()
    y["t"] = pd.to_datetime(y.recv_ms, unit="ms", utc=True)
    y["delay_min"] = (y.recv_ms / 1000 - y.regular_market_time_s) / 60
    y["open"] = [bool(nyse_open(t)) if k in CASH else bool(cme_open(t)[0]) for k, t in zip(y.ticker, y.t)]
    out["window_utc"] = [str(y.t.min()), str(y.t.max())] if len(y) else None
    out["yahoo"] = {}
    for k, g in y.groupby("ticker"):
        o = g[g.open]
        out["yahoo"][k.replace("%5E", "^").replace("%3D", "=")] = {
            "polls": len(g), "polls_market_open": len(o),
            "delay_min_median": round(float(o.delay_min.median()), 2) if len(o) else None,
            "delay_min_p90": round(float(o.delay_min.quantile(0.9)), 2) if len(o) else None,
            "delay_min_max": round(float(o.delay_min.max()), 2) if len(o) else None,
            "delay_field_seen": sorted({str(v) for v in g.delay_field})}
    b = df[df.source == "binance"].copy()
    if len(b):
        b["offset_s"] = (b.server_ms - b.recv_ms) / 1000
        b["last_is_live"] = b.last_kline_close_ms >= b.server_ms
        out["binance"] = {k: {"polls": len(g), "server_minus_local_s_median": round(float(g.offset_s.median()), 2),
                              "server_minus_local_s_range": [round(float(g.offset_s.min()), 2), round(float(g.offset_s.max()), 2)],
                              "share_last_kline_still_trading": float(g.last_is_live.mean())}
                          for k, g in b.groupby("ticker")}
    out["verdict"] = "MEASURED in one window only (NOT_VALIDATED across days, sessions, holidays)"
    return out


def main():
    s = summarize(load())
    (OUT / "latency.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
