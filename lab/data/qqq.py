"""QQQ ETF daily data from Yahoo (since 1999), cross-checked against the Nasdaq-100 index (^NDX) that QQQ tracks.

Stooq (blocks automated downloads), Nasdaq.com (403 anti-bot), FRED (no response) were tried on 2026-12-03 and are unusable.

Three price series (SPEC section 3):
- open/high/low/close: SPLIT-adjusted only (continuous price series, dividends not added back) — Yahoo `close`.
- close_raw: actual traded price = close multiplied back by the splits that happened AFTER that day.
- close_adj: split + dividend adjusted (total return) — Yahoo `adjclose`.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.binance import _get

NY = "America/New_York"
YAHOO = ("https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
         "?period1=915148800&period2={end}&interval=1d&events=div%2Csplit")  # period1 = 1999-01-01


def fetch_raw(url, dest):
    """Download JSON to dest (data/raw), never overwriting. Return the parsed content."""
    dest = Path(dest)
    if not dest.exists():
        data = _get(url)
        if not data:
            raise RuntimeError(f"Could not download {url}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return json.loads(dest.read_bytes())


def _close_time(dates):
    """Trading date -> 16:00 New York -> UTC (the close is only known from this moment)."""
    local = pd.to_datetime(pd.Series(dates)).dt.normalize() + pd.Timedelta(hours=16)
    return pd.DatetimeIndex(local.dt.tz_localize(NY).dt.tz_convert("UTC"), name="close_time")


def _ny_dates(unix_seconds):
    return pd.to_datetime(pd.Series(unix_seconds, dtype="int64"), unit="s", utc=True).dt.tz_convert(NY).dt.date


def parse_yahoo(raw):
    """Yahoo chart JSON -> (prices, dividends, splits).

    prices: indexed by close_time, columns open, high, low, close, volume, close_raw, close_adj (float64).
    dividends: Series indexed by close_time of the ex-date, value in USD per share.
    splits: Series indexed by close_time of the effective date, value = ratio (2.0 for a 2:1 split).
    """
    r = raw["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close", "volume"]}, dtype="float64")
    df["close_adj"] = np.asarray(r["indicators"]["adjclose"][0]["adjclose"], dtype="float64")
    df.index = _close_time(_ny_dates(r["timestamp"]))
    ev = r.get("events", {})
    div = ev.get("dividends", {}).values()
    dividends = pd.Series([d["amount"] for d in div], index=_close_time(_ny_dates([d["date"] for d in div])),
                          dtype="float64", name="dividend").sort_index()
    sp = ev.get("splits", {}).values()
    splits = pd.Series([s["numerator"] / s["denominator"] for s in sp],
                       index=_close_time(_ny_dates([s["date"] for s in sp])), dtype="float64", name="split").sort_index()
    df["close_raw"] = df["close"] * split_factor(df.index, splits)
    return df[["open", "high", "low", "close", "volume", "close_raw", "close_adj"]], dividends, splits


def split_factor(index, splits):
    """Factor from split-adjusted to actual price: product of split ratios effective AFTER time t."""
    f = np.ones(len(index))
    for t, ratio in splits.items():
        f[index < t] *= ratio
    return f


def adjust_for_dividends(close, dividends):
    """Compute dividend-adjusted prices ourselves (CRSP/Yahoo method) to verify Yahoo's close_adj.

    For each ex-date e with dividend D: every price BEFORE e is multiplied by (1 − D / close of the session before e).
    Why: on the ex-date the price drops by about D as the dividend is paid out; this factor removes that drop
    so the series reflects total return (price + reinvested dividends).
    """
    f = np.ones(len(close))
    for e, d in dividends.items():
        before = close.index < e
        if before.any():
            f[before] *= 1 - d / close[before].iloc[-1]
    return close * f
