"""CME Globex schedule facts for the equity index futures on the dashboard: MNQ (product id 8668) and MES (8667).
ES (133) and NQ (146) returned identical schedules. Times are America/Chicago (CT), as CME publishes them.

Sources (official CME endpoints, read through a browser on 2026-12-08 01:53-01:57 UTC = 08:53-08:57 Asia/Ho_Chi_Minh;
raw responses kept unchanged in data/raw/cme/, SHA256 in research/asset_data_model_review.md section K):
- Holiday hours: https://www.cmegroup.com/services/trading-hours-by-product?id=8667,8668,133,146&fromEventDate=..
  (the data behind https://www.cmegroup.com/trading-hours.html).
- Last trading days: https://www.cmegroup.com/CmeWS/mvc/ProductCalendar/Future/{8667,8668}.
- Contract specs: https://www.cmegroup.com/CmeWS/mvc/ContractSpecs/List/productId/{8667,8668}: "Trading terminates at
  9:30 a.m. ET on the 3rd Friday of the contract month"; Globex Sunday 17:00 - Friday 16:00 CT, daily maintenance
  16:00-17:00 CT; financially settled.
CME's own note: "This schedule is subject to change. Trading hours are usually finalized approximately two weeks prior
to the holiday." Entries after 2026-12-22 are therefore PROVISIONAL until re-read.
Not modelled: Saturday "open 05:00 / closed 17:00" events CME lists after Friday holidays (2026-06-20, 2026-07-04,
2027-06-19). They contradict the Sunday 17:00 reopen in the same response and are UNRESOLVED; Saturday stays closed.
"""
import numpy as np
import pandas as pd

CT = "America/Chicago"
RETRIEVED_UTC = pd.Timestamp("2026-12-08 01:55", tz="UTC")
FINAL_UNTIL = pd.Timestamp("2026-12-22", tz=CT)        # retrieval + 2 weeks (CME finalises about 2 weeks before)
COVERED_FROM = pd.Timestamp("2025-12-30", tz=CT)       # first date of the CME holiday table that was read
COVERED_UNTIL = pd.Timestamp("2028-01-03", tz=CT)      # last date of the CME holiday table that was read

# Last trading day (CME product calendar), identical for MNQ and MES. Trading stops 09:30 New York that day.
LAST_TRADE = {k: pd.Timestamp(v) for k, v in {
    "Z26": "2026-12-18", "H27": "2027-03-19", "M27": "2027-06-17", "U27": "2027-09-17", "Z27": "2027-12-17",
    "H28": "2028-03-17"}.items()}

# Closures beyond the regular schedule (start inclusive, end exclusive, CT). Regular: open Sunday 17:00 -> Friday
# 16:00 with a 16:00-17:00 halt Monday-Thursday. "halt" = CME event 'preopen'/'closed' during normal hours.
CLOSURES = [(pd.Timestamp(a, tz=CT), pd.Timestamp(b, tz=CT), label) for a, b, label in [
    ("2025-12-31 17:00", "2026-01-01 17:00", "New Year's Day 2026: no session until Thu 17:00"),
    ("2026-01-19 12:00", "2026-01-19 17:00", "Martin Luther King Day 2026: halt"),
    ("2026-02-16 12:00", "2026-02-16 17:00", "Presidents Day 2026: halt"),
    ("2026-04-03 08:15", "2026-04-03 16:00", "Good Friday 2026: close 08:15"),
    ("2026-05-25 12:00", "2026-05-25 17:00", "Memorial Day 2026: halt"),
    ("2026-06-19 12:00", "2026-06-19 16:00", "Juneteenth 2026: close 12:00"),
    ("2026-07-03 12:00", "2026-07-03 16:00", "Independence Day 2026 (observed): close 12:00"),
    ("2026-09-07 12:00", "2026-09-07 17:00", "Labor Day 2026: halt"),
    ("2026-11-26 12:00", "2026-11-26 17:00", "Thanksgiving 2026: halt"),
    ("2026-11-27 12:15", "2026-11-27 16:00", "Day after Thanksgiving 2026: early close 12:15"),
    ("2026-12-24 12:15", "2026-12-25 16:00", "Christmas 2026: early close 12:15 Thu, closed Fri"),
    ("2026-12-31 17:00", "2027-01-01 16:00", "New Year's Day 2027: closed Fri"),
    ("2027-01-18 12:00", "2027-01-18 17:00", "Martin Luther King Day 2027: halt"),
    ("2027-02-15 12:00", "2027-02-15 17:00", "Presidents Day 2027: halt"),
    ("2027-03-25 17:00", "2027-03-26 16:00", "Good Friday 2027: closed Fri"),
    ("2027-05-31 12:00", "2027-05-31 17:00", "Memorial Day 2027: halt"),
    ("2027-06-18 12:00", "2027-06-18 16:00", "Juneteenth 2027 (observed): close 12:00"),
    ("2027-07-05 12:00", "2027-07-05 17:00", "Independence Day 2027 (observed): halt"),
    ("2027-09-06 12:00", "2027-09-06 17:00", "Labor Day 2027: halt"),
    ("2027-11-25 12:00", "2027-11-25 17:00", "Thanksgiving 2027: halt"),
    ("2027-11-26 12:15", "2027-11-26 16:00", "Day after Thanksgiving 2027: early close 12:15"),
    ("2027-12-23 17:00", "2027-12-24 16:00", "Christmas 2027 (observed): closed Fri"),
]]

# Weekdays with no CME trade date (their trading, if any, is booked to the next trade date).
NO_TRADE_DATES = pd.DatetimeIndex(["2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-03",
                                   "2026-09-07", "2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15",
                                   "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25",
                                   "2027-12-24"])     # 2026-04-03 (Good Friday) WAS a trade date: Globex closed 08:15 CT


def in_closure(t):
    """Boolean array: timestamps (tz-aware) inside a published CME closure."""
    t = pd.DatetimeIndex(t).tz_convert(CT)
    out = np.zeros(len(t), dtype=bool)
    for a, b, _ in CLOSURES:
        out |= np.asarray((t >= a) & (t < b))
    return out


def coverage_note(t):
    """'' when the CME holiday table covers time t; otherwise why the schedule there is NOT_VALIDATED."""
    t = pd.Timestamp(t).tz_convert(CT)
    if not COVERED_FROM <= t < COVERED_UNTIL:
        return f"CME holiday schedule outside {COVERED_FROM:%Y-%m-%d}..{COVERED_UNTIL:%Y-%m-%d} not read: NOT_VALIDATED"
    return ""
