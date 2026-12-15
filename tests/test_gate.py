"""Data quality gate (lab/data/gate.py)."""
import numpy as np
import pandas as pd
import pytest

from lab.data import gate


def frame(days=400, seed=1):
    idx = pd.date_range("2025-01-01", periods=days * 96, freq="15min", tz="UTC")
    c = 100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.002, len(idx))))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.001, "low": np.minimum(o, c) * 0.999, "close": c}, index=idx)


@pytest.fixture
def bars():
    return frame()


def run(b, now=None, symbol="BTCUSDT", mark="last", **kw):
    now = now or b.index[-1] + pd.Timedelta("20min")
    mark = float(b.close.iloc[-1]) if mark == "last" else mark
    return gate.check_bars(b, now, symbol, mark_price=mark, **kw)


def status_of(res, name):
    return next(x["status"] for x in res["checks"] if x["check"] == name)


def test_clean_data_is_healthy_with_ten_checks_and_input_unchanged(bars):
    before = bars.copy()
    res = run(bars)
    assert res["status"] == gate.HEALTHY and len(res["checks"]) == 10
    assert res["last_bar_end"] == bars.index[-1] + pd.Timedelta("15min")
    pd.testing.assert_frame_equal(bars, before)


@pytest.mark.parametrize("damage, check", [
    (lambda b: b.drop(b.index[1000]), "missing_intervals"),
    (lambda b: pd.concat([b, b.iloc[[500]]]).sort_index(), "duplicates"),
    (lambda b: b.assign(high=np.where(np.arange(len(b)) == 7, 0.5 * b.low, b.high)), "ohlc"),
    (lambda b: b.assign(close=np.where(np.arange(len(b)) == 9, np.nan, b.close)), "ohlc"),
    (lambda b: b.set_axis(b.index + pd.Timedelta("1min")), "timestamp"),
])
def test_gate_rejects_broken_data(bars, damage, check):
    res = run(damage(bars))
    assert res["status"] == gate.INVALID and status_of(res, check) == gate.INVALID
    assert any(r.startswith(check) for r in gate.reasons(res))


def test_non_utc_empty_and_missing_columns_are_invalid(bars):
    assert run(bars.tz_convert("Asia/Ho_Chi_Minh"), now=pd.Timestamp("2026-03-01", tz="UTC"))["status"] == gate.INVALID
    empty = gate.check_bars(bars.iloc[:0], pd.Timestamp("2026-01-01", tz="UTC"), "BTCUSDT")
    assert empty["status"] == gate.INVALID and status_of(empty, "schema") == gate.INVALID
    assert run(bars.drop(columns="low"))["status"] == gate.INVALID


def test_old_data_is_stale_not_invalid(bars):
    res = run(bars, now=bars.index[-1] + pd.Timedelta("3h"))
    assert res["status"] == gate.STALE and status_of(res, "freshness") == gate.STALE


def test_unsupported_instrument_and_short_history_are_invalid(bars):
    assert status_of(run(bars, symbol="ETHUSDT"), "instrument_support") == gate.INVALID
    short = run(frame(days=60))
    assert short["status"] == gate.INVALID and status_of(short, "completeness") == gate.INVALID
    assert run(frame(days=100), min_days=90)["status"] == gate.HEALTHY


def test_source_mismatch_or_no_reference_degrades_but_does_not_block(bars):
    far = run(bars, mark=float(bars.close.iloc[-1]) * 1.05)
    assert far["status"] == gate.DEGRADED and status_of(far, "source_consistency") == gate.DEGRADED
    none = run(bars, mark=None)
    assert none["status"] == gate.DEGRADED and "not checked" in gate.reasons(none, {gate.DEGRADED})[0]
    assert gate.DEGRADED not in gate.BLOCKING


def jump(b, i):
    """A 30% jump at bar i, then the new level (OHLC stays consistent)."""
    b = b.copy()
    b.iloc[i:, :] *= 1.3
    b.iloc[i, b.columns.get_loc("open")] = b.close.iloc[i - 1]
    b.iloc[i, b.columns.get_loc("low")] = b.close.iloc[i - 1] * 0.999
    return b


def test_recent_outlier_degrades_an_older_one_does_not(bars):
    recent = run(jump(bars, len(bars) - 50))
    assert status_of(recent, "anomalies") == gate.DEGRADED and recent["status"] == gate.DEGRADED
    assert status_of(run(jump(bars, len(bars) - 15 * 96)), "anomalies") == gate.HEALTHY


def test_worst_ignores_unsupported():
    assert gate.worst([gate.HEALTHY, gate.UNSUPPORTED]) == gate.HEALTHY
    assert gate.worst([gate.DEGRADED, gate.STALE, gate.HEALTHY]) == gate.STALE
