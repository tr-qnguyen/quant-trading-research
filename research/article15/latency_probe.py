"""Measure provider delay (research/asset_data_model_review.md, section G). Stdlib only, read-only HTTP GETs.

Every `every` seconds, for each source: local UTC clock at request and response, the provider's own data time
(Yahoo meta.regularMarketTime; Binance server time and the last kline open), and the last bar returned.
One JSON line per observation in data/raw/live/latency/<start>.jsonl (append-only raw record).
Run: python -m research.article15.latency_probe --hours 9 --every 300
"""
import argparse
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "raw" / "live" / "latency"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=1d&interval=15m"
YAHOO_TICKERS = ["NQ%3DF", "ES%3DF", "MNQZ26.CME", "MESZ26.CME", "MNQH27.CME", "MESH27.CME", "%5ENDX", "%5EGSPC", "GLD"]
BINANCE = "https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=15m&limit=2"


def now_ms():
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def probe_yahoo(t):
    sent = now_ms()
    r = get(YAHOO.format(t=t))["chart"]["result"][0]
    got = now_ms()
    m = r["meta"]
    ts = r.get("timestamp") or []
    return {"source": "yahoo", "ticker": t, "sent_ms": sent, "recv_ms": got,
            "regular_market_time_s": m.get("regularMarketTime"), "last_bar_open_s": ts[-1] if ts else None,
            "delay_field": m.get("exchangeDataDelayedBy"), "trading_period": m.get("currentTradingPeriod")}


def probe_binance(s):
    sent = now_ms()
    server = get("https://fapi.binance.com/fapi/v1/time")["serverTime"]
    k = get(BINANCE.format(s=s))
    got = now_ms()
    return {"source": "binance", "ticker": s, "sent_ms": sent, "recv_ms": got, "server_ms": server,
            "last_kline_open_ms": k[-1][0], "last_kline_close_ms": k[-1][6]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--hours", type=float, default=9)
    a.add_argument("--every", type=int, default=300)
    args = a.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{datetime.now(timezone.utc):%Y%m%d_%H%M}.jsonl"
    end = time.time() + args.hours * 3600
    while time.time() < end:
        for fn, keys in ((probe_yahoo, YAHOO_TICKERS), (probe_binance, ["BTCUSDT", "XAUUSDT"])):
            for k in keys:
                try:
                    rec = fn(k)
                except Exception as e:          # record the failure, never skip silently
                    rec = {"source": fn.__name__, "ticker": k, "sent_ms": now_ms(), "error": repr(e)[:200]}
                with path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
        time.sleep(args.every)
    print("done", path)


if __name__ == "__main__":
    main()
