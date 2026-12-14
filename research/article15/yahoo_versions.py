"""Do repeated Yahoo requests return the same CLOSED 15m futures bars? (research/asset_data_model_review.md C.4)

Fetches the same chart URL n times (query1 and query2 hosts alternately, a few seconds apart), saves every response
unchanged under data/raw/live/yahoo_versions/<start>/, and compares the closed bars of a FIXED window that every
response covers (so a moving 60-day start cannot look like a revision). Reports, per pair of responses, how many bars
differ in open, high, low, close and volume, and the largest difference in index points.
Run: python -m research.article15.yahoo_versions [--ticker MNQZ26.CME] [--n 8]
"""
import argparse
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "live" / "yahoo_versions"
URL = "https://{host}.finance.yahoo.com/v8/finance/chart/{t}?range=60d&interval=15m"


def frame(payload):
    r = payload["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")},
                      index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).astype(float)
    return df, pd.Timestamp(r["meta"]["regularMarketTime"], unit="s", tz="UTC")


def compare(frames, start, end):
    """Pairwise differences of bars with open in [start, end) that are closed in both responses and non-NaN in both."""
    base, _ = frames[0]
    rows = []
    for k, (df, _) in enumerate(frames[1:], 1):
        com = base.index.intersection(df.index)
        com = com[(com >= start) & (com < end)]
        a, b = base.loc[com], df.loc[com]
        ok = a.close.notna() & b.close.notna()
        a, b = a[ok], b[ok]
        row = {"response": k, "bars compared": len(a)}
        for c in ("open", "high", "low", "close", "volume"):
            d = (a[c] - b[c]).abs()
            row[f"{c} differs"] = int((d > 0).sum())
            row[f"{c} max abs diff"] = float(d.max()) if len(d) else 0.0
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ticker", default="MNQZ26.CME")
    a.add_argument("--n", type=int, default=8)
    args = a.parse_args()
    out = RAW / f"{datetime.now(timezone.utc):%Y%m%d_%H%M%S}_{args.ticker}"
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    for i in range(args.n):
        host = ("query1", "query2")[i % 2]
        req = urllib.request.Request(URL.format(host=host, t=args.ticker), headers={"User-Agent": "Mozilla/5.0"})
        recv = datetime.now(timezone.utc)
        body = urllib.request.urlopen(req, timeout=30).read()
        (out / f"{i:02d}_{host}_{recv:%Y%m%dT%H%M%S}Z.json").write_bytes(body)
        frames.append(frame(json.loads(body)))
        time.sleep(3)
    first = max(df.index.min() for df, _ in frames).ceil("D")
    end = min(t for _, t in frames).floor("D")          # whole UTC days, all closed long before the data time
    t = compare(frames, first, end)
    print(f"{args.ticker}: window {first} -> {end}, raw in {out}")
    print(t.to_string(index=False))
    (out / "comparison.csv").write_text(t.to_csv(index=False), encoding="utf-8")


if __name__ == "__main__":
    main()
