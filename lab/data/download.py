"""Chạy toàn bộ Module 1: tải -> chuẩn hóa -> lưu Parquet -> kiểm tra -> báo cáo.

    python -m lab.data.download                         # mọi thứ theo CONFIG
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
    "intervals": ["1h", "4h", "1d"],
    "start": "2021-01-01",
    "qqqusdt": {"symbol": "QQQUSDT", "interval": "1h", "start": "2026-04-01"},  # niêm yết 2026-04-06
    "compare_month": "2024-06",  # tháng mẫu để đối chiếu vision vs API
    "tol_sources": 1e-9,
    "tol_last_mark": 0.01,
    "outlier_z": 10.0,
    "tol_qqq_vs_ndx": 0.01,    # lợi nhuận ngày QQQ vs NDX lệch quá 1% -> nghi sai số liệu
    "tol_qqq_adj": 1e-3,       # close_adj Yahoo vs tự tính
}
FREQ = {"15m": "15min", "1h": "1h", "4h": "4h", "1d": "1D"}
RAW_VISION = ROOT / "data" / "raw" / "binance_vision"
RAW_API = ROOT / "data" / "raw" / "binance_api"
RAW_YAHOO = ROOT / "data" / "raw" / "yahoo"
REPORT = ROOT / "research" / "data_quality.md"


def periods(start, today):
    """File tháng cho các tháng đã trọn vẹn, file ngày cho tháng đang chạy (đến hết hôm qua).

    Trả list (freq, period, bắt đầu, kết thúc) — khoảng [bắt đầu, kết thúc) dùng khi phải lấy qua API.
    """
    month0 = today.replace(day=1)
    out = [("monthly", m.strftime("%Y-%m"), m, m + pd.DateOffset(months=1))
           for m in pd.date_range(pd.Timestamp(start, tz="UTC").replace(day=1), month0, freq="MS", inclusive="left")]
    out += [("daily", d.strftime("%Y-%m-%d"), d, d + pd.Timedelta(days=1))
            for d in pd.date_range(month0, today, freq="D", inclusive="left")]
    return out


def collect_klines(symbol, interval, kind, start, today, notes):
    """Ghép nến từ vision; kỳ nào vision chưa có thì lấy qua API (ghi chú lại)."""
    has_volume = kind == "klines"
    parts = []
    for freq, period, p0, p1 in periods(start, today):
        path = binance.download_raw(binance.vision_url(kind, symbol, interval, period, freq), RAW_VISION)
        if path:
            parts.append(binance.parse_klines(path, has_volume))
            continue
        api = binance.fetch_klines_api(symbol, interval, p0, p1, "last" if has_volume else "mark", RAW_API)
        if len(api):
            notes.append(f"{symbol} {kind} {interval} {period}: không có trên vision → API ({len(api)} nến)")
            parts.append(api)
    df = pd.concat(parts)
    # File vision đôi khi thủng vài ngày dù sàn vẫn chạy -> bù ngày đó từ API (nguồn thứ hai), ghi chú lại.
    freq = FREQ[interval]
    missing = pd.date_range(df.index.min(), df.index.max(), freq=freq).difference(df.index)
    for day in missing.floor("D").unique():
        api = binance.fetch_klines_api(symbol, interval, day, day + pd.Timedelta(days=1),
                                       "last" if has_volume else "mark", RAW_API)
        api = api[api.index.isin(missing)]
        if len(api):
            notes.append(f"{symbol} {kind} {interval} {day:%Y-%m-%d}: vision thiếu {len(api)} nến → bù từ API")
            parts.append(api)
    # sort để nến bù vào đúng chỗ; không bỏ trùng: kiểm tra chất lượng vẫn thấy trùng nếu có
    return pd.concat(parts).sort_index(kind="stable")


def collect_funding(symbol, start, today, tol, notes):
    """rate: vision (thiếu thì API). mark_price: chỉ API có. Đối chiếu rate giữa hai nguồn."""
    parts = []
    for freq, period, *_ in periods(start, today):
        if freq == "monthly":  # vision chỉ có file funding theo tháng
            path = binance.download_raw(binance.vision_url("fundingRate", symbol, None, period), RAW_VISION)
            if path:
                parts.append(binance.parse_funding_vision(path))
    vision = pd.concat(parts)
    api = binance.fetch_funding_api(symbol, pd.Timestamp(start, tz="UTC"), today, RAW_API)  # cắt hết hôm qua như nến
    issues = quality.compare_sources(vision[["rate"]], api[["rate"]].loc[: vision.index.max()], tol, ("vision", "api"))
    out = vision.join(api, how="outer", suffixes=("", "_api"))
    out["rate"] = out["rate"].fillna(out["rate_api"])
    n_api = int(out["interval_hours"].isna().sum())
    if n_api:
        notes.append(f"{symbol} funding: {n_api} dòng mới nhất chỉ có trên API (vision chưa có file tháng này)")
    return out[["rate", "mark_price", "interval_hours"]], issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--symbol")
    ap.add_argument("--interval")
    ap.add_argument("--start")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252, không in được tiếng Việt
    cfg = dict(CONFIG, **{k: v for k, v in {"symbol": args.symbol, "start": args.start}.items() if v})
    if args.interval:
        cfg["intervals"] = [args.interval]

    now = pd.Timestamp.now(tz="UTC")
    today = now.floor("D")
    if not HOLDOUT_FILE.exists():
        print("Khóa holdout từ", lock_holdout(now))
    sym, sections, notes = cfg["symbol"], {}, []

    # 1. Nến last + mark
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
                 + (f"{info.loc[sym, 'interval_hours']} giờ" if sym in info.index
                    else "không có trong danh sách → đang dùng chu kỳ mặc định của Binance"))

    # 3. Đối chiếu nguồn: một tháng mẫu, vision vs API
    m0 = pd.Timestamp(cfg["compare_month"] + "-01", tz="UTC")
    vis = binance.parse_klines(binance.download_raw(binance.vision_url("klines", sym, "1h", cfg["compare_month"]), RAW_VISION))
    api = binance.fetch_klines_api(sym, "1h", m0, m0 + pd.DateOffset(months=1), "last", RAW_API)
    sections[f"{sym} 1h {cfg['compare_month']}: vision vs API"] = (
        None, quality.compare_sources(vis, api, cfg["tol_sources"], ("vision", "api")))

    # 4. QQQUSDT 1h + us_session
    q = cfg["qqqusdt"]
    print(f"{q['symbol']} {q['interval']} ...", flush=True)
    qq = collect_klines(q["symbol"], q["interval"], "klines", q["start"], today, notes)
    qq["us_session"] = us_session(qq.index)
    save_processed(qq, f"{q['symbol']}_last_{q['interval']}")
    sections[f"{q['symbol']}_last_{q['interval']}"] = (qq, quality.check_candles(qq, FREQ[q["interval"]], cfg["outlier_z"]))

    # 5. QQQ ETF từ Yahoo, đối chiếu với chỉ số Nasdaq-100 (^NDX) mà QQQ mô phỏng.
    print("QQQ ...", flush=True)
    d, end = today.strftime("%Y-%m-%d"), int(now.timestamp())
    etf, divs, splits = qqq.parse_yahoo(qqq.fetch_raw(qqq.YAHOO.format(ticker="QQQ", end=end),
                                                      RAW_YAHOO / f"QQQ_chart_{d}.json"))
    ndx = qqq.parse_yahoo(qqq.fetch_raw(qqq.YAHOO.format(ticker="%5ENDX", end=end),
                                        RAW_YAHOO / f"NDX_chart_{d}.json"))[0]
    save_processed(etf, "QQQ_1d")
    sections["QQQ_1d"] = (etf, quality.check_candles(etf, None, cfg["outlier_z"]))
    sections["QQQ vs chỉ số ^NDX (lợi nhuận ngày)"] = (None, quality.compare_returns(
        etf["close"], ndx["close"], cfg["tol_qqq_vs_ndx"], ("QQQ", "NDX")))
    sections["QQQ: close_adj Yahoo vs tự tính từ cổ tức"] = (None, quality.compare_sources(
        etf[["close_adj"]], qqq.adjust_for_dividends(etf["close"], divs).rename("close_adj").to_frame(),
        cfg["tol_qqq_adj"], ("yahoo", "tu_tinh")))
    notes.append(f"QQQ: nguồn Yahoo chart API (raw: QQQ_chart_{d}.json), đối chiếu ^NDX ({len(ndx)} phiên). Split: "
                 + ", ".join(f"{t:%Y-%m-%d} {r:g}:1" for t, r in splits.items())
                 + f"; {len(divs)} lần cổ tức. close = điều chỉnh split; close_raw = giá thật; "
                 "close_adj = split + cổ tức. Không kiểm tra gap (chưa có lịch nghỉ lễ Mỹ trước 2026). "
                 "Stooq/Nasdaq.com/FRED không tải tự động được ngày 2026-12-03.")

    quality.write_report(sections, REPORT, notes)
    print("Xong. Báo cáo:", REPORT)
    for n in notes:
        print(" -", n)


if __name__ == "__main__":
    main()
