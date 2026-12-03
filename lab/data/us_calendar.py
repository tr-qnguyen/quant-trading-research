"""Phiên giao dịch sàn Mỹ (NYSE) cho cột us_session.

Nguồn: https://www.nyse.com/markets/hours-calendars (đối chiếu 2026-12-03).
shortcut: chỉ có 2026–2027, hết 2027 phải bổ sung tay (ngoài khoảng -> báo lỗi, không đoán).
"""
from datetime import date
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")
COVERED_YEARS = {2026, 2027}

NYSE_HOLIDAYS = {
    date(2026, 1, 1): "New Year's Day",
    date(2026, 1, 19): "Martin Luther King Jr. Day",
    date(2026, 2, 16): "Washington's Birthday",
    date(2026, 4, 3): "Good Friday",
    date(2026, 5, 25): "Memorial Day",
    date(2026, 6, 19): "Juneteenth",
    date(2026, 7, 3): "Independence Day (observed)",
    date(2026, 9, 7): "Labor Day",
    date(2026, 11, 26): "Thanksgiving Day",
    date(2026, 12, 25): "Christmas Day",
    date(2027, 1, 1): "New Year's Day",
    date(2027, 1, 18): "Martin Luther King Jr. Day",
    date(2027, 2, 15): "Washington's Birthday",
    date(2027, 3, 26): "Good Friday",
    date(2027, 5, 31): "Memorial Day",
    date(2027, 6, 18): "Juneteenth (observed)",
    date(2027, 7, 5): "Independence Day (observed)",
    date(2027, 9, 6): "Labor Day",
    date(2027, 11, 25): "Thanksgiving Day",
    date(2027, 12, 24): "Christmas Day (observed)",
}

# Ngày đóng cửa sớm lúc 13:00 New York
NYSE_EARLY_CLOSES = {
    date(2026, 11, 27): "Day after Thanksgiving",
    date(2026, 12, 24): "Christmas Eve",
    date(2027, 11, 26): "Day after Thanksgiving",
}

OPEN_MIN = 9 * 60 + 30


def us_session(index):
    """True khi thời điểm (giờ UTC) nằm trong phiên NYSE 9:30–16:00 New York (13:00 ngày đóng sớm).

    Với nến, truyền vào thời điểm MỞ nến: nến chỉ được tính là "trong phiên" khi phiên đã mở lúc nến bắt đầu.
    """
    local = pd.DatetimeIndex(index).tz_convert(NY)
    outside = set(local.year) - COVERED_YEARS
    if outside:
        raise ValueError(f"Lịch NYSE chưa có năm {sorted(outside)} — bổ sung vào us_calendar.py")
    days = pd.Index(local.date)
    minutes = local.hour * 60 + local.minute
    close_min = np.where(days.isin(list(NYSE_EARLY_CLOSES)), 13 * 60, 16 * 60)
    ok = (local.day_of_week < 5) & ~days.isin(list(NYSE_HOLIDAYS)) & (minutes >= OPEN_MIN) & (minutes < close_min)
    return pd.Series(np.asarray(ok), index=index, name="us_session")
