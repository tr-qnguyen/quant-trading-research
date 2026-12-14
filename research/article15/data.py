"""Raw data for article 15 (research/asset_data_model_review.md). Every download is saved once under data/raw/ and
never overwritten; re-runs read the saved file (pass the same `day`).

- GLD (SPDR Gold Shares ETF) daily from Yahoo: long-history gold proxy (no roll, NYSE sessions).
- XAUUSDT perp 1d and 15m from the Binance USD-M API since listing (the dashboard's gold series).
- Independent cross-checks (different providers): FRED SP500 / NASDAQ100 closes, Coinbase BTC-USD daily,
  Kraken PAXGUSD daily (gold-backed token, 24/7).
"""
import json
import urllib.request
from pathlib import Path

import pandas as pd

from lab.data import binance, qqq

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
DAY = "2026-12-07"
END = pd.Timestamp("2026-12-07 17:00", tz="UTC")            # fixed cut: reproducible API pages


def _get(url):
    # generic browser agent: some providers (Coinbase, FRED) reject unknown agents
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                                               "Accept": "application/json, text/plain, */*"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def _save_once(url, dest):
    dest = Path(dest)
    if not dest.exists():
        data = _get(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return dest


def gld(day=DAY):
    raw = qqq.fetch_raw(qqq.YAHOO.format(ticker="GLD", end=int(END.timestamp())), RAW / "yahoo" / f"GLD_chart_{day}.json")
    prices, divs, splits = qqq.parse_yahoo(raw)
    return prices, divs, splits


def xau(interval):
    """XAUUSDT klines since listing (2025-12-11) up to END, open-time index (UTC)."""
    return binance.fetch_klines_api("XAUUSDT", interval, pd.Timestamp("2025-12-01", tz="UTC"), END, "last",
                                    RAW / "binance_api" / "article15")


def fred(series_id, day=DAY):
    p = _save_once(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}", RAW / "crosscheck" / f"FRED_{series_id}_{day}.csv")
    df = pd.read_csv(p)
    s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    return pd.Series(s.to_numpy(), index=pd.to_datetime(df.iloc[:, 0]).dt.date, name=series_id).dropna()


def coinbase_btc(day=DAY, start="2021-01-01"):
    """Coinbase Exchange BTC-USD daily candles (UTC days), 300 per request: [time, low, high, open, close, volume]."""
    rows, t, last = [], pd.Timestamp(start, tz="UTC"), END.floor("D") - pd.Timedelta(days=1)   # last closed UTC day
    while t <= last:
        e = min(t + pd.Timedelta(days=299), last)
        url = (f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400"
               f"&start={t:%Y-%m-%dT%H:%M:%SZ}&end={e:%Y-%m-%dT%H:%M:%SZ}")
        p = _save_once(url, RAW / "crosscheck" / f"coinbase_BTC-USD_1d_{t:%Y%m%d}_{day}.json")
        rows += json.loads(p.read_bytes())
        t = e + pd.Timedelta(days=1)
    df = pd.DataFrame(rows, columns=["time", "low", "high", "open", "close", "volume"]).drop_duplicates("time")
    df.index = pd.to_datetime(df.time, unit="s", utc=True)
    return df.sort_index()[["open", "high", "low", "close"]]


def kraken_paxg(day=DAY):
    p = _save_once("https://api.kraken.com/0/public/OHLC?pair=PAXGUSD&interval=1440",
                   RAW / "crosscheck" / f"kraken_PAXGUSD_1d_{day}.json")
    res = json.loads(p.read_bytes())["result"]
    key = [k for k in res if k != "last"][0]
    df = pd.DataFrame(res[key], columns=["time", "open", "high", "low", "close", "vwap", "volume", "count"])
    df.index = pd.to_datetime(df.time, unit="s", utc=True)
    return df[["open", "high", "low", "close"]].astype(float)
