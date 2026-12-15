"""Dukascopy hourly history -> data/processed for gold (XAUUSD spot) and the QQQ ETF (QQQ.US/USD CFD), plus a quality
report. Owner approved Dukascopy as the source on 2026-12-15.
Run: python -m research.foundation.dukascopy_export [XAUUSD_duka_1h] [QQQ_duka_1h]   (no name = both)

What these series are (labels, not interchangeable with the traded instruments):
- XAUUSD_duka_1h: Dukascopy spot gold quotes. NOT the Binance XAUUSDT perp the board shows (different venue, no
  funding, weekend closed). Long history for research on gold behaviour, not for XAUUSDT execution costs.
- QQQ_duka_1h: Dukascopy CFD quotes on the QQQ ETF during US trading hours. Price level follows the traded ETF; volume
  is Dukascopy tick volume, not exchange volume. NOT the Binance QQQUSDT perp (24/7).
Columns: open, high, low, close, volume = BID side; ask_close = ASK close of the same hour (NaN when the ASK file has
no bar; never filled). Provider-filled hours (flat, volume 0) are dropped by dukascopy.load_hourly.
"""
import sys

import pandas as pd

from lab.data import quality, store
from research.foundation import dukascopy as dk

# first_valid: 2003 XAUUSD files hold one placeholder quote of 1.25 USD; real data starts 2004-01 (XAUUSD_RECOVERY.md)
SOURCES = {"XAUUSD_duka_1h": ("XAUUSD", dk.ROOT / "data" / "raw" / "dukascopy" / "xauusd_20261209", "2004-01-01"),
           "QQQ_duka_1h": ("QQQUSUSD", dk.ROOT / "data" / "raw" / "dukascopy" / "qqq_20261215", None)}
REPORT = dk.ROOT / "research" / "data_quality" / "dukascopy_xau_qqq.md"


def combine(bid, ask):
    """BID bars + ASK close on the same open_time. Hours without a BID bar are not created from ASK."""
    out = bid.copy()
    out["ask_close"] = ask["close"].reindex(bid.index)
    out.index.name = "open_time"
    out.attrs.update(bid.attrs)
    return out


def utc_day_close(h):
    """Last hourly close of each UTC day, indexed by that day (comparable with Binance 1d bars' open_time)."""
    return h["close"].groupby(h.index.floor("D")).last()


def main(names=None):
    names = names or list(SOURCES)
    sections, notes = {}, []
    for name in names:
        symbol, raw, first_valid = SOURCES[name]
        h = combine(dk.load_hourly(symbol, "BID", raw), dk.load_hourly(symbol, "ASK", raw))
        if first_valid:
            dropped = int((h.index < first_valid).sum())
            h = h[h.index >= first_valid]
            notes.append(f"{name}: {dropped} bars before {first_valid} dropped (documented provider placeholder)")
        store.save_processed(h, name)
        spread_bp = ((h["ask_close"] / h["close"] - 1) * 1e4).dropna()
        notes.append(f"{name}: {len(h)} hourly bars {h.index.min()} → {h.index.max()}, from {h.attrs['files']} BID "
                     f"files; provider-filled hours dropped {h.attrs['provider_filled_hours_dropped']}; ASK missing on "
                     f"{h['ask_close'].isna().sum()} bars; median ASK−BID spread {spread_bp.median():.1f} bp, "
                     f"negative spread on {(spread_bp < 0).sum()} bars")
        sections[name] = (h, quality.check_candles(h))   # no freq: markets close nights/weekends, gaps are expected
    if "QQQ_duka_1h" in names:
        qqq_section(sections, notes)
    if "XAUUSD_duka_1h" in names:
        gold_section(sections, notes)
    notes.append("Holdout: these files sit in data/processed and are read through lab.data.store.load(), which drops "
                 "the locked holdout period by default.")
    quality.write_report(sections, REPORT, notes)
    print(REPORT.read_text(encoding="utf-8")[:4000])


def qqq_section(sections, notes):
    qqq_h = pd.read_parquet(store.PROCESSED / "QQQ_duka_1h.parquet")
    qqq_d = dk.daily_from_hourly(qqq_h)
    yahoo = pd.read_parquet(store.PROCESSED / "QQQ_1d.parquet")
    sections["QQQ_duka daily (NYSE session) vs Yahoo QQQ close_raw"] = (
        qqq_d, quality.compare_returns(qqq_d["close"], yahoo["close_raw"], tol=0.005, names=("Dukascopy", "Yahoo")))
    common = qqq_d.index.intersection(yahoo.index)
    lvl = (qqq_d.loc[common, "close"] / yahoo.loc[common, "close_raw"] - 1).abs()
    notes.append(f"QQQ level check on {len(common)} common sessions: |Dukascopy 15:00-bar close / Yahoo close − 1| "
                 f"median {lvl.median():.3%}, 99th pct {lvl.quantile(.99):.3%} (the 15:00 NY bar closes at 16:00, the "
                 "official close is the closing auction, so small differences are expected)")


def gold_section(sections, notes):
    xau_d = utc_day_close(pd.read_parquet(store.PROCESSED / "XAUUSD_duka_1h.parquet"))
    perp = pd.read_parquet(store.PROCESSED / "XAUUSDT_last_15m.parquet")["close"]
    perp_d = perp.groupby(perp.index.floor("D")).last()
    sections["XAUUSD_duka daily vs Binance XAUUSDT perp (UTC day)"] = (
        xau_d.to_frame(), quality.compare_returns(xau_d, perp_d, tol=0.01, names=("Dukascopy", "XAUUSDT")))
    both = xau_d.index.intersection(perp_d.index)
    gap = (perp_d.loc[both] / xau_d.loc[both] - 1)
    notes.append(f"Gold level: XAUUSDT perp / Dukascopy spot − 1 on {len(both)} common UTC days: median "
                 f"{gap.median():+.3%}, range {gap.min():+.3%} .. {gap.max():+.3%} (different instruments: basis expected)")


if __name__ == "__main__":
    main(sys.argv[1:])
