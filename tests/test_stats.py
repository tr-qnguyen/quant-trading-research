import numpy as np
import pandas as pd
import pytest

from lab.validation import stats

RNG = np.random.default_rng(0)


def hourly(n, start="2024-01-01"):
    idx = pd.date_range(start, periods=n, freq="h", tz="UTC")
    c = np.arange(1.0, n + 1)
    return pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c + 0.1, "volume": 1.0}, index=idx)


def test_log_returns():
    r = stats.log_returns(pd.Series([100.0, 110.0, 99.0]))
    assert r.tolist() == pytest.approx([np.log(1.1), np.log(0.9)])


def test_resample_ohlc_values_and_drops_incomplete():
    df = hourly(10)  # 4h: 2 nến đủ + 1 nến chỉ có 2 giờ -> bỏ
    out = stats.resample_ohlc(df, "4h")
    assert len(out) == 2
    first = out.iloc[0]
    assert (first.open, first.high, first.low, first.close, first.volume) == (1.0, 4.5, 0.5, 4.1, 4.0)
    assert out.index[1] == pd.Timestamp("2024-01-01 04:00", tz="UTC")
    assert len(stats.resample_ohlc(df.drop(df.index[1]), "4h")) == 1  # thiếu 1 giờ -> bỏ nến đó


def test_describe_normal_vs_fat_tail():
    normal = stats.describe_returns(pd.Series(RNG.normal(0, 0.01, 200_000)), 365)
    assert abs(normal["excess_kurt"]) < 0.05 and normal["ann_vol"] == pytest.approx(0.01 * 365**0.5, rel=0.01)
    assert normal[">4sd_obs"] == pytest.approx(normal[">4sd_normal"], abs=15)
    laplace = stats.describe_returns(pd.Series(RNG.laplace(0, 0.01, 200_000)), 365)
    assert laplace["excess_kurt"] == pytest.approx(3.0, abs=0.3)  # Laplace: excess kurtosis = 3
    assert laplace["jb_pvalue"] < 1e-10 and laplace[">5sd_obs"] > 10 * laplace[">5sd_normal"]


def test_hill_alpha_pareto():
    x = RNG.pareto(3.0, 200_000) + 1  # đuôi P(X>x) = x^-3
    assert stats.hill_alpha(x) == pytest.approx(3.0, abs=0.2)


def test_acf_ar1():
    e = RNG.normal(size=50_000)
    x = np.empty_like(e)
    x[0] = e[0]
    for t in range(1, len(e)):
        x[t] = 0.5 * x[t - 1] + e[t]
    rho = stats.acf(x, 3)
    assert rho.tolist() == pytest.approx([0.5, 0.25, 0.125], abs=0.02)


def test_acf_bands_robust_wider_under_volatility_clustering():
    iid = RNG.normal(size=50_000)
    b = stats.acf_bands(iid, 5)
    assert b["robust"].tolist() == pytest.approx(b["standard"].tolist(), rel=0.05)
    # phương sai đổi theo cụm: robust/standard -> sqrt(E[s^4]/E[s^2]^2) = sqrt(40.5/20.43) ≈ 1.41
    vol = np.repeat(RNG.choice([0.2, 3.0], size=500), 100)
    b2 = stats.acf_bands(vol * RNG.normal(size=50_000), 5)
    assert (b2["robust"] / b2["standard"]).tolist() == pytest.approx([1.41] * 5, abs=0.1)


CFG_MA = {"ma_long": 20, "ma_mid": 5, "slope_n": 5, "slope_min": 0.0}


def test_regime_ma_trends_and_warmup():
    idx = pd.date_range("2024-01-01", periods=60, freq="D", tz="UTC")
    up = stats.regime_ma(pd.Series(np.linspace(100, 200, 60), index=idx), CFG_MA)
    down = stats.regime_ma(pd.Series(np.linspace(200, 100, 60), index=idx), CFG_MA)
    assert up.iloc[:24].isna().all()  # MA20 cần 20 nến + độ dốc 5 nến
    assert (up.iloc[24:] == "up").all() and (down.iloc[24:] == "down").all()


def test_regime_ma_pullback():
    idx = pd.date_range("2024-01-01", periods=60, freq="D", tz="UTC")
    c = pd.Series(np.r_[np.linspace(100, 200, 58), [197, 196]], index=idx)  # dưới MA5, trên MA20
    assert stats.regime_ma(c, CFG_MA).iloc[-1] == "pullback_up"


@pytest.mark.parametrize("fn,cfg", [(stats.regime_ma, CFG_MA), (stats.regime_momentum, {"n": 10, "thr": 0.05})])
def test_regime_no_lookahead(fn, cfg):
    idx = pd.date_range("2024-01-01", periods=80, freq="D", tz="UTC")
    c = pd.Series(100 * np.exp(np.cumsum(RNG.normal(0, 0.03, 80))), index=idx)
    changed = c.copy()
    changed.iloc[50:] *= 3  # đổi tương lai
    pd.testing.assert_series_equal(fn(c, cfg).iloc[:50], fn(changed, cfg).iloc[:50])


def test_regime_momentum():
    idx = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    lab = stats.regime_momentum(pd.Series([100.0, 120.0, 100.0, 101.0], index=idx), {"n": 1, "thr": 0.1})
    assert lab.iloc[1:].tolist() == ["up", "down", "range"] and pd.isna(lab.iloc[0])


def test_spell_lengths():
    out = stats.spell_lengths(pd.Series([np.nan, "a", "a", "b", "a"], dtype=object))
    assert out.label.tolist() == ["a", "b", "a"] and out.length.tolist() == [2, 1, 1]
