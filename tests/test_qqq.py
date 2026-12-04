import numpy as np
import pandas as pd
import pytest

from lab.data import qqq

UTC = "UTC"


def ts(local_date):
    """Unix seconds at 9:30 New York, as Yahoo returns them."""
    return int(pd.Timestamp(local_date + " 09:30", tz="America/New_York").timestamp())


def yahoo_json():
    dates = ["2000-03-16", "2000-03-17", "2000-03-20", "2026-07-06"]
    return {"chart": {"result": [{
        "timestamp": [ts(d) for d in dates],
        "events": {"splits": {"x": {"date": ts("2000-03-20"), "numerator": 2.0, "denominator": 1.0}},
                   "dividends": {"y": {"date": ts("2026-07-06"), "amount": 0.5}}},
        "indicators": {"quote": [{"open": [1, 2, 3, 4], "high": [2, 3, 4, 5], "low": [0.5, 1, 2, 3],
                                  "close": [100.0, 110.0, 108.0, 600.0], "volume": [10, 20, 30, None]}],
                       "adjclose": [{"adjclose": [90.0, 99.0, 97.0, 600.0]}]}}]}}


def test_parse_yahoo():
    df, div, splits = qqq.parse_yahoo(yahoo_json())
    # 16:00 New York -> UTC: 21:00 in winter, 20:00 in summer
    assert df.index[0] == pd.Timestamp("2000-03-16 21:00", tz=UTC)
    assert df.index[-1] == pd.Timestamp("2026-07-06 20:00", tz=UTC)
    assert df.index.name == "close_time"
    assert (df.dtypes == "float64").all() and np.isnan(df["volume"].iloc[-1])
    # Actual price before a 2:1 split = twice the adjusted price; unchanged from the split date on
    assert df["close_raw"].tolist() == [200.0, 220.0, 108.0, 600.0]
    assert df["close_adj"].iloc[0] == 90.0
    assert splits.tolist() == [2.0] and splits.index[0] == pd.Timestamp("2000-03-20 21:00", tz=UTC)
    assert div.tolist() == [0.5] and div.index[0] == pd.Timestamp("2026-07-06 20:00", tz=UTC)


def test_adjust_for_dividends_hand_computed():
    idx = pd.date_range("2024-01-01", periods=4, freq="D", tz=UTC)
    close = pd.Series([100.0, 102.0, 101.0, 103.0], index=idx)
    div = pd.Series([2.0], index=[idx[2]])  # ex-date on day 3, previous session closed at 102
    f = 1 - 2 / 102
    assert qqq.adjust_for_dividends(close, div).tolist() == pytest.approx([100 * f, 102 * f, 101, 103])
    assert close.tolist() == [100.0, 102.0, 101.0, 103.0]  # input unchanged


def test_parse_yahoo_index_without_events():
    # ^NDX index: Yahoo returns no events section (no splits/dividends)
    raw = yahoo_json()
    del raw["chart"]["result"][0]["events"]
    df, div, splits = qqq.parse_yahoo(raw)
    assert div.empty and splits.empty
    assert df["close_raw"].tolist() == df["close"].tolist()
