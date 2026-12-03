"""QQQ ETF dữ liệu ngày từ Yahoo (từ 1999), đối chiếu với chỉ số Nasdaq-100 (^NDX) mà QQQ mô phỏng.

Stooq (chặn tải tự động), Nasdaq.com (403 chống bot), FRED (không phản hồi) đã thử ngày 2026-12-03, không dùng được.

Ba loại giá (SPEC mục 3):
- open/high/low/close: chỉ điều chỉnh SPLIT (chuỗi giá liên tục, không cộng cổ tức) — Yahoo `close`.
- close_raw: giá giao dịch thật trên sàn = close nhân ngược lại các split xảy ra SAU ngày đó.
- close_adj: điều chỉnh split + cổ tức (tổng lợi nhuận) — Yahoo `adjclose`.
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
    """Tải JSON về dest (data/raw), không ghi đè. Trả nội dung đã parse."""
    dest = Path(dest)
    if not dest.exists():
        data = _get(url)
        if not data:
            raise RuntimeError(f"Không tải được {url}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return json.loads(dest.read_bytes())


def _close_time(dates):
    """Ngày giao dịch -> 16:00 New York -> UTC (giá đóng cửa chỉ được biết từ lúc này)."""
    local = pd.to_datetime(pd.Series(dates)).dt.normalize() + pd.Timedelta(hours=16)
    return pd.DatetimeIndex(local.dt.tz_localize(NY).dt.tz_convert("UTC"), name="close_time")


def _ny_dates(unix_seconds):
    return pd.to_datetime(pd.Series(unix_seconds, dtype="int64"), unit="s", utc=True).dt.tz_convert(NY).dt.date


def parse_yahoo(raw):
    """JSON chart của Yahoo -> (giá, cổ tức, split).

    giá: index close_time, cột open, high, low, close, volume, close_raw, close_adj (float64).
    cổ tức: Series index close_time của ngày giao dịch không hưởng quyền (ex-date), giá trị USD/cổ phiếu.
    split: Series index close_time của ngày hiệu lực, giá trị = tỷ lệ (2.0 cho split 2:1).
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
    """Hệ số đổi giá đã điều chỉnh split -> giá thật: tích các tỷ lệ split có hiệu lực SAU thời điểm t."""
    f = np.ones(len(index))
    for t, ratio in splits.items():
        f[index < t] *= ratio
    return f


def adjust_for_dividends(close, dividends):
    """Tự tính giá điều chỉnh cổ tức (phương pháp CRSP/Yahoo), để kiểm tra close_adj của Yahoo.

    Với mỗi ngày ex-date e, cổ tức D: mọi giá TRƯỚC e nhân với (1 − D / close của phiên ngay trước e).
    Ý nghĩa: ngày ex-date giá giảm khoảng D vì cổ tức được tách ra; hệ số này khử bước giảm đó
    để chuỗi giá phản ánh tổng lợi nhuận (giá + cổ tức tái đầu tư).
    """
    f = np.ones(len(close))
    for e, d in dividends.items():
        before = close.index < e
        if before.any():
            f[before] *= 1 - d / close[before].iloc[-1]
    return close * f
