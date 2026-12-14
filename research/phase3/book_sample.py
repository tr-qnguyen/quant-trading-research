"""Sample the public Binance USD-M order book (GET /fapi/v1/depth, no key) to measure spread and the cost of walking
the book. Raw responses are appended verbatim (one JSON line per snapshot, with local receive time) to a new raw folder.

Run: python -m research.phase3.book_sample --minutes 20 --every 30
"""
import argparse
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "binance_api" / "book_sample_20261210"
URL = "https://fapi.binance.com/fapi/v1/depth?symbol={}&limit=50"
SYMBOLS = ("QQQUSDT", "BTCUSDT")


def sample(minutes, every):
    RAW.mkdir(parents=True, exist_ok=True)
    end = time.time() + minutes * 60
    with (RAW / "depth.jsonl").open("a", encoding="utf-8") as f:
        while time.time() < end:
            for s in SYMBOLS:
                try:
                    with urllib.request.urlopen(URL.format(s), timeout=20) as r:
                        body = r.read().decode()
                    f.write(json.dumps({"symbol": s, "recv_utc": pd.Timestamp.now(tz="UTC").isoformat(),
                                        "body": json.loads(body)}) + "\n")
                    f.flush()
                except OSError as e:
                    f.write(json.dumps({"symbol": s, "recv_utc": pd.Timestamp.now(tz="UTC").isoformat(),
                                        "error": str(e)}) + "\n")
            time.sleep(every)


def walk_cost(levels, notional):
    """Average fill price vs the best price, in bp, for a market order of `notional` quote currency through `levels`
    [[price, qty], ...] (best first). NaN if the book shown is too thin."""
    left, cost_q, qty = notional, 0.0, 0.0
    for p, q in levels:
        take = min(left, p * q)
        cost_q += take
        qty += take / p
        left -= take
        if left <= 1e-9:
            return abs(cost_q / qty / levels[0][0] - 1) * 1e4
    return np.nan


def summarize(path=RAW / "depth.jsonl", notionals=(200, 2000, 20000)):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        x = json.loads(line)
        if "body" not in x:
            continue
        b = [[float(p), float(q)] for p, q in x["body"]["bids"]]
        a = [[float(p), float(q)] for p, q in x["body"]["asks"]]
        mid = (b[0][0] + a[0][0]) / 2
        row = {"symbol": x["symbol"], "t": x["recv_utc"], "spread_bp": (a[0][0] - b[0][0]) / mid * 1e4,
               "depth10bp_usd": sum(p * q for p, q in a if p <= mid * 1.001) + sum(p * q for p, q in b if p >= mid * 0.999)}
        for n in notionals:
            row[f"buy_{n}_bp_vs_mid"] = (a[0][0] / mid - 1) * 1e4 + walk_cost(a, n)
            row[f"sell_{n}_bp_vs_mid"] = (1 - b[0][0] / mid) * 1e4 + walk_cost(b, n)
        rows.append(row)
    df = pd.DataFrame(rows)
    errors = sum("error" in json.loads(l) for l in path.read_text(encoding="utf-8").splitlines())
    return df, errors


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--every", type=float, default=30)
    a = ap.parse_args()
    sample(a.minutes, a.every)
