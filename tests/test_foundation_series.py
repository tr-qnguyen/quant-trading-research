from datetime import date

import numpy as np
import pandas as pd
import pytest

from research.foundation import series as s


def test_third_friday_and_roll_flags():
    assert s.third_friday(2024, 3) == date(2024, 3, 15)
    assert s.third_friday(2026, 12) == date(2026, 12, 18)
    sessions = [date(2024, 3, 14), date(2024, 3, 15), date(2024, 3, 18), date(2024, 3, 19)]
    assert s.roll_flags(sessions).tolist() == [False, True, True, False]


def test_frame_is_log_return_and_first_row_nan():
    idx = pd.date_range("2024-01-01", periods=3, freq="D", tz="UTC")
    f = s._frame(pd.Series([100.0, 110.0, 99.0], index=idx))
    assert np.isnan(f["ret"].iloc[0])
    assert f["ret"].iloc[1] == pytest.approx(np.log(1.1))


@pytest.fixture(scope="module")
def loaded():
    try:
        return {k: f() for k, f in s.LOADERS.items()}
    except FileNotFoundError as e:
        pytest.skip(f"raw data not on this machine: {e}")


def test_all_series_utc_unique_sorted_and_cut(loaded):
    cutoff = s.holdout_start()
    for name, df in loaded.items():
        assert str(df.index.tz) == "UTC", name
        assert df.index.is_unique and df.index.is_monotonic_increasing, name
        assert df["close"].notna().all() and (df["close"] > 0).all(), name
        if not df.attrs.get("after_holdout_cutoff"):  # XAUUSDT / QQQUSDT: listed after the cutoff, flagged
            assert df.index.max() <= cutoff, name


def test_futures_roll_and_gap_returns_excluded(loaded):
    nq = loaded["NQ_FUT"]
    sessions = nq.index.tz_convert(s.NY).date
    rolls = s.roll_flags(sessions)
    assert nq["ret"][rolls].isna().all()
    assert nq.attrs["roll_sessions_excluded"] > 0


def test_xauusdt_drops_bar_open_at_download(loaded):
    gold = loaded["GOLD_PERP"]
    fetched = pd.Timestamp((s.BINANCE / "fapi_v1_klines_XAUUSDT_1d_from2019.json").stat().st_mtime, unit="s", tz="UTC")
    assert gold.index.max() <= fetched


def test_roll_flags_holiday_expiry_moves_to_previous_session():
    # 2008-03-21 was Good Friday (CME closed): expiry session is Thursday 03-20, the roll return lands on 03-24.
    sessions = [date(2008, 3, 19), date(2008, 3, 20), date(2008, 3, 24), date(2008, 3, 25)]
    assert s.roll_flags(sessions).tolist() == [False, True, True, False]


def test_yahoo_futures_drop_bar_still_open_at_download():
    df = s.futures_daily("NQ=F", cut=False)
    fetched = pd.Timestamp((s.YAHOO / "NQ=F_since1999_1d.json").stat().st_mtime, unit="s", tz="UTC")
    assert df.index.max() <= fetched


def test_gold_perp_is_marked_post_cutoff():
    assert s.xauusdt_perp().attrs["after_holdout_cutoff"] is True


def test_reference_check_flags_stale_and_mismatched_futures_returns():
    days = pd.to_datetime(["2000-11-28", "2000-11-29", "2000-11-30", "2000-12-01"])
    fut = pd.Series([0.001, -0.0416, 0.0, 0.002], index=days)
    cash = pd.Series([0.001, -0.007, -0.0377, 0.0025], index=days)
    # 11-29: |diff| 3.5 % > 3 %; 11-30: stale close (0.0) while cash moved 3.8 %; 12-01 starts from the stale close
    assert s.reference_flags(fut, cash).tolist() == [False, True, True, True]


def test_nq_known_bad_rows_are_excluded(loaded):
    nq = loaded["NQ_FUT"]
    ny_dates = pd.Index(nq.index.tz_convert(s.NY).date).astype(str)
    for bad in ["2000-11-29", "2000-11-30", "2000-12-08", "2000-12-11"]:
        assert np.isnan(nq["ret"].to_numpy()[ny_dates == bad][0]), bad
    assert nq.attrs["reference_mismatch_excluded"] >= 4


def test_return_after_a_stale_close_is_also_flagged():
    days = pd.to_datetime(["2001-04-19", "2001-04-20", "2001-04-23", "2001-04-24"])
    fut = pd.Series([0.001, 0.0, 0.031, 0.002], index=days)      # 04-23 spans two sessions of cash moves
    cash = pd.Series([0.001, 0.012, 0.018, 0.002], index=days)
    assert s.reference_flags(fut, cash).tolist() == [False, True, True, False]
