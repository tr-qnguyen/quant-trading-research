import numpy as np
import pandas as pd

from lab.data import deribit


def test_pages_parse_sorted_unique_and_close_known_only_after_the_candle():
    ms = lambda s: int(pd.Timestamp(s, tz="UTC").timestamp() * 1000)
    later = {"result": {"data": [[ms("2024-01-01 02:00"), 50, 51, 49, 52], [ms("2024-01-01 03:00"), 52, 53, 51, 53]]}}
    earlier = {"result": {"data": [[ms("2024-01-01 01:00"), 49, 50, 48, 50], [ms("2024-01-01 02:00"), 50, 51, 49, 52]]}}
    d = deribit.parse_pages([later, earlier])
    assert list(d.close) == [50, 52, 53] and d.index.is_monotonic_increasing
    t = pd.DatetimeIndex(["2024-01-01 01:59", "2024-01-01 02:00", "2024-01-01 03:30", "2024-01-01 04:00"], tz="UTC")
    got = deribit.known_at(d, t)
    assert np.isnan(got[0]) and list(got[1:]) == [50, 52, 53]          # the 02:00 candle closes at 03:00
