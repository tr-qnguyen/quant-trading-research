import numpy as np
import pandas as pd
import pytest

from lab.signals import volatility as vol


def series(x, start="2021-01-01"):
    return pd.Series(np.asarray(x, float), index=pd.date_range(start, periods=len(x), freq="D", tz="UTC"))


def simulate_garch(n, alpha, beta, var, seed=0):
    rng = np.random.default_rng(seed)
    r, h = np.empty(n), var
    for t in range(n):
        r[t] = np.sqrt(h) * rng.standard_normal()
        h = (1 - alpha - beta) * var + alpha * r[t] ** 2 + beta * h
    return r


def test_fit_garch_recovers_parameters():
    r = simulate_garch(4000, 0.10, 0.85, 1e-3)
    a, b, _ = vol.fit_garch(r)
    assert a == pytest.approx(0.10, abs=0.03) and b == pytest.approx(0.85, abs=0.05)


@pytest.mark.parametrize("fn", [vol.rw_forecast, vol.ewma_forecast, lambda r: vol.garch_forecast(r, 400)[0],
                                lambda r: vol.har_forecast(r ** 2, 400)], ids=["rw", "ewma", "garch", "har"])
def test_forecasts_use_only_past(fn):
    r = series(simulate_garch(800, 0.1, 0.85, 1e-3, seed=1))
    f = fn(r)
    k = 600
    shocked = r.copy()
    shocked.iloc[k:] *= 5                      # change day k and later
    g = fn(shocked)
    # forecasts up to and including day k were made before day k's return existed
    pd.testing.assert_series_equal(f.iloc[:k + 1], g.iloc[:k + 1])
    assert f.iloc[k + 1:].notna().all() and not np.allclose(f.iloc[k + 2:], g.iloc[k + 2:])


def test_rw_and_ewma_values():
    r = series([0.1, -0.1, 0.2, 0.0])
    assert vol.rw_forecast(r, 2).iloc[2] == pytest.approx((0.01 + 0.01) / 2)
    e = vol.ewma_forecast(r, lam=0.5, n0=2)
    assert e.iloc[2] == pytest.approx(0.01) and e.iloc[3] == pytest.approx(0.5 * 0.01 + 0.5 * 0.04)


def test_realized_variance_sums_intraday_squares():
    idx = pd.date_range("2024-01-01", periods=192, freq="15min", tz="UTC")
    close = pd.Series(100 * np.exp(np.tile([0.0, 0.01], 96)), index=idx)   # every M15 return is ±0.01
    rv = vol.realized_variance(pd.DataFrame({"close": close}))
    assert rv.iloc[1] == pytest.approx(96 * 0.01 ** 2, rel=1e-6)


def test_qlike_and_diebold_mariano():
    assert vol.qlike(np.array([2.0]), np.array([2.0]))[0] == pytest.approx(0)
    rng = np.random.default_rng(0)
    base = rng.uniform(1, 2, 500)
    m, stat, p = vol.diebold_mariano(base, base - 0.5 + rng.normal(0, 0.1, 500))
    assert m == pytest.approx(0.5, abs=0.02) and p < 1e-6
    m, stat, p = vol.diebold_mariano(base, base + 0.5 + rng.normal(0, 0.1, 500))
    assert p > 0.99


def simulate_gjr(n, alpha, beta, gamma, var, nu=None, seed=0):
    rng = np.random.default_rng(seed)
    z = rng.standard_t(nu, n) * np.sqrt((nu - 2) / nu) if nu else rng.standard_normal(n)
    omega = (1 - alpha - beta - gamma / 2) * var
    r, h = np.empty(n), var
    for t in range(n):
        r[t] = np.sqrt(h) * z[t]
        h = omega + (alpha + gamma * (r[t] < 0)) * r[t] ** 2 + beta * h
    return r


def test_ewma_variance_equals_ewma_forecast():
    r = series(simulate_garch(300, 0.1, 0.85, 1e-3, seed=3))
    pd.testing.assert_series_equal(vol.ewma_forecast(r, 0.9), vol.ewma_variance(r ** 2, 0.9))


def test_fit_gjr_recovers_asymmetry():
    r = simulate_gjr(5000, 0.03, 0.88, 0.12, 1e-4, seed=4)
    a, b, g, nu, _ = vol.fit_garch_family(r, asym=True)
    assert g == pytest.approx(0.12, abs=0.05) and b == pytest.approx(0.88, abs=0.05) and np.isinf(nu)


def test_fit_t_garch_recovers_fat_tails():
    r = simulate_gjr(5000, 0.08, 0.88, 0.0, 1e-4, nu=5, seed=5)
    a, b, g, nu, _ = vol.fit_garch_family(r, dist="t")
    assert 4 <= nu <= 7 and a == pytest.approx(0.08, abs=0.04) and g == 0


def test_family_loglik_gaussian_matches_article8_garch():
    r = simulate_garch(500, 0.1, 0.85, 1e-3, seed=6)
    a, b = np.array([0.05, 0.1]), np.array([0.9, 0.85])
    var = (r ** 2).mean()
    fam = vol._family_loglik(r, a, b, np.zeros(2), np.full(2, np.inf), var)
    old = vol._garch_loglik(r ** 2, a, b, var)
    assert np.allclose(2 * fam, old)


@pytest.mark.parametrize("kw", [dict(asym=True), dict(dist="t")], ids=["gjr", "t"])
def test_family_forecast_uses_only_past(kw):
    r = series(simulate_gjr(700, 0.05, 0.9, 0.05, 1e-3, seed=7))
    f, _ = vol.garch_family_forecast(r, min_days=400, **kw)
    k = 600
    shocked = r.copy()
    shocked.iloc[k:] *= 5
    g, _ = vol.garch_family_forecast(shocked, min_days=400, **kw)
    pd.testing.assert_series_equal(f.iloc[:k + 1], g.iloc[:k + 1])
    first = f.first_valid_index()                 # forecasts start on the first month start after min_days
    assert first.day == 1 and r.index.get_loc(first) >= 400 and f.loc[first:].notna().all()


# ---------------------------------------------------------------- estimator grid+pattern-v2 (2026-12-08)
def _ll(r, a, b, g):
    return float(vol._family_loglik(r, np.array([a]), np.array([b]), np.array([g]), np.array([np.inf]), (r ** 2).mean())[0])


def test_pattern_search_reaches_the_maximum_the_grid_misses_near_the_persistence_bound():
    r = simulate_gjr(3000, 0.017, 0.936, 0.087, 1e-4, seed=11)          # persistence 0.9965, close to 0.999
    a, b, g, _, _ = vol.fit_garch_family(r, asym=True)
    a0, b0, g0, _, _ = vol.fit_garch_family(r, asym=True, estimator="grid-v1")
    best = _ll(r, a, b, g)
    assert best >= _ll(r, a0, b0, g0) - 1e-9
    da, db, dg = (x.ravel() for x in np.meshgrid(*(np.arange(-0.01, 0.0101, 0.002),) * 3))
    ca, cb, cg = a + da, b + db, g + dg
    ok = vol._feasible(ca, cb, cg)
    box = vol._family_loglik(r, ca[ok], cb[ok], cg[ok], np.full(ok.sum(), np.inf), (r ** 2).mean())
    assert box.max() <= best + 1e-3                                          # no better point around the optimum


def test_garch_n_pattern_search_not_worse_than_grid():
    r = simulate_garch(2000, 0.05, 0.945, 1e-4, seed=12)
    a, b, _ = vol.fit_garch(r)
    a0, b0, _ = vol.fit_garch(r, estimator="grid-v1")
    assert _ll(r, a, b, 0.0) >= _ll(r, a0, b0, 0.0) - 1e-9 and a + b < 0.999


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_fit_fails_loudly_on_non_finite_returns(bad):
    r = simulate_gjr(500, 0.05, 0.9, 0.05, 1e-4, seed=13)
    r[100] = bad
    with pytest.raises(ValueError):
        vol.fit_garch_family(r, asym=True)
    with pytest.raises(ValueError):
        vol.fit_garch(r)


# ---------------------------------------------------------------- benchmark v3 (2026-12-08): EGARCH, GJR-t, DM ties


def simulate_egarch(n, c, alpha, beta, gamma, var, seed=0):
    rng = np.random.default_rng(seed)
    k = np.sqrt(2 / np.pi)
    r, lh = np.empty(n), np.log(var)
    for t in range(n):
        z = rng.standard_normal()
        r[t] = np.exp(lh / 2) * z
        lh = (1 - beta) * (np.log(var) + c) + beta * lh + alpha * (abs(z) - k) + gamma * z
    return r


def test_fit_egarch_recovers_parameters_including_negative_gamma():
    r = simulate_egarch(5000, 0.0, 0.12, 0.95, -0.08, 1e-4, seed=21)
    c, a, b, g, _ = vol.fit_egarch(r)
    assert a == pytest.approx(0.12, abs=0.04) and b == pytest.approx(0.95, abs=0.03)
    assert g == pytest.approx(-0.08, abs=0.03)


def test_egarch_forecast_uses_only_past():
    r = series(simulate_egarch(700, 0.0, 0.1, 0.95, -0.05, 1e-4, seed=8))
    f, p = vol.egarch_forecast(r, min_days=400)
    k = 600
    shocked = r.copy()
    shocked.iloc[k:] *= 5
    g, _ = vol.egarch_forecast(shocked, min_days=400)
    pd.testing.assert_series_equal(f.iloc[:k + 1], g.iloc[:k + 1])
    first = f.first_valid_index()
    assert first.day == 1 and r.index.get_loc(first) >= 400 and f.loc[first:].notna().all() and (f.dropna() > 0).all()
    assert list(p.columns) == ["c", "alpha", "beta", "gamma", "var"]


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_egarch_fit_fails_loudly_on_non_finite_returns(bad):
    r = simulate_egarch(500, 0.0, 0.1, 0.95, -0.05, 1e-4, seed=3)
    r[50] = bad
    with pytest.raises(ValueError):
        vol.fit_egarch(r)


def test_gjr_t_forecast_uses_only_past():
    r = series(simulate_gjr(700, 0.05, 0.9, 0.05, 1e-3, nu=6, seed=9))
    f, p = vol.garch_family_forecast(r, asym=True, dist="t", min_days=400)
    shocked = r.copy()
    shocked.iloc[600:] *= 5
    g, _ = vol.garch_family_forecast(shocked, asym=True, dist="t", min_days=400)
    pd.testing.assert_series_equal(f.iloc[:601], g.iloc[:601])
    assert np.isfinite(p.nu).all() and (p.gamma >= 0).all()


def test_diebold_mariano_identical_forecasts_is_a_tie_not_a_p_value():
    loss = np.abs(np.random.default_rng(0).standard_normal(300))
    with np.errstate(all="raise"):                     # no 0/0 division
        m, stat, p = vol.diebold_mariano(loss, loss.copy())
    assert m == 0 and np.isnan(stat) and np.isnan(p)
    assert vol.dm_status(loss, loss.copy()) == "IDENTICAL_FORECAST"
    assert vol.dm_status(loss, loss * 0.9) == "OK"
