"""Order-flow input: taker buy volume per M15 bar, rebuilt from the raw kline files already on disk.
Run: python -m lab.data.flow -> data/processed/{SYMBOL}_flow_15m.parquet (columns volume, taker_buy_volume).
"""
import pandas as pd

from lab.data.download import collect_klines
from lab.data.quality import check_candles
from lab.data.store import load, save_processed

SYMBOLS = ["BTCUSDT"]  # active scope is BTC only; ETH/SOL flow builds are legacy (research/INDEX.md)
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


def build_bars_5m(symbol, today=TODAY):
    """M5 OHLCV + taker buy volume (article 14 entry timeframe). Every three M5 bars must add up to the M15 volume the
    other studies use; quality issues are returned, not fixed."""
    notes = []
    raw = collect_klines(symbol, "5m", "klines", START, today, notes)
    raw = raw[~raw.index.duplicated(keep="first")]
    bars = raw[["open", "high", "low", "close", "volume", "taker_buy_volume"]]
    if bars.taker_buy_volume.isna().any() or (bars.taker_buy_volume > bars.volume + 1e-9).any():
        raise ValueError(f"{symbol}: taker buy volume missing or above total volume")
    m15 = load(f"{symbol}_last_15m").volume
    agg = bars.volume.resample("15min").sum().reindex(m15.index)
    off = (agg - m15).abs() > 1e-6 * m15.abs().clip(lower=1)
    notes.append(f"{symbol} 5m: {len(bars)} bars, {int(off.sum())} M15 bars where the M5 volumes do not add up")
    notes += [f"quality {k}: {v}" for k, v in check_candles(bars, "5min").check.value_counts().items()]
    save_processed(bars, f"{symbol}_flow_5m")
    return notes


if __name__ == "__main__":
    import sys
    if "--m5" in sys.argv:
        print(build_bars_5m("BTCUSDT"))
    else:
        for s in SYMBOLS:
            print(s, build_flow(s))
