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
