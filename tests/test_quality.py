import numpy as np
import pandas as pd

from lab.data import quality


def candles(n=200, freq="1h"):
    """Synthetic valid bars: small seeded random-walk close, open = previous close, high/low enclose both."""
    idx = pd.date_range("2024-01-01", periods=n, freq=freq, tz="UTC", name="open_time")
    close = 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.005, n)))
    open_ = np.r_[100, close[:-1]]
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) * 1.001,
                         "low": np.minimum(open_, close) * 0.999, "close": close, "volume": 1.0}, index=idx)


def checks(issues):
    return set(issues["check"])


def test_clean_data_has_no_issues():
    assert quality.check_candles(candles(), "1h").empty


def test_input_not_modified():
    df = candles()
    before = df.copy()
    quality.check_candles(df, "1h")
    pd.testing.assert_frame_equal(df, before)


def test_gap():
    df = candles()
    missing = df.index[50]
    issues = quality.check_candles(df.drop(missing), "1h")
    assert issues.loc[issues.check == "gap", "time"].tolist() == [missing]


def test_duplicate_and_unordered():
    df = candles()
    assert "duplicate_timestamp" in checks(quality.check_candles(pd.concat([df, df.iloc[[10]]]), "1h"))
    assert "out_of_order" in checks(quality.check_candles(df.iloc[::-1], "1h"))


def test_high_below_low():
    df = candles()
    df.iloc[5, df.columns.get_loc("high")] = df["low"].iloc[5] - 1
    issues = quality.check_candles(df, "1h")
    assert issues.loc[issues.check == "invalid_ohlc", "time"].tolist() == [df.index[5]]


def test_nonpositive_price():
    df = candles()
    df.iloc[7, df.columns.get_loc("low")] = -1.0
    assert df.index[7] in set(quality.check_candles(df, "1h").query("check == 'non_positive_price'")["time"])


def test_off_grid_timestamp():
    df = candles()
    df.index = df.index.where(df.index != df.index[20], df.index[20] + pd.Timedelta(minutes=1))
    assert "off_grid" in checks(quality.check_candles(df, "1h"))


def test_naive_timezone():
    df = candles()
    df.index = df.index.tz_localize(None)
    assert "bad_timezone" in checks(quality.check_candles(df))


def test_outlier():
    df = candles()
    df.iloc[100:, :4] *= 1.3  # a single +30% jump at bar 100 (prices continuous afterwards)
    df.iloc[100, df.columns.get_loc("open")] = df["close"].iloc[99]
    df.iloc[100, df.columns.get_loc("low")] = df["close"].iloc[99] * 0.999
    issues = quality.check_candles(df, "1h")
    assert issues.loc[issues.check == "outlier", "time"].tolist() == [df.index[100]]


def funding(hours):
    t = pd.Timestamp("2024-01-01", tz="UTC") + pd.to_timedelta(np.r_[0, np.cumsum(hours)], unit="h")
    return pd.DataFrame({"rate": 0.0001, "mark_price": 40000.0}, index=pd.DatetimeIndex(t, name="funding_time"))


def test_funding_interval_change_is_listed_not_error():
    issues = quality.check_funding(funding([8, 8, 8, 4, 4, 4]))
    assert checks(issues) == {"interval_change"}
    assert len(issues) == 1


def test_funding_abnormal_interval_and_nan():
    df = funding([8, 3, 8])
    df.iloc[0, 1] = np.nan
    assert {"irregular_interval", "missing_value"} <= checks(quality.check_funding(df))


def test_funding_ms_jitter_ok():
    df = funding([8, 8])
    df.index = df.index + pd.to_timedelta([2, 6, 1], unit="ms")
    assert quality.check_funding(df).empty


def test_compare_sources():
    a = candles(10)
    b = a.drop(a.index[3]).copy()
    b.iloc[5, b.columns.get_loc("close")] *= 1.01
    issues = quality.compare_sources(a, b, 1e-9, ("vision", "api"))
    assert checks(issues) == {"only_in_vision", "price_mismatch"}
    assert quality.compare_sources(a, a.copy()).empty


def test_compare_returns():
    idx = pd.date_range("2024-01-01", periods=5, freq="D", tz="UTC")
    index = pd.Series([1000.0, 1010, 1000, 1020, 1030], index=idx)
    etf = index / 40  # same returns, different price level -> no mismatch
    assert quality.compare_returns(etf, index, 0.01).empty
    bad = etf.copy()
    bad.iloc[2] *= 1.05  # one bad data day: mismatch on that day and the next
    assert quality.compare_returns(bad, index, 0.01)["time"].tolist() == [idx[2], idx[3]]


def test_compare_last_mark():
    last = candles(10)
    mark = last.copy()
    mark.iloc[4, mark.columns.get_loc("close")] *= 1.05
    issues = quality.compare_last_mark(last, mark, 0.01)
    assert issues["time"].tolist() == [last.index[4]]


def test_write_report(tmp_path):
    df = candles(10)
    path = tmp_path / "r.md"
    quality.write_report({"X": (df, quality.check_candles(df.drop(df.index[3]), "1h"))}, path, ["a note"])
    text = path.read_text(encoding="utf-8")
    assert "gap: 1" in text and "a note" in text
