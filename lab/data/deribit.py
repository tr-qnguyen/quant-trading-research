"""Deribit BTC DVOL (30-day implied volatility index, % annualised) from the public API, no key needed.

Each response page is saved verbatim under raw_dir before use (data/raw is immutable). Candles are stamped at their
open: the close of the candle stamped s is known only from s + resolution.
"""
import json
import urllib.parse
from pathlib import Path

import pandas as pd

from lab.data import binance

API = "https://www.deribit.com/api/v2/public/get_volatility_index_data"


def parse_pages(pages):
    """Pages of [[ms, open, high, low, close], ...] -> DataFrame indexed by candle open (UTC), sorted, unique."""
    rows = [r for page in pages for r in page["result"]["data"]]
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close"])
    df.index = pd.to_datetime(df.pop("t"), unit="ms", utc=True)
    df.index.name = "open_time"
    return df[~df.index.duplicated()].sort_index()


def fetch_dvol(start, end, raw_dir, resolution=3600, currency="BTC"):
    """All candles with open time in [start, end]. The API returns the latest 1 000 of the range and a continuation
    (an earlier end) until the range is covered."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    s, e = binance._ms(start), binance._ms(end)
    pages = []
    while e is not None and e >= s:
        q = {"currency": currency, "start_timestamp": s, "end_timestamp": e, "resolution": resolution}
        dest = raw_dir / f"dvol_{currency}_{resolution}_{s}_{e}.json"
        if not dest.exists():
            dest.write_bytes(binance._get(f"{API}?{urllib.parse.urlencode(q)}"))
        page = json.loads(dest.read_bytes())
        if not page["result"]["data"]:
            break
        pages.append(page)
        e = page["result"]["continuation"]
    return parse_pages(pages) if pages else pd.DataFrame(columns=["open", "high", "low", "close"])


def known_at(dvol, times, resolution=pd.Timedelta("1h")):
    """DVOL close of the last candle closed at or before each time (NaN before the first candle)."""
    s = pd.Series(dvol.close.to_numpy(), index=dvol.index + resolution)
    return pd.merge_asof(pd.DataFrame({"t": times}), pd.DataFrame({"t": s.index, "v": s.to_numpy()}),
                         on="t", direction="backward").v.to_numpy()
