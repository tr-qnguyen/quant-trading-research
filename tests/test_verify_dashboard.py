"""Independent dashboard verifier (research/article15/verify_dashboard.py): New York session times."""
import pandas as pd

from research.article15 import verify_dashboard as vd


def test_session_start_on_us_dst_start_day_does_not_raise():
    d = pd.Timestamp("2027-03-14")                         # 02:00 New York does not exist that day
    assert vd.ny_at(d, 2) == pd.Timestamp("2027-03-14 03:00", tz="America/New_York")
    assert vd.ny_at(d, 5) == pd.Timestamp("2027-03-14 05:00", tz="America/New_York")
    assert vd.ny_at(pd.Timestamp("2026-12-08"), 20) == pd.Timestamp("2026-12-08 20:00", tz="America/New_York")


def test_gold_session_variance_drops_an_incomplete_monday_session():
    import numpy as np
    idx = pd.date_range("2026-11-23", "2026-11-29", freq="D", tz="UTC")     # Mon .. Sun
    r = np.full(len(idx) - 1, 0.01)                                          # returns Tue .. Sun
    sess = vd.gold_session_variance(idx[1:], r)
    assert list(sess.index) == list(pd.date_range("2026-11-24", "2026-11-27", freq="D"))   # Tue..Fri, Monday dropped
    full = vd.gold_session_variance(pd.date_range("2026-11-24", "2026-11-30", freq="D", tz="UTC"), np.full(7, 0.01))
    assert full.iloc[-1] == np.float64(3 * 0.0001)                            # Sat + Sun + Mon when Monday is closed
