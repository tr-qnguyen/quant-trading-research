"""QQQUSDT loader: runs only when the cached raw pages of 2026-12-09 are on this machine."""
import pandas as pd
import pytest

from research.foundation import series

pytestmark = pytest.mark.skipif(not series.QQQ_RAW.exists(), reason="QQQUSDT raw cache not present")


def test_qqqusdt_daily_is_closed_flagged_and_skips_listing_day():
    df = series.qqqusdt_perp()
    assert df.attrs["after_holdout_cutoff"] is True
    assert df.index.min() > pd.Timestamp("2026-04-07", tz="UTC")  # partial listing day removed
    assert pd.isna(df["ret"].iloc[0])
    assert df.index.max() <= pd.Timestamp("2026-12-09", tz="UTC")  # no bar closing after the fetch day
    assert df.index.is_unique and (df.index.to_series().diff().dropna() == pd.Timedelta(days=1)).all()


def test_qqqusdt_funding_keeps_irregular_intervals():
    f = series.qqqusdt_funding()
    gaps = f.index.to_series().diff().dropna()
    assert (gaps < pd.Timedelta(hours=8)).any()  # 1h/4h and same-instant settlements exist: never assume 8h
    assert f["rate"].notna().all()
