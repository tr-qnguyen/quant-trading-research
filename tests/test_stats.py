import numpy as np
import pandas as pd
import pytest

from lab.signals import structure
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
    df = hourly(10)  # 4h: 2 full bars + 1 bar with only 2 hours -> dropped
    out = stats.resample_ohlc(df, "4h")
    assert len(out) == 2
    first = out.iloc[0]
    assert (first.open, first.high, first.low, first.close, first.volume) == (1.0, 4.5, 0.5, 4.1, 4.0)
    assert out.index[1] == pd.Timestamp("2024-01-01 04:00", tz="UTC")
    assert len(stats.resample_ohlc(df.drop(df.index[1]), "4h")) == 1  # one hour missing -> that bar is dropped


def test_describe_normal_vs_fat_tail():
    normal = stats.describe_returns(pd.Series(RNG.normal(0, 0.01, 200_000)), 365)
    assert abs(normal["excess_kurt"]) < 0.05 and normal["ann_vol"] == pytest.approx(0.01 * 365**0.5, rel=0.01)
    assert normal[">4sd_obs"] == pytest.approx(normal[">4sd_normal"], abs=15)
    laplace = stats.describe_returns(pd.Series(RNG.laplace(0, 0.01, 200_000)), 365)
    assert laplace["excess_kurt"] == pytest.approx(3.0, abs=0.3)  # Laplace: excess kurtosis = 3
    assert laplace["jb_pvalue"] < 1e-10 and laplace[">5sd_obs"] > 10 * laplace[">5sd_normal"]


def test_hill_alpha_pareto():
    x = RNG.pareto(3.0, 200_000) + 1  # tail P(X>x) = x^-3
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
    # variance changes in clusters: robust/standard -> sqrt(E[s^4]/E[s^2]^2) = sqrt(40.5/20.43) ≈ 1.41
    vol = np.repeat(RNG.choice([0.2, 3.0], size=500), 100)
    b2 = stats.acf_bands(vol * RNG.normal(size=50_000), 5)
    assert (b2["robust"] / b2["standard"]).tolist() == pytest.approx([1.41] * 5, abs=0.1)


CFG_MA = {"ma_long": 20, "ma_mid": 5, "slope_n": 5, "slope_min": 0.0}


def test_regime_ma_trends_and_warmup():
    idx = pd.date_range("2024-01-01", periods=60, freq="D", tz="UTC")
    up = structure.regime_ma(pd.Series(np.linspace(100, 200, 60), index=idx), CFG_MA)
    down = structure.regime_ma(pd.Series(np.linspace(200, 100, 60), index=idx), CFG_MA)
    assert up.iloc[:24].isna().all()  # MA20 needs 20 bars + 5-bar slope
    assert (up.iloc[24:] == "up").all() and (down.iloc[24:] == "down").all()


def test_regime_ma_pullback():
    idx = pd.date_range("2024-01-01", periods=60, freq="D", tz="UTC")
    c = pd.Series(np.r_[np.linspace(100, 200, 58), [197, 196]], index=idx)  # below MA5, above MA20
    assert structure.regime_ma(c, CFG_MA).iloc[-1] == "pullback_up"


@pytest.mark.parametrize("fn,cfg", [(structure.regime_ma, CFG_MA), (structure.regime_momentum, {"n": 10, "thr": 0.05})])
def test_regime_no_lookahead(fn, cfg):
    idx = pd.date_range("2024-01-01", periods=80, freq="D", tz="UTC")
    c = pd.Series(100 * np.exp(np.cumsum(RNG.normal(0, 0.03, 80))), index=idx)
    changed = c.copy()
    changed.iloc[50:] *= 3  # change the future
    pd.testing.assert_series_equal(fn(c, cfg).iloc[:50], fn(changed, cfg).iloc[:50])


def test_regime_momentum():
    idx = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    lab = structure.regime_momentum(pd.Series([100.0, 120.0, 100.0, 101.0], index=idx), {"n": 1, "thr": 0.1})
    assert lab.iloc[1:].tolist() == ["up", "down", "range"] and pd.isna(lab.iloc[0])


def test_spell_lengths():
    out = stats.spell_lengths(pd.Series([np.nan, "a", "a", "b", "a"], dtype=object))
    assert out.label.tolist() == ["a", "b", "a"] and out.length.tolist() == [2, 1, 1]


def days(labels, start="2024-01-01"):
    return pd.Series(labels, index=pd.date_range(start, periods=len(labels), freq="D", tz="UTC"), dtype=object)


def test_markov_counts_skips_gaps():
    s = days(["a", "a", "b", "a", None, "b", "b"]).drop(pd.Timestamp("2024-01-05", tz="UTC"))
    c1 = stats.markov_counts(s)
    assert c1.loc["a", "a"] == 1 and c1.loc["a", "b"] == 1 and c1.loc["b", "a"] == 1 and c1.loc["b", "b"] == 1
    assert c1.values.sum() == 4  # 04→06 is a gap, not counted
    c2 = stats.markov_counts(s, order=2)
    assert c2.values.sum() == 2 and c2.loc[("a", "a"), "b"] == 1 and c2.loc[("a", "b"), "a"] == 1


def test_markov_counts_nan_breaks_chain():
    c = stats.markov_counts(days(["a", np.nan, "a", "a"]))
    assert c.values.sum() == 1


def test_transition_probs_and_dwell():
    P = stats.transition_probs(pd.DataFrame([[9, 1], [5, 5]], index=["a", "b"], columns=["a", "b"]))
    assert P.loc["a", "a"] == pytest.approx(0.9)
    assert stats.dwell_time(P).tolist() == pytest.approx([10.0, 2.0])


@pytest.mark.parametrize("x,df", [(3.841459, 1), (5.991465, 2), (7.814728, 3), (11.0705, 5), (18.30704, 10), (31.41043, 20)])
def test_chi2_sf_critical_values(x, df):
    assert stats.chi2_sf(x, df) == pytest.approx(0.05, abs=1e-5)


def simulate(next_state, n, seed):
    rng = np.random.default_rng(seed)
    x = [0, 1]
    for _ in range(n):
        x.append(next_state(x, rng))
    return days([str(v) for v in x])


def test_markov_order_test_first_order_not_rejected():
    P = np.array([[0.8, 0.15, 0.05], [0.2, 0.6, 0.2], [0.1, 0.3, 0.6]])
    res = stats.markov_order_test(simulate(lambda x, rng: rng.choice(3, p=P[x[-1]]), 20000, 1))
    assert res["df"] == 12 and res["p_value"] > 0.01


def test_markov_order_test_second_order_rejected():
    # 80% repeat the state from t-2: t-1 alone is not enough to predict
    step = lambda x, rng: x[-2] if rng.random() < 0.8 else rng.integers(3)
    assert stats.markov_order_test(simulate(step, 5000, 2))["p_value"] < 1e-6
