"""QQQ Dukascopy session-aware quality check (research/data_quality/qqq_duka_check.py)."""
import pandas as pd

from research.data_quality import qqq_duka_check as q


def bars(local_times):
    idx = pd.DatetimeIndex([pd.Timestamp(t, tz="America/New_York") for t in local_times]).tz_convert("UTC")
    return pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "ask_close": 1.01}, index=idx)


def test_early_close_dates():
    assert q.early_close("2025-11-28") and q.early_close("2026-12-24") and q.early_close("2025-07-03")
    assert not q.early_close("2025-11-27") and not q.early_close("2025-12-26")


def test_session_audit_separates_complete_partial_missing_and_out_of_session():
    full = [f"2025-11-24 {h:02d}:00" for h in range(9, 16)]
    partial = [f"2025-11-25 {h:02d}:00" for h in range(9, 15)]            # 15:00 bar absent
    early = [f"2025-11-28 {h:02d}:00" for h in range(9, 13)]              # day after Thanksgiving: 4 bars expected
    extra = ["2025-11-21 20:00", "2025-11-24 17:00", "2025-11-29 10:00"]   # stray quote before history; after hours; Saturday
    h = bars(full + partial + early + extra)
    sessions = pd.to_datetime(["2025-11-21", "2025-11-24", "2025-11-25", "2025-11-26", "2025-11-28"])
    days, counts = q.session_audit(h, sessions)
    assert days["class"].to_dict() == {pd.Timestamp("2025-11-24"): "complete", pd.Timestamp("2025-11-25"): "partial",
                                       pd.Timestamp("2025-11-26"): "missing_day", pd.Timestamp("2025-11-28"): "complete"}
    assert counts == {"in_session": 17, "outside_hours_on_session_day": 2, "on_non_session_day": 1}
    miss = q.missing_hours(h, days)
    assert miss == [pd.Timestamp("2025-11-25 15:00", tz="America/New_York").tz_convert("UTC")]


def test_file_status_counts_failed_and_never_tried_months():
    manifest = pd.DataFrame({"symbol": q.SYMBOL, "side": ["BID", "BID", "ASK"], "month": ["2025-01", "2025-02", "2025-01"],
                             "http_status": ["200", "503", "200"]})
    inv = pd.DataFrame({"side": ["BID", "ASK"], "month": ["2025-01", "2025-01"], "status": ["ok", "sha_mismatch"]})
    f = q.file_status(manifest, inv, "2025-01", "2025-03").set_index(["side", "month"]).status
    assert f["BID", "2025-01"] == "ok" and f["BID", "2025-02"] == "failed:503" and f["ASK", "2025-01"] == "sha_mismatch"
    assert f["BID", "2025-03"] == "never tried" and (f == "ok").sum() == 1


def test_structural_flags_bad_rows():
    h = bars(["2025-11-24 09:00", "2025-11-24 10:00"])
    h.iloc[1, h.columns.get_loc("high")] = 0.5
    s = q.structural(h)
    assert s["invalid_ohlc"] == 1 and s["duplicates"] == 0 and s["utc_index"]


def test_vol_impact_classifies_missing_hours():
    ny = lambda s: pd.Timestamp(s, tz="America/New_York").tz_convert("UTC")      # noqa: E731
    out = q.vol_impact([ny("2025-11-25 15:00"), ny("2025-11-25 09:00"), ny("2025-11-25 11:00"), ny("2025-11-28 12:00")])
    assert out == {"drops_daily_close": 2, "opening_range": 1, "two_hour_return": 1}   # 11-28 is an early close


def test_spread_by_year_ignores_bars_without_ask():
    h = bars(["2025-11-24 09:00", "2025-11-24 10:00"])
    h.iloc[1, h.columns.get_loc("ask_close")] = float("nan")
    s = q.spread_by_year(h)
    assert int(s.loc[2025, "bars"]) == 1 and round(s.loc[2025, "median_bp"], 6) == 100.0
