"""Holdout test — SPEC section 6, Tier A #7: the default reader never returns the holdout period."""
import pandas as pd
import pytest

from lab.data import store

NOW = pd.Timestamp("2026-12-03 15:30", tz="UTC")
START = pd.Timestamp("2025-12-03", tz="UTC")


@pytest.fixture
def env(tmp_path):
    holdout = tmp_path / "holdout.md"
    store.lock_holdout(NOW, holdout)
    idx = pd.date_range("2025-11-01", "2026-12-01", freq="1h", tz="UTC", name="open_time")
    df = pd.DataFrame({"close": range(len(idx))}, index=idx, dtype="float64")
    for name in ["BTCUSDT_last_1h", "QQQUSDT_last_1h"]:
        store.save_processed(df, name, tmp_path)
    return tmp_path, holdout, df


def test_lock_is_12_months_back_at_midnight(env):
    assert store.holdout_start(env[1]) == START


def test_lock_never_overwrites(env):
    with pytest.raises(FileExistsError):
        store.lock_holdout(NOW + pd.Timedelta(days=30), env[1])
    assert store.holdout_start(env[1]) == START


def test_load_excludes_holdout_by_default(env):
    d, h, _ = env
    df = store.load("BTCUSDT_last_1h", processed_dir=d, holdout_path=h)
    assert len(df) and df.index.max() < START
    assert df.index.max() == START - pd.Timedelta(hours=1)


def test_load_include_holdout_returns_all(env):
    d, h, full = env
    pd.testing.assert_frame_equal(store.load("BTCUSDT_last_1h", True, d, h), full, check_freq=False)


def test_qqqusdt_exempt(env):
    d, h, full = env
    assert len(store.load("QQQUSDT_last_1h", processed_dir=d, holdout_path=h)) == len(full)


def test_parquet_keeps_utc(env):
    d, h, _ = env
    assert str(store.load("BTCUSDT_last_1h", processed_dir=d, holdout_path=h).index.tz) == "UTC"
