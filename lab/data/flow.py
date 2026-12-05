"""Order-flow input: taker buy volume per M15 bar, rebuilt from the raw kline files already on disk.
Run: python -m lab.data.flow -> data/processed/{SYMBOL}_flow_15m.parquet (columns volume, taker_buy_volume).
"""
import pandas as pd

from lab.data.download import collect_klines
from lab.data.store import load, save_processed

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
START = "2021-01-01"
TODAY = pd.Timestamp("2026-12-03", tz="UTC")   # same cut as the price download, so every raw file is reused


def build_flow(symbol, today=TODAY):
    notes = []
    raw = collect_klines(symbol, "15m", "klines", START, today, notes)
    raw = raw[~raw.index.duplicated(keep="first")]
    price = load(f"{symbol}_last_15m")
    # the volume must be the very bars the backtests used, else the flow is misaligned
    pd.testing.assert_series_equal(raw.volume.reindex(price.index), price.volume, check_names=False)
    flow = raw[["volume", "taker_buy_volume"]]
    if flow.taker_buy_volume.isna().any() or (flow.taker_buy_volume > flow.volume + 1e-9).any():
        raise ValueError(f"{symbol}: taker buy volume missing or above total volume")
    save_processed(flow, f"{symbol}_flow_15m")
    return notes


if __name__ == "__main__":
    for s in SYMBOLS:
        print(s, build_flow(s))
