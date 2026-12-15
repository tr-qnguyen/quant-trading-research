"""Known data issues: classification and measured impact (report only, data NOT modified, no trial logged).

Run: python -m research.data_quality.known_issues  -> research/data_quality/known_issues_<UTC date>.md
1. BTCUSDT mark 15m is missing the 2023-11-10 03:45 bar (absent in the Binance vision monthly file as well).
2. BTCUSDT funding mark_price is empty before 2023-10-31 (Binance API returns "" for old events).
3. Stored history per instrument through the data gate (lab/data/gate.py) on the stored files.
"""
import glob
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import gate
from lab.data.store import load

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAP = pd.Timestamp("2023-11-10 03:45", tz="UTC")
VISION = ROOT / "data/raw/binance_vision/futures/um/monthly/markPriceKlines/BTCUSDT/15m/BTCUSDT-15m-2023-11.zip"


def in_vision_file(t, path=VISION):
    """Is the bar open time t in the raw monthly vision zip (first column = open time in ms)?"""
    with zipfile.ZipFile(path) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0])
    ms = pd.to_numeric(raw[0], errors="coerce").dropna().astype("int64")
    return int(t.timestamp() * 1000) in set(ms)


def mark_gap_trades(trades_dir=ROOT / "research/trades"):
    """Trades whose engine output counts bars without mark data, and whether any of them exited inside the gap bar."""
    rows = []
    for p in sorted(glob.glob(str(trades_dir / "*.parquet"))):
        t = pd.read_parquet(p)
        if "mark_missing_bars" not in t or not (t.mark_missing_bars > 0).any():
            continue
        a = t[t.mark_missing_bars > 0]
        ex = pd.to_datetime(a.exit_time, utc=True)
        en = pd.to_datetime(a.entry_time, utc=True)
        rows.append({"trial": Path(p).stem.split("_")[0], "trades": len(t), "affected": len(a),
                     "span_btc_gap": int(((en <= GAP) & (ex > GAP)).sum()),
                     "exit_in_gap_bar": int(((ex >= GAP) & (ex < GAP + pd.Timedelta("15min"))).sum())})
    return pd.DataFrame(rows)


def funding_fallback_error(funding, mark):
    """Where the true funding mark_price exists, how far is the fallback (open of the mark 15m bar containing the
    funding time) from it? Cost error per event = rate x (fallback / true - 1), as a fraction of notional."""
    f = funding.dropna(subset=["mark_price"])
    pos = mark.index.searchsorted(f.index, side="right") - 1
    fb = pd.Series(mark.open.to_numpy()[pos], index=f.index)
    rel = (fb / f.mark_price - 1).abs()
    cost = (f.rate * (fb / f.mark_price - 1)).abs()
    return {"events": len(f), "rel_median": rel.median(), "rel_p99": rel.quantile(0.99), "rel_max": rel.max(),
            "cost_max": cost.max(), "cost_sum": cost.sum()}


def stored_gate(name, symbol, min_days):
    b = load(name, include_holdout=True)[["open", "high", "low", "close"]]
    end = b.index[-1] + pd.Timedelta("15min")
    r = gate.check_bars(b, end, symbol, mark_price=None, min_days=min_days)
    keep = [x for x in r["checks"] if x["check"] not in ("freshness", "source_consistency")]
    return b, gate.worst(x["status"] for x in keep), keep


def main():
    now = pd.Timestamp.now(tz="UTC")
    mark = load("BTCUSDT_mark_15m", include_holdout=True)
    last = load("BTCUSDT_last_15m", include_holdout=True)
    fund = load("BTCUSDT_funding", include_holdout=True)
    trades = mark_gap_trades()
    fe = funding_fallback_error(fund, mark)
    pre = fund[fund.mark_price.isna() & (fund.index < "2023-10-31")]
    lb = last.loc[GAP]
    nb = mark.loc[GAP - pd.Timedelta("15min"):GAP + pd.Timedelta("15min")]
    L = [f"# Known data issues — classification and impact ({now:%Y-%m-%d %H:%M} UTC)", "",
         "Report only: no data is changed, filled or interpolated. Script: `research/data_quality/known_issues.py`.", "",
         "## 1. BTCUSDT mark price 15m: one missing bar", "",
         f"- Bar: {GAP:%Y-%m-%d %H:%M} UTC. In the raw Binance vision file: **{'yes' if in_vision_file(GAP) else 'no'}** "
         "→ class: **source gap** (the exchange never published it), not a download error. Not fillable from another source.",
         f"- Last-price bar exists: O/H/L/C {lb.open:.1f}/{lb.high:.1f}/{lb.low:.1f}/{lb.close:.1f}; neighbouring mark "
         f"bars close {', '.join(f'{x:.1f}' for x in nb.close)}.",
         "- Engine rule (lab/backtest/engine.py, documented since v0.2): a bar without mark data triggers stops and "
         "liquidation on the last price and is counted in `mark_missing_bars`. No value is invented.",
         f"- Trade logs with a counted mark-less bar: {len(trades)} trials, {int(trades.affected.sum()) if len(trades) else 0} "
         f"trades; trades that **exited inside the gap bar: {int(trades.exit_in_gap_bar.sum()) if len(trades) else 0}**. "
         "A trade that only held through the bar had its stop checked on last instead of mark for 15 minutes.",
         "- Impact: stop simulation — at most one 15-minute bar per trade judged on last price; outcome changes only if "
         "the stop lay between the last-price and the (unknown) mark-price extremes of that bar. Liquidation simulation: "
         "same bar, same rule. Board and articles 17–23: not affected (they use last-price 15m bars only).", ""]
    if len(trades):
        L += ["Trials are not all BTC: a trade can also count mark-less bars of ETH / SOL files. `held through the BTC "
              "gap` = entry at or before 2023-11-10 03:45 and exit after it.", "",
              "| trial | trades | with a mark-less bar | held through the BTC gap | exit in gap bar |", "|---|---|---|---|---|"]
        L += [f"| {r.trial} | {r.trades} | {r.affected} | {r.span_btc_gap} | {r.exit_in_gap_bar} |" for r in trades.itertuples()]
        L.append("")
    L += ["## 2. BTCUSDT funding mark_price empty before 2023-10-31", "",
          f"- Events without mark_price before 2023-10-31: {len(pre)} ({pre.index.min():%Y-%m-%d} → {pre.index.max():%Y-%m-%d}). "
          "Class: **API limitation** (Binance returns an empty string for old events); funding **rate is complete**.",
          "- Engine rule (owner-approved, SPEC §9): missing funding mark price → open of the mark 15m bar containing the "
          "funding time.",
          f"- Measured on the {fe['events']} events that do have the true mark price: |fallback / true − 1| median "
          f"{fe['rel_median']:.4%}, 99th pct {fe['rel_p99']:.4%}, max {fe['rel_max']:.4%}. Funding cost error per event "
          f"(rate × that) max {fe['cost_max']:.2e} of notional; summed over all {fe['events']} events {fe['cost_sum']:.2e}.",
          "- Impact: funding cost in backtests before 2023-10-31 — immaterial at this size (also measured per strategy in "
          "research/h1r/h1r_funding_precision_audit.md). Stop / liquidation simulation: not affected (they use mark klines, "
          "not the funding file).",
          f"- Separate: interval_hours is empty on {int(fund.interval_hours.isna().sum())} events "
          f"({fund[fund.interval_hours.isna()].index.min():%Y-%m-%d} → {fund[fund.interval_hours.isna()].index.max():%Y-%m-%d}), "
          "the newest ones not yet in fundingInfo history; the engine uses fundingTime spacing, not this column.", "",
          "## 3. Stored history through the data gate", "",
          "Freshness and source consistency are judged live by the board (it appends API bars to these files); here "
          "every other check runs on the stored file.", "",
          "| dataset | rows | first | last | status | checks not HEALTHY |", "|---|---|---|---|---|---|"]
    for name, sym, days in (("BTCUSDT_last_15m", "BTCUSDT", 365), ("BTCUSDT_mark_15m", "BTCUSDT", 365),
                            ("XAUUSDT_last_15m", "XAUUSDT", 90), ("QQQUSDT_last_15m", "QQQUSDT", 90)):
        b, st, ch = stored_gate(name, sym, days)
        bad = "; ".join(f"{x['check']}: {x['detail']}" for x in ch if x["status"] != gate.HEALTHY) or "–"
        L.append(f"| {name} | {len(b)} | {b.index[0]:%Y-%m-%d %H:%M} | {b.index[-1]:%Y-%m-%d %H:%M} | {st} | {bad} |")
    L += ["", "BTCUSDT_mark_15m is INVALID under the strict gate because of the single source gap of section 1. It is "
          "not fed to the board; the backtest engine may use it only through the documented per-bar rule (stop on "
          "last price for that bar, counted). The gate does not override that rule and does not fill the bar.",
          "", "Gold long history (XAUUSD_duka_1h, Dukascopy spot, weekends closed) is a different instrument from the "
          "XAUUSDT perp; its report is research/data_quality/dukascopy_xau_qqq.md."]
    out = HERE / f"known_issues_{now:%Y%m%d}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("report:", out)


if __name__ == "__main__":
    main()
