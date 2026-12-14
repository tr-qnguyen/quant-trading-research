import numpy as np
import pandas as pd
import pytest

from lab.live import state
from research.article19 import run as a19


def test_har_fit_uses_only_windows_ended_before_the_month():
    origins = pd.date_range("2023-01-01", "2023-12-31 23:00", freq="h", tz="UTC")
    rng = np.random.default_rng(3)
    X = rng.normal(size=(len(origins), 1))
    y = 2.0 * X[:, 0] + rng.normal(0, 0.1, len(origins))
    horizon = pd.Timedelta("24h")
    base = a19.har_forecast(X, y, origins, horizon)
    assert np.isnan(base[origins < pd.Timestamp("2023-07-01", tz="UTC")]).all()        # 180 days of training first
    y2 = y.copy()
    y2[origins >= pd.Timestamp("2023-09-30 01:00", tz="UTC")] = 100.0                  # change targets not yet known on Oct 1
    alt = a19.har_forecast(X, y2, origins, horizon)
    oct_ = np.asarray((origins >= pd.Timestamp("2023-10-01", tz="UTC")) & (origins < pd.Timestamp("2023-11-01", tz="UTC")))
    assert np.allclose(base[oct_], alt[oct_])
    assert not np.allclose(base[origins >= pd.Timestamp("2023-11-01", tz="UTC")], alt[origins >= pd.Timestamp("2023-11-01", tz="UTC")])
    sel = np.isfinite(base)
    assert np.corrcoef(np.log(base[sel]), 2 * X[sel, 0])[0, 1] > 0.99


def test_event_factors_use_finished_events_only_and_need_eight():
    t = pd.date_range("2023-01-10 13:30", periods=10, freq="7D", tz="UTC")
    ratios = pd.DataFrame({"event": "CPI", "utc": t, "done": t + 16 * state.BAR,
                           "n1": np.arange(1, 11.0), "d1": 1.0, "nr": 2.0, "dr": 1.0})
    k1, kr = a19.factors_at(ratios, "CPI", [t[7], t[7] + 16 * state.BAR, t[9] + pd.Timedelta("1D")])
    assert np.isnan(k1[0])                                     # only 7 events finished
    assert k1[1] == pytest.approx(np.mean(np.arange(1, 9.0))) and kr[1] == pytest.approx(2.0)
    assert k1[2] == pytest.approx(5.5)


def test_event_extra_adds_variance_only_to_windows_holding_the_release():
    idx = pd.date_range("2023-01-02", periods=96 * 3, freq="15min", tz="UTC")
    of = pd.DataFrame({"v": 1.0, "daily_var": np.nan}, index=idx[idx.minute == 0])
    tables = {pd.Timestamp("2023-01-01", tz="UTC"): np.ones(state.WEEK)}
    e = pd.Timestamp("2023-01-03 13:30", tz="UTC")
    events = pd.DataFrame({"event": ["CPI"], "utc": [e]})
    t = pd.date_range("2022-01-01 13:30", periods=8, freq="7D", tz="UTC")
    ratios = pd.DataFrame({"event": "CPI", "utc": t, "done": t + 16 * state.BAR, "n1": 5.0, "d1": 1.0, "nr": 3.0, "dr": 1.0})
    x = pd.Series(a19.event_extra(of, tables, ratios, events, 16), index=of.index)          # 4h windows
    assert x[pd.Timestamp("2023-01-03 13:00", tz="UTC")] == pytest.approx(4 * 1 + 2 * 13)   # release bar 3rd, 13 bars after it
    assert x[pd.Timestamp("2023-01-03 10:00", tz="UTC")] == pytest.approx(4 + 2 * 1)        # release is the 15th bar
    assert x[pd.Timestamp("2023-01-03 14:00", tz="UTC")] == 0 and x[pd.Timestamp("2023-01-03 09:00", tz="UTC")] == 0


def test_touch_outcomes_follow_the_close_path():
    idx = pd.date_range("2023-01-01", periods=8, freq="15min", tz="UTC")
    bars = pd.DataFrame({"close": np.exp([0, 0, 0.01, 0.03, -0.02, 0, 0, 0])}, index=idx)
    ou, od = a19.touch_outcomes(bars, idx[[1, 4]], 3, np.array([0.025, 0.025]))
    assert list(ou) == [1.0, 0.0] and list(od) == [0.0, 1.0]


def test_har_inputs_reach_the_origin_just_after_the_last_bar():
    idx = pd.date_range("2023-01-01", periods=3000, freq="15min", tz="UTC")
    x = pd.Series(np.arange(3000, dtype=float), index=idx)
    t = idx[-1] + state.BAR
    got = state.har_inputs(x, pd.DatetimeIndex([idx[-1], t]))
    assert np.exp(got[1, 0]) == pytest.approx(x.iloc[-96:].mean()) and np.exp(got[0, 0]) == pytest.approx(x.iloc[-97:-1].mean())
