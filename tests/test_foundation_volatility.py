import numpy as np
import pandas as pd

from lab.signals import volatility as vol
from research.foundation.volatility import run as fv


def _returns(n, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(0, 0.01, n), index=pd.date_range("2020-01-01", periods=n, freq="D"))


def _unchanged_before(fn, r, t):
    """Forecasts for days <= t must not change when returns after day t-1 change (forecast t uses returns < t)."""
    a = fn(r)
    r2 = r.copy()
    r2.iloc[t:] *= 5
    b = fn(r2)
    return np.allclose(a.iloc[:t + 1].to_numpy(), b.iloc[:t + 1].to_numpy(), equal_nan=True)


def test_light_forecasts_use_past_only():
    r = _returns(200)
    for k in ("RW30", "EWMA94"):
        assert _unchanged_before(lambda x: fv.light_forecasts(x)[k], r, 120)
    assert _unchanged_before(lambda x: fv.rw30_sessions(x ** 2), r, 120)


def test_gjr_forecast_uses_past_only():
    r = _returns(420, seed=1)
    t = int(np.flatnonzero(r.index == "2020-11-15")[0])           # mid-month, after the first refit
    assert _unchanged_before(lambda x: vol.garch_family_forecast(x, asym=True, min_days=300)[0], r, t)


def test_gold_session_frame_folds_weekend_into_monday():
    open_days = pd.date_range("2026-01-01", "2026-01-12", freq="D", tz="UTC")     # Thu .. Mon
    close = pd.Series(np.exp(np.arange(len(open_days)) * 0.01), index=open_days + pd.Timedelta(days=1))
    g = fv.gold_session_frame(pd.DataFrame({"close": close}))
    fri, mon = pd.Timestamp("2026-01-02"), pd.Timestamp("2026-01-05")
    assert g.loc[fri, "days"] == 1 and g.loc[mon, "days"] == 3 and g.loc[mon, "complete"]
    assert np.isclose(g.loc[mon, "R"], 0.03) and np.isclose(g.loc[mon, "v"], 3 * 0.01 ** 2)
    assert (g.index.day_of_week < 5).all()


def test_regimes_use_past_only():
    h = pd.Series(np.r_[np.ones(300), 4.0, np.ones(10)], index=pd.date_range("2020-01-01", periods=311, freq="D"))
    reg = fv.regimes(h)
    assert reg.iloc[0] == "UNDEFINED" and reg.iloc[300] == "HIGH"
    h2 = h.copy()
    h2.iloc[301:] = 100.0
    assert (fv.regimes(h2).iloc[:301] == reg.iloc[:301]).all()


def test_evaluate_calibrated_model_on_normal_data():
    rng = np.random.default_rng(3)
    idx = pd.date_range("2000-01-01", periods=4000, freq="D")
    h = pd.Series(0.0001 * np.exp(rng.normal(0, 0.3, 4000)), index=idx)
    r = pd.Series(rng.normal(0, 1, 4000) * np.sqrt(h), index=idx)
    bench = pd.Series(0.0001, index=idx)
    m = fv.evaluate(r, h, bench, ("2000-01-01", "2100-01-01"))
    assert abs(m["mean_z2"] - 1) < 0.08
    assert abs(m["coverage"]["1.96"]["observed"] - 0.05) < 0.012
    assert m["qlike_gain_vs_rw30"] > 0 and m["dm_p_better"] < 0.05
    assert abs(m["mz"]["b"] - 1) < 0.3
    c = fv.criteria(m, holm_p=0.01)
    assert c["criteria"]["N"] and c["criteria"]["C1"] and c["criteria"]["C2"]


def test_criteria_small_sample_never_validated():
    m = {"n": 225, "qlike_gain_vs_rw30": 0.1, "dm_p_two_sided": 0.01, "mean_z2": 1.0,
         "coverage": {"1.645": {"observed": 0.1}, "1.96": {"observed": 0.05}, "2.576": {"observed": 0.01}},
         "by_year": {2026: {"n": 225, "gain": 0.1, "mean_z2": 1.0}}, "by_regime": {}}
    assert fv.criteria(m, 0.01)["status"] == "NOT VALIDATED"
    assert fv.criteria(dict(m, n=600), 0.01)["status"] == "VALIDATED"
    assert fv.criteria(dict(m, n=600, mean_z2=1.3), 0.01)["status"] == "PARTIAL"


def test_nw_ols_recovers_slope():
    rng = np.random.default_rng(4)
    x = rng.normal(size=2000)
    a, b, se, r2 = fv.nw_ols(2 + 3 * x + rng.normal(size=2000), x)
    assert abs(b - 3) < 0.1 and abs(a - 2) < 0.1 and 0 < se < 0.1


# ---------------------------------------------------------------- v1.1 added measures (design_v1_1.md section 3)
import pytest

from research.article15.run import kupiec
from research.foundation.volatility import run_v1_1 as v11


def test_christoffersen_counts_and_clustered_hits():
    hits = np.array([0, 0, 1, 1, 0, 1, 0, 0, 0, 1], bool)
    c = v11.christoffersen(hits)
    assert (c["n00"], c["n01"], c["n10"], c["n11"]) == (3, 3, 2, 1)
    clustered = np.r_[np.zeros(950, bool), np.ones(50, bool)]
    iid = np.random.default_rng(12).random(5000) < 0.05
    assert v11.christoffersen(clustered)["p_ind"] < 1e-6
    assert v11.christoffersen(iid)["p_ind"] > 0.05


def test_lr_uc_matches_kupiec_and_var_block():
    rng = np.random.default_rng(9)
    z = rng.normal(size=5000)
    hits = z < -v11.VAR_Q[0.05]
    assert 2 * fv.norm_sf(np.sqrt(v11.lr_uc(hits, 0.05))) == pytest.approx(kupiec(hits, 0.05))
    vb = v11.var_block(z, 0.01, "lower")
    assert vb["count"] == int((z < -2.3263478740408408).sum()) and vb["p_cc"] == pytest.approx(
        np.exp(-(vb["lr_uc"] + vb["lr_ind"]) / 2))


def test_es_ratio_and_z2_under_and_over_stated_risk():
    rng = np.random.default_rng(102)   # 203 exceedances of 200 expected
    z = rng.normal(size=20000)
    assert v11.es_normal(0.01) == pytest.approx(2.6652, rel=1e-3)                          # phi(2.3263)/0.01
    ok = v11.es_test(z, 0.01, n_boot=500, n_sim=500)
    assert abs(ok["ratio"] - 1) < 0.08 and ok["ci"][0] < 1 < ok["ci"][1] and ok["z2_p"] > 0.05
    fat = v11.es_test(1.5 * z, 0.01, n_boot=500, n_sim=500)                                 # sigma 1.5x too low
    assert fat["ratio"] > 1.05 and fat["ci"][0] > 1 and fat["z2"] < -0.5 and fat["z2_p"] < 0.01
    hit = z < -v11.VAR_Q[0.01]
    assert ok["z2"] == pytest.approx((z * hit).sum() / (len(z) * 0.01 * v11.es_normal(0.01)) + 1)


def test_persistence_gjr_and_egarch_and_stability_by_year():
    p = pd.DataFrame({"alpha": [0.01, 0.02], "beta": [0.9, 0.91], "gamma": [0.1, 0.08], "nu": np.inf, "var": 1.0},
                     index=pd.to_datetime(["2005-01-03", "2006-01-02"]))
    assert v11.persistence(p).tolist() == pytest.approx([0.96, 0.97])
    e = pd.DataFrame({"c": [-0.5], "alpha": [0.03], "beta": [0.98], "gamma": [-0.1], "var": 1.0},
                     index=pd.to_datetime(["2005-01-03"]))
    assert v11.persistence(e).tolist() == [0.98]
    st = v11.param_stability(p)
    assert st["range"] == pytest.approx([0.96, 0.97]) and st["by_year"]["2006"]["mean"] == pytest.approx(0.97)


def test_diagnostics_window_and_forecast_alignment():
    rng = np.random.default_rng(11)
    idx = pd.date_range("2000-01-01", periods=3000, freq="D")
    h = pd.Series(0.0001 * np.exp(rng.normal(0, 0.3, 3000)), index=idx)
    r = pd.Series(rng.normal(size=3000) * np.sqrt(h), index=idx)
    d = v11.diagnostics(r, h, pd.Series(0.0001, index=idx), ("2002-01-01", "2100-01-01"))
    assert d["first"] == "2002-01-01" and abs(d["mean_z2"] - 1) < 0.1
    assert d["var"]["lower"]["0.05"]["kupiec_p"] > 0.01
    shifted = v11.diagnostics(r, h.shift(1), pd.Series(0.0001, index=idx), ("2002-01-01", "2100-01-01"))
    assert shifted["mean_z2"] > d["mean_z2"]   # a misaligned forecast is worse calibrated: alignment matters
