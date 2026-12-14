"""Run all of Module 1: download -> normalize -> save Parquet -> check -> report.

    python -m lab.data.download                         # everything per CONFIG
    python -m lab.data.download --symbol BTCUSDT --interval 1h --start 2021-01-01
"""
import argparse
import sys

import pandas as pd

from lab.data import binance, qqq, quality
from lab.data.store import HOLDOUT_FILE, ROOT, lock_holdout, save_processed
from lab.data.us_calendar import us_session

CONFIG = {
    "symbol": "BTCUSDT",
    "intervals": ["15m", "1h", "4h", "1d"],
    "start": "2021-01-01",
    "qqqusdt": {"symbol": "QQQUSDT", "interval": "1h", "start": "2026-04-01"},  # listed 2026-04-06
    "compare_month": "2024-06",  # sample month to cross-check vision vs API
    "tol_sources": 1e-9,
    "tol_last_mark": 0.01,
    "outlier_z": 10.0,
    "tol_qqq_vs_ndx": 0.01,    # QQQ vs NDX daily return gap > 1% -> suspect bad data
    "tol_qqq_adj": 1e-3,       # Yahoo close_adj vs our own computation
}
FREQ = {"5m": "5min", "15m": "15min", "1h": "1h", "4h": "4h", "1d": "1D"}
RAW_VISION = ROOT / "data" / "raw" / "binance_vision"
RAW_API = ROOT / "data" / "raw" / "binance_api"
RAW_YAHOO = ROOT / "data" / "raw" / "yahoo"
REPORT = ROOT / "research" / "data_quality" / "data_quality.md"


def periods(start, today):
    """Monthly files for complete months, daily files for the current month (through yesterday).

    Return a list of (freq, period, start, end) — [start, end) is used when falling back to the API.
    """
    month0 = today.replace(day=1)
    out = [("monthly", m.strftime("%Y-%m"), m, m + pd.DateOffset(months=1))
           for m in pd.date_range(pd.Timestamp(start, tz="UTC").replace(day=1), month0, freq="MS", inclusive="left")]
    out += [("daily", d.strftime("%Y-%m-%d"), d, d + pd.Timedelta(days=1))
            for d in pd.date_range(month0, today, freq="D", inclusive="left")]
    return out


def collect_klines(symbol, interval, kind, start, today, notes):
    """Assemble klines from vision; periods vision does not have yet come from the API (noted)."""
    has_volume = kind == "klines"
    parts = []
    for freq, period, p0, p1 in periods(start, today):
        path = binance.download_raw(binance.vision_url(kind, symbol, interval, period, freq), RAW_VISION)
        if path:
            parts.append(binance.parse_klines(path, has_volume))
            continue
        api = binance.fetch_klines_api(symbol, interval, p0, p1, "last" if has_volume else "mark", RAW_API)
        if len(api):
            notes.append(f"{symbol} {kind} {interval} {period}: not on vision → API ({len(api)} bars)")
            parts.append(api)
    df = pd.concat(parts)
    # Vision files sometimes miss days while the exchange was live -> fill those days from the API (second source), noted.
    freq = FREQ[interval]
    missing = pd.date_range(df.index.min(), df.index.max(), freq=freq).difference(df.index)
    for day in missing.floor("D").unique():
        api = binance.fetch_klines_api(symbol, interval, day, day + pd.Timedelta(days=1),
                                       "last" if has_volume else "mark", RAW_API)
        api = api[api.index.isin(missing)]
        if len(api):
            notes.append(f"{symbol} {kind} {interval} {day:%Y-%m-%d}: vision missing {len(api)} bars → filled from API")
            parts.append(api)
    # sort so filled bars land in place; no dedup: quality checks must still see duplicates
    return pd.concat(parts).sort_index(kind="stable")


def collect_funding(symbol, start, today, tol, notes):
    """rate: vision (API when missing). mark_price: API only. Cross-check rate between the two sources."""
    parts = []
    for freq, period, *_ in periods(start, today):
        if freq == "monthly":  # vision only has monthly funding files
            path = binance.download_raw(binance.vision_url("fundingRate", symbol, None, period), RAW_VISION)
            if path:
                parts.append(binance.parse_funding_vision(path))
    vision = pd.concat(parts)
    api = binance.fetch_funding_api(symbol, pd.Timestamp(start, tz="UTC"), today, RAW_API)  # cut at end of yesterday, same as klines
    issues = quality.compare_sources(vision[["rate"]], api[["rate"]].loc[: vision.index.max()], tol, ("vision", "api"))
    out = vision.join(api, how="outer", suffixes=("", "_api"))
    out["rate"] = out["rate"].fillna(out["rate_api"])
    n_api = int(out["interval_hours"].isna().sum())
    if n_api:
        notes.append(f"{symbol} funding: {n_api} newest rows only on the API (vision has no file for this month yet)")
    return out[["rate", "mark_price", "interval_hours"]], issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--symbol")
    ap.add_argument("--interval")
    ap.add_argument("--start")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console defaults to cp1252, which cannot print some symbols
    cfg = dict(CONFIG, **{k: v for k, v in {"symbol": args.symbol, "start": args.start}.items() if v})
    if args.interval:
        cfg["intervals"] = [args.interval]

    now = pd.Timestamp.now(tz="UTC")
    today = now.floor("D")
    if not HOLDOUT_FILE.exists():
        print("Holdout locked from", lock_holdout(now))
    sym, sections, notes = cfg["symbol"], {}, []

    # 1. Last + mark klines
    for itv in cfg["intervals"]:
        print(f"{sym} {itv} ...", flush=True)
        last = collect_klines(sym, itv, "klines", cfg["start"], today, notes)
        mark = collect_klines(sym, itv, "markPriceKlines", cfg["start"], today, notes)
        save_processed(last, f"{sym}_last_{itv}")
        save_processed(mark, f"{sym}_mark_{itv}")
        sections[f"{sym}_last_{itv}"] = (last, quality.check_candles(last, FREQ[itv], cfg["outlier_z"]))
        sections[f"{sym}_mark_{itv}"] = (mark, quality.check_candles(mark, FREQ[itv], cfg["outlier_z"]))
        sections[f"{sym} last vs mark {itv}"] = (None, quality.compare_last_mark(last, mark, cfg["tol_last_mark"]))

    # 2. Funding + fundingInfo
    print(f"{sym} funding ...", flush=True)
    funding, rate_issues = collect_funding(sym, cfg["start"], today, cfg["tol_sources"], notes)
    save_processed(funding, f"{sym}_funding")
    sections[f"{sym}_funding"] = (funding, quality.check_funding(funding))
    sections[f"{sym} funding rate: vision vs API"] = (None, rate_issues)
    info = binance.fetch_funding_info(RAW_API, today.strftime("%Y-%m-%d"))
    notes.append(f"fundingInfo ({today:%Y-%m-%d}): {sym} = "
                 + (f"{info.loc[sym, 'interval_hours']} hours" if sym in info.index
                    else "not listed → using the Binance default interval"))

    # 3. Source cross-check: one sample month, vision vs API
    m0 = pd.Timestamp(cfg["compare_month"] + "-01", tz="UTC")
    vis = binance.parse_klines(binance.download_raw(binance.vision_url("klines", sym, "1h", cfg["compare_month"]), RAW_VISION))
    api = binance.fetch_klines_api(sym, "1h", m0, m0 + pd.DateOffset(months=1), "last", RAW_API)
    sections[f"{sym} 1h {cfg['compare_month']}: vision vs API"] = (
        None, quality.compare_sources(vis, api, cfg["tol_sources"], ("vision", "api")))

    if sym != CONFIG["symbol"]:  # extra crypto symbols: own report, no QQQ refresh
        report = REPORT.with_name(f"data_quality_{sym}.md")
        quality.write_report(sections, report, notes)
        print("Done. Report:", report)
        return

    # 4. QQQUSDT 1h + us_session
    q = cfg["qqqusdt"]
    print(f"{q['symbol']} {q['interval']} ...", flush=True)
    qq = collect_klines(q["symbol"], q["interval"], "klines", q["start"], today, notes)
    qq["us_session"] = us_session(qq.index)
    save_processed(qq, f"{q['symbol']}_last_{q['interval']}")
    sections[f"{q['symbol']}_last_{q['interval']}"] = (qq, quality.check_candles(qq, FREQ[q["interval"]], cfg["outlier_z"]))

    # 5. QQQ ETF from Yahoo, cross-checked against the Nasdaq-100 index (^NDX) that QQQ tracks.
    print("QQQ ...", flush=True)
    d, end = today.strftime("%Y-%m-%d"), int(now.timestamp())
    etf, divs, splits = qqq.parse_yahoo(qqq.fetch_raw(qqq.YAHOO.format(ticker="QQQ", end=end),
                                                      RAW_YAHOO / f"QQQ_chart_{d}.json"))
    ndx = qqq.parse_yahoo(qqq.fetch_raw(qqq.YAHOO.format(ticker="%5ENDX", end=end),
                                        RAW_YAHOO / f"NDX_chart_{d}.json"))[0]
    save_processed(etf, "QQQ_1d")
    sections["QQQ_1d"] = (etf, quality.check_candles(etf, None, cfg["outlier_z"]))
    sections["QQQ vs ^NDX index (daily returns)"] = (None, quality.compare_returns(
        etf["close"], ndx["close"], cfg["tol_qqq_vs_ndx"], ("QQQ", "NDX")))
    sections["QQQ: Yahoo close_adj vs computed from dividends"] = (None, quality.compare_sources(
        etf[["close_adj"]], qqq.adjust_for_dividends(etf["close"], divs).rename("close_adj").to_frame(),
        cfg["tol_qqq_adj"], ("yahoo", "tu_tinh")))
    notes.append(f"QQQ: source Yahoo chart API (raw: QQQ_chart_{d}.json), cross-checked with ^NDX ({len(ndx)} sessions). Splits: "
                 + ", ".join(f"{t:%Y-%m-%d} {r:g}:1" for t, r in splits.items())
                 + f"; {len(divs)} dividends. close = split-adjusted; close_raw = actual traded price; "
                 "close_adj = split + dividend adjusted. No gap check (no US holiday calendar before 2026). "
                 "Stooq/Nasdaq.com/FRED could not be downloaded automatically on 2026-12-03.")

    quality.write_report(sections, REPORT, notes)
    print("Done. Report:", REPORT)
    for n in notes:
        print(" -", n)


if __name__ == "__main__":
    main()
