import math
import numpy as np
import pandas as pd
import pytest

from research.phase3 import lib


def _ret(n=600, seed=0, phi=0.0):
    rng = np.random.default_rng(seed)
    e = rng.standard_normal(n) * 0.01
    r = np.empty(n)
    r[0] = e[0]
    for t in range(1, n):
        r[t] = phi * r[t - 1] + e[t]
    idx = pd.date_range("2020-01-01", periods=n, freq="D", tz="UTC")
    return pd.Series(r, idx)


def _frame(r):
    close = 100 * np.exp(r.cumsum())
    return pd.DataFrame({"close": close, "ret": r})


def test_forward_return_sums_next_h_and_needs_all():
    r = pd.Series([0.1, 0.2, np.nan, 0.4, 0.5])
    y = lib.forward_return(r, 2)
    assert y.iloc[0] == pytest.approx(np.nan, nan_ok=True)   # needs r1 + r2, r2 missing
    assert y.iloc[2] == pytest.approx(0.9)
    assert np.isnan(y.iloc[3]) and np.isnan(y.iloc[4])
    assert lib.forward_return(pd.Series([0.1, 0.2, 0.3]), 1).iloc[0] == pytest.approx(0.2)


def test_percentile_signal_uses_only_past_and_excludes_t():
    x = pd.Series(np.arange(200, dtype=float))
    p = lib.percentile_signal(x, window=150, min_obs=120)
    assert np.isnan(p.iloc[119]) and p.iloc[120] == pytest.approx(0.5)   # all 120 past values below x_t
    y = x.copy()
    y.iloc[180:] = -1e9
    assert lib.percentile_signal(y, 150, 120).iloc[:180].equals(p.iloc[:180])


def test_roc_and_logroc_have_identical_ranks():
    s = lib.momentum_signals(_frame(_ret()), 14, 365)
    d = s[["logroc", "roc"]].dropna()
    assert (d.logroc.rank() == d.roc.rank()).all()
    assert (np.sign(s.z.dropna()) == np.sign(s.logroc.reindex(s.z.dropna().index))).all()


def test_signals_have_no_lookahead():
    df = _frame(_ret())
    a = lib.momentum_signals(df, 14, 365)
    df2 = df.copy()
    df2.loc[df2.index[400:], "ret"] = 0.05
    b = lib.momentum_signals(df2, 14, 365)
    pd.testing.assert_frame_equal(a.iloc[:400], b.iloc[:400])


def test_classification_counts():
    s = pd.Series([1, 1, -1, -1, 1.0])
    y = pd.Series([1, -1, -1, 1, 1.0])
    c = lib.classification(s, y)
    assert c["accuracy"] == pytest.approx(3 / 5)
    assert c["precision_up"] == pytest.approx(2 / 3) and c["recall_up"] == pytest.approx(2 / 3)
    assert c["precision_down"] == pytest.approx(1 / 2) and c["recall_down"] == pytest.approx(1 / 2)
    assert c["majority_rate"] == pytest.approx(3 / 5)


def test_variance_ratio_iid_vs_ar1():
    vr, z, p = lib.variance_ratio(_ret(5000, 1), 2)
    assert abs(vr - 1) < 0.05 and p > 0.01
    vr, z, p = lib.variance_ratio(_ret(5000, 2, phi=0.3), 2)
    assert vr == pytest.approx(1.3, abs=0.05) and p < 1e-6       # VR(2) = 1 + rho_1
    vr, z, p = lib.variance_ratio(_ret(5000, 3, phi=-0.3), 5)
    assert vr < 1 and p < 1e-6


def test_runs_and_ljung_box():
    alt = np.array([True, False] * 50)
    runs, mu, p = lib.runs_test(alt)
    assert runs == 100 and p < 1e-6
    q, p, rho = lib.ljung_box(np.random.default_rng(0).standard_normal(2000), 5)
    assert p > 0.01 and len(rho) == 5


def test_state_labels():
    z65 = pd.Series([1.0, 1.0, -1.0, -1.0, 0.2, np.nan])
    z14 = pd.Series([0.5, -0.5, -0.5, 0.5, 3.0, 1.0])
    assert lib.momentum_states(z65, z14).tolist()[:5] == ["UP_TREND", "PULLBACK_UP", "DOWN_TREND", "REBOUND_DOWN",
                                                         "SIDEWAYS"]
    assert pd.isna(lib.momentum_states(z65, z14).iloc[5])
    c = lib.conflict_states(pd.Series([1.0, -1.0]), pd.Series([-1.0, -1.0]))
    assert c.tolist() == ["130+/65-", "130-/65-"]


def test_vol_states_no_lookahead_and_labels():
    sigma = pd.Series(np.r_[np.full(300, 1.0), np.full(10, 2.0), np.full(10, 0.5)])
    d, lvl = lib.vol_states(sigma, window=730, min_obs=250)
    assert lvl.iloc[300] == "HIGH" and lvl.iloc[315] == "LOW" and pd.isna(lvl.iloc[100])
    assert d.iloc[300] == "RISING" and d.iloc[311] == "FALLING"
    s2 = sigma.copy()
    s2.iloc[305:] = 99
    d2, l2 = lib.vol_states(s2)
    assert l2.iloc[:305].equals(lvl.iloc[:305])
    st = lib.interaction_states(pd.Series([1.0, -1.0, 0.0]), pd.Series(["RISING", "FALLING", "RISING"]),
                                pd.Series(["LOW", "LOW", "HIGH"]))
    assert st.tolist() == ["POS-RISING", "NEG-FALLING", "WEAK-HIGH"]


def test_forward_max_drawdown():
    c = pd.Series([100, 110, 99, 120, 60.0])
    m = lib.forward_max_drawdown(c, horizon=3)
    assert m.iloc[0] == pytest.approx(1 - 99 / 110)
    assert m.iloc[1] == pytest.approx(1 - 60 / 120)
    assert np.isnan(m.iloc[2])


def test_pool_quantiles_exclude_current():
    z = pd.Series(np.arange(300, dtype=float))
    q = lib.standardized_pool_quantiles(z, [0.5], min_obs=250)
    assert np.isnan(q.iloc[249, 0]) and q.iloc[250, 0] == pytest.approx(124.5)


def test_reaction_lag_step_change():
    r = pd.Series(np.r_[np.full(400, 0.01) * np.tile([1, -1], 200), np.full(60, 0.05) * np.tile([1, -1], 30)])
    instant = pd.Series(np.sqrt((r ** 2).rolling(5).mean()).shift(1).to_numpy())
    slow = pd.Series(np.r_[np.full(410, 0.01), np.full(50, 0.05)])
    out, events = lib.reaction_lags(r, {"instant": instant, "slow": slow})
    assert len(events) >= 1
    assert out["instant"]["median"] < out["slow"]["median"]


def test_simulators_scale_and_sources():
    rng = np.random.default_rng(0)
    assert lib.sim_normal(0.02, 1, 200000, rng).std() == pytest.approx(0.02, rel=0.01)
    assert lib.sim_student(0.02, 5.0, 1, 400000, rng).std() == pytest.approx(0.02, rel=0.03)
    pool = np.array([-1.0, 1.0])
    p = lib.sim_fhs_ewma(0.0004, pool, 3, 10, rng)
    assert np.allclose(np.abs(p[:, 0]), 0.02) and np.allclose(np.abs(p[:, 1]), 0.02)   # h stays 0.0004 when z^2 = 1
    past = np.array([0.1, 0.2, 0.3])
    b = lib.sim_stationary_bootstrap(past, 5, 50, rng, mean_block=3)
    assert set(np.round(b.ravel(), 6)) <= {0.1, 0.2, 0.3}
    g = lib.sim_fhs_gjr(0.0004, pool, (0.0, 0.0, 0.0, 0.0001), 2, 10, rng)
    assert np.allclose(np.abs(g[:, 1]), 0.01)                                          # omega = var when a=b=g=0
    assert 3.5 <= lib.student_nu(rng.standard_t(5, 100000)) <= 8


def test_path_metrics_deterministic():
    sim = np.tile(np.array([[0.01] * 20]), (100, 1))
    sim[:50] *= -1
    m = lib.path_metrics(sim, np.full(20, 0.01), sigma=0.01)
    assert m[1]["pit"] == pytest.approx(1.0) and not m[1]["var1_hit"]
    assert m[20]["p_touch"] == pytest.approx(0.5) and not m[20]["touch"]
    assert m["mdd"]["realized"] == pytest.approx(0.0)


def test_book_walk_cost():
    from research.phase3.book_sample import walk_cost
    levels = [[100.0, 1.0], [101.0, 10.0]]
    assert walk_cost(levels, 50) == pytest.approx(0.0)
    cost = walk_cost(levels, 100 + 101)                      # 1 unit at 100, 1 unit at 101
    assert cost == pytest.approx((201 / 2 / 100 - 1) * 1e4)
    assert np.isnan(walk_cost(levels, 1e9))


def test_liquidation_distance():
    from research.phase3.qqq_checks import liquidation_distance
    long_d, short_d = liquidation_distance(10, 0.025)
    assert long_d == pytest.approx(1 - 0.9 / 0.975)
    assert short_d == pytest.approx(1.1 / 1.025 - 1)
    assert liquidation_distance(1, 0.025)[0] == pytest.approx(1.0)  # 1x long: price must go to 0


def _hourly(start_utc, n, price=2000.0):
    idx = pd.date_range(start_utc, periods=n, freq="h", tz="UTC")
    return pd.DataFrame({"open": price, "high": price, "low": price, "close": price, "volume": 1.0}, index=idx)


def test_xau_session_dates_follow_new_york_dst():
    from research.phase3.xau import session_dates
    # winter (EST, UTC-5): 22:00 UTC = 17:00 NY -> next session; 21:00 UTC = 16:00 NY -> same day
    t = pd.DatetimeIndex(["2024-01-09 21:00", "2024-01-09 22:00", "2024-07-09 20:00", "2024-07-09 21:00"], tz="UTC")
    d = session_dates(t)
    assert [str(x.date()) for x in d] == ["2024-01-09", "2024-01-10", "2024-07-09", "2024-07-10"]
    sunday_open = pd.DatetimeIndex(["2024-01-07 23:00"], tz="UTC")       # Sunday 18:00 NY folds into Monday
    assert str(session_dates(sunday_open)[0].date()) == "2024-01-08"


def test_xau_sessions_close_and_holidays():
    from research.phase3.xau import easter, holiday, sessions
    h = _hourly("2024-01-07 23:00", 23)                                  # Monday session 18:00 Sun .. 16:00 Mon NY
    h.loc[h.index[-1], "close"] = 2010.0
    s = sessions(h)
    assert len(s) == 1 and s.close.iloc[0] == 2010.0 and s.n_bars.iloc[0] == 23 and s.last_hour_ny.iloc[0] == 16
    assert s.close_time.iloc[0] == pd.Timestamp("2024-01-08 22:00", tz="UTC")
    assert easter(2024) == pd.Timestamp("2024-03-31").date() and holiday("2024-03-29") and not holiday("2024-03-28")
    assert holiday("2023-12-25") and holiday("2024-01-02") and not holiday("2024-01-03")


def test_xau_g4_classification():
    from research.phase3.xau import g4_moves, sessions
    h = _hourly("2024-01-08 23:00", 23 * 3 + 2)
    c = h.close.to_numpy().copy()
    c[5] = 2200.0                         # spike up then back: spike-reversal inside a session
    c[40:] = 2200.0                       # level shift mid session 2, confirmed by GC
    c[60:] = 1950.0                       # a drop that GC does not confirm
    h["close"] = c
    h["high"], h["low"] = np.maximum(h.high, c), np.minimum(h.low, c)
    s = sessions(h)
    gc = pd.Series([0.0, 0.09, 0.0], index=s.index[:3])
    rows, blank = g4_moves(h, s, gc)
    kinds = [r["kind"] for r in rows]
    assert kinds[0] == "spike_reversal"
    assert "cross_source_explained" in kinds and kinds[-1] == "unexplained"
    assert len(blank) >= 1


def test_recommend_prefers_simpler_when_not_significant():
    from research.phase3.run import recommend
    res = {"h1": {"RW30": {"qlike": 2.0}, "EWMA94": {"qlike": 1.9}, "HAR-RV": {"qlike": 1.8}},
           "h2": {"RW30": {"qlike": 2.0}, "EWMA94": {"qlike": 1.9}, "HAR-RV": {"qlike": 1.8}}}
    tests = [{"h": h, "model": m, "p_holm": 0.01} for h in (1, 2) for m in ("EWMA94", "HAR-RV")]
    pair = [{"h": h, "base": "EWMA94", "model": "HAR-RV", "p_two_sided": 0.06} for h in (1, 2)]
    assert recommend(["RW30", "EWMA94", "HAR-RV"], res, tests, pair)[0] == "EWMA94"
    pair = [{"h": h, "base": "EWMA94", "model": "HAR-RV", "p_two_sided": 0.01} for h in (1, 2)]
    assert recommend(["RW30", "EWMA94", "HAR-RV"], res, tests, pair)[0] == "HAR-RV"
    tests = [{"h": h, "model": m, "p_holm": 0.2} for h in (1, 2) for m in ("EWMA94", "HAR-RV")]
    assert recommend(["RW30", "EWMA94", "HAR-RV"], res, tests, pair)[0] == "RW30"


def test_mean_ci_needs_two_blocks():
    from research.phase3.run import mean_ci
    assert np.isnan(mean_ci(np.arange(30.0))["ci"][0])
    assert np.isfinite(mean_ci(np.random.default_rng(0).standard_normal(200))["ci"][0])


def test_xau_returns_across_data_gaps_are_nan():
    from research.phase3.xau import hourly_returns
    h = pd.concat([_hourly("2024-01-08 00:00", 3, 2000.0), _hourly("2024-03-04 00:00", 3, 2500.0)])
    r = hourly_returns(h)
    assert np.isnan(r.iloc[3]) and r.iloc[4] == pytest.approx(0.0)


def test_mc_charts_render_from_dashboard_status(tmp_path):
    import json
    from lab.live import mc_charts
    band = {c: {"log_return": [math.log(0.9 + i * 0.02), math.log(1.1 - i * 0.02)], "price": [90 + i * 2, 110 - i * 2]}
            for i, c in enumerate(("98%", "90%", "80%"))}
    band["touch_close_basis"] = {"2%": {"down": 0.3, "up": 0.25}}
    a = {"probability_band": {"method": "FHS", "bands": {"1d": band}, "warning": "w"}, "evidence_label": "PARTIAL",
         "data_freshness": {"last_closed_bar_utc_day": "2026-12-09"}, "volatility": {"sigma_1d_pct": 2.0, "regime": "HIGH"}}
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"generated_utc": "2026-12-10T00:00", "assets": {"BTC": a, "XAU": {"status": "BLOCKED"}}}))
    html = mc_charts.section({"BTC": 101.0}, path=p)
    assert html.count("<svg") == 2 and "now 101.00" in html and "close 100.00" in html and "BLOCKED" in html
    assert mc_charts.section(path=tmp_path / "missing.json") == ""
