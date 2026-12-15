import numpy as np
import pandas as pd

from research.foundation import dukascopy_export as ex


def bars(times, close):
    idx = pd.DatetimeIndex(pd.to_datetime(times, utc=True), name="open_time")
    c = np.asarray(close, dtype="float64")
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0}, index=idx)


def test_combine_keeps_bid_bars_only_and_never_fills_missing_ask():
    bid = bars(["2024-01-02 14:00", "2024-01-02 15:00", "2024-01-02 16:00"], [100, 101, 102])
    bid.attrs["files"] = 1
    ask = bars(["2024-01-02 14:00", "2024-01-02 16:00", "2024-01-02 17:00"], [100.1, 102.1, 999])
    out = ex.combine(bid, ask)
    assert list(out.index) == list(bid.index) and out.attrs["files"] == 1
    assert out["ask_close"].tolist()[0] == 100.1 and np.isnan(out["ask_close"].iloc[1])
    assert "ask_close" not in bid.columns


def test_utc_day_close_is_last_bar_of_each_utc_day():
    h = bars(["2024-01-02 22:00", "2024-01-02 23:00", "2024-01-03 00:00"], [1, 2, 3])
    d = ex.utc_day_close(h)
    assert d.tolist() == [2, 3] and str(d.index[0]) == "2024-01-02 00:00:00+00:00"
