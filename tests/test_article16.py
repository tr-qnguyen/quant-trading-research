"""Article 16 / H1-R pure functions, on synthetic data only (no real BTC result is computed here)."""
import numpy as np
import pandas as pd
import pytest

from research.article16 import h1r


def m15(days, start="2024-01-01", seed=0, vol=0.002):     # 2024-01-01 is a Monday
    idx = pd.date_range(start, periods=days * 96 + 1, freq="15min", tz="UTC") - pd.Timedelta("15min")
    rng = np.random.default_rng(seed)
    scale = np.repeat(rng.uniform(0.5, 2.0, days + 1), 96)[: len(idx)]
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, vol, len(idx)) * scale)), index=idx)


def daily_w(c, value=0.5):
    days = pd.date_range(c.index[1].floor("D"), c.index[-1].floor("D"), freq="D", tz="UTC")
    return pd.Series(value, index=days)


def test_weight_units_are_daily_and_capped():
    close = pd.Series(100 * np.exp(np.cumsum(np.r_[0, np.full(60, 0.01) * np.resize([1, -1], 60)])),
                      index=pd.date_range("2024-01-01", periods=61, freq="D", tz="UTC"))
    w = h1r.weights(close)
    # |r| = 1 % every day -> sigma = 1 % per day; target 0.40/sqrt(365) = 2.09 % per day -> capped at 1
    assert w.dropna().iloc[-1] == 1.0
    close2 = pd.Series(100 * np.exp(np.cumsum(np.r_[0, np.full(60, 0.05) * np.resize([1, -1], 60)])), index=close.index)
    assert h1r.weights(close2).dropna().iloc[-1] == pytest.approx(0.40 / np.sqrt(365) / 0.05)
    assert w.iloc[:30].isna().all()                       # 30 returns to seed the EWMA: no weight before


def test_weight_for_day_d_does_not_use_day_d():
    close = pd.Series(np.linspace(100, 160, 61), index=pd.date_range("2024-01-01", periods=61, freq="D", tz="UTC"))
    w = h1r.weights(close)
    bumped = close.copy()
    bumped.iloc[-1] *= 1.5                                # a shock on the last day
    assert h1r.weights(bumped).iloc[-1] == w.iloc[-1]


def test_constant_exposure_does_not_change_the_dispersion_metric():
    c = m15(28)
    y1, _ = h1r.weekly_log_vol(c, daily_w(c, 1.0))
    y79, _ = h1r.weekly_log_vol(c, daily_w(c, 0.79))
    assert np.allclose(y79 - y1, np.log(0.79))           # y shifts by log(w0) ...
    assert h1r.dispersion(y79) == pytest.approx(h1r.dispersion(y1))   # ... so its SD does not change
    assert h1r.ratio(y79, y1) == pytest.approx(1.0)


def test_weeks_are_iso_monday_utc_and_incomplete_weeks_are_excluded():
    c = m15(21)
    w = daily_w(c, 1.0)
    y, excluded = h1r.weekly_log_vol(c, w)
    assert list(y.index) == list(pd.date_range("2024-01-01", periods=3, freq="7D", tz="UTC"))
    assert all(t.day_of_week == 0 and t.hour == 0 for t in y.index)
    gap = c.drop(c.index[500])                             # one missing 15m bar in week 1
    y2, ex2 = h1r.weekly_log_vol(gap, w)
    assert pd.Timestamp("2024-01-01", tz="UTC") in ex2 and len(y2) == 2
    w_missing = w.drop(w.index[10])                        # no weight for one day of week 2
    y3, ex3 = h1r.weekly_log_vol(c, w_missing)
    assert pd.Timestamp("2024-01-08", tz="UTC") in ex3


def test_non_utc_input_raises():
    c = m15(7)
    with pytest.raises(ValueError):
        h1r.weekly_log_vol(c.tz_convert("Asia/Ho_Chi_Minh"), daily_w(c))


def test_bootstrap_is_reproducible_and_needs_enough_weeks():
    idx = pd.date_range("2024-01-01", periods=40, freq="7D", tz="UTC")
    rng = np.random.default_rng(1)
    a, b = pd.Series(rng.normal(0, 1, 40), idx), pd.Series(rng.normal(0, 2, 40), idx)
    r1 = h1r.block_bootstrap_ratio(a, b, 4, 500, 7)
    assert np.array_equal(r1, h1r.block_bootstrap_ratio(a, b, 4, 500, 7)) and len(r1) == 500
    assert np.median(r1) < 1
    with pytest.raises(ValueError):
        h1r.block_bootstrap_ratio(a.iloc[:7], b.iloc[:7], 4, 10, 0)


def test_decision_rule():
    assert h1r.decide(1.0, [0.9, 0.9, 0.9]) == "NOT SUPPORTED"
    assert h1r.decide(0.8, [0.95, 0.97, 0.99]) == "SUPPORTED"
    assert h1r.decide(0.8, [0.95, 1.01, 0.99]) == "INCONCLUSIVE"


def test_decision_fails_closed_on_non_finite_values():
    with pytest.raises(ValueError):
        h1r.decide(float("nan"), [0.9, 0.9, 0.9])
    with pytest.raises(ValueError):
        h1r.decide(0.8, [0.9, float("nan"), 0.9])


def test_weights_refuse_a_missing_day():
    close = pd.Series(np.linspace(100, 160, 61), index=pd.date_range("2024-01-01", periods=61, freq="D", tz="UTC"))
    with pytest.raises(ValueError):
        h1r.weights(close.drop(close.index[40]))
    bad = close.copy()
    bad.iloc[40] = np.nan
    with pytest.raises(ValueError):
        h1r.weights(bad)


def test_weights_and_weekly_metric_align_on_the_holding_day():
    days = pd.date_range("2024-01-01", periods=70, freq="D", tz="UTC")
    r = np.resize([0.01, -0.01], 70)
    r[60] = 0.30                                           # shock on day 60 (a Thursday)
    close = pd.Series(100 * np.exp(np.cumsum(r)), index=days)
    w = h1r.weights(close)
    assert w[days[60]] == w[days[59]] == 1.0              # the shock is not known on its own day ...
    assert w[days[61]] < 0.5                               # ... and cuts the weight from the next day on
    c = m15(70)
    y, _ = h1r.weekly_log_vol(c, w)
    x2 = (c / c.shift(1) - 1) ** 2
    week = pd.Timestamp("2024-03-04", tz="UTC")            # Monday of the week that holds days 63-69
    in_week = x2[(x2.index >= week) & (x2.index < week + pd.Timedelta("7D"))]
    wd = w.reindex(in_week.index.floor("D")).to_numpy()
    assert y[week] == pytest.approx(0.5 * np.log((wd ** 2 * in_week.to_numpy()).sum()))


def test_run_evaluate_dry_run_on_synthetic_data():
    from research.article16 import run
    days = pd.date_range("2023-10-01", "2024-12-31", freq="D", tz="UTC")
    rng = np.random.default_rng(3)
    vol = np.repeat(rng.uniform(0.01, 0.06, len(days) // 7 + 1), 7)[: len(days)]
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, vol))), index=days)
    idx = pd.date_range("2023-12-31 23:45", "2024-12-31 23:45", freq="15min", tz="UTC")
    v15 = vol[days.get_indexer(idx.floor("D"))] / np.sqrt(96)
    m = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, v15))), index=idx)
    p = h1r.PARAMS | {"n_boot": 300}
    res = run.evaluate(close, m.drop(m.index[2000]), pd.Timestamp("2024-01-01", tz="UTC"),
                       pd.Timestamp("2024-12-23", tz="UTC"), p)
    assert res["weeks expected"] == 52 and res["weeks complete"] == 51 and res["weeks excluded"] == ["2024-01-15"]
    assert res["R_hat"] < 1 and res["decision"] in ("SUPPORTED", "INCONCLUSIVE")
    short = run.evaluate(close, m, pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2024-06-24", tz="UTC"), p)
    assert short["decision"].startswith("NO DECISION")
