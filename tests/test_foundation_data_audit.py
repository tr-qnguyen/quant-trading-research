import numpy as np
import pandas as pd

from research.foundation.data_audit import ohlc_problems, outliers


def frame(rows):
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="D", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)


def test_ohlc_problems_flags_each_rule_once():
    df = frame([
        [10, 11, 9, 10.5],      # valid
        [10, 10.2, 9, 10.5],    # high below close
        [10, 11, 10.2, 10.5],   # low above open
        [10, 11, 0, 10.5],      # non-positive low
        [np.nan, 11, 9, 10],    # NaN row: not checked by the inequality rules
    ])
    p = ohlc_problems(df)
    assert (p["high_below_open_close"], p["low_above_open_close"], p["non_positive"], p["nan_rows"]) == (1, 1, 1, 1)
    assert p["high_below_open_close_examples"] == [str(df.index[1])]
    assert p["duplicates"] == 0


def test_ohlc_problems_counts_duplicates():
    df = frame([[1, 2, 0.5, 1.5]] * 3)
    df.index = df.index[[0, 0, 1]]
    assert ohlc_problems(df)["duplicates"] == 1


def test_outlier_sigma_uses_only_previous_returns():
    rng = np.random.default_rng(0)
    r = rng.normal(0, 0.01, 300)
    r[280] = 0.2  # 20 sigma jump
    close = pd.Series(100 * np.exp(np.cumsum(r)), index=pd.date_range("2020-01-01", periods=300, tz="UTC"))
    o = outliers(close, k=8, window=250)
    assert list(o.index) == [close.index[280]]
    # the jump must not inflate its own sigma: z close to 0.2 / 0.01
    assert o["z"].iloc[0] > 15
