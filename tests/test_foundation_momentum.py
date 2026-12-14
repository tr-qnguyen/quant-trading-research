"""Formulas of research/foundation/momentum/run.py (design.md section 2-5)."""
import numpy as np
import pandas as pd
import pytest

from lab.validation.lookahead import assert_no_lookahead
from research.foundation.momentum import run


def frame(ret):
    idx = pd.date_range("2022-01-01", periods=len(ret), freq="D", tz="UTC")
    r = pd.Series(ret, idx, dtype=float)
    return pd.DataFrame({"close": 100 * np.exp(r.fillna(0).cumsum()), "ret": r})


def test_window_sum_requires_90_percent_valid():
    r = pd.Series([0.01] * 9 + [np.nan] + [0.01] * 10)
    s, m = run.window_sum(r, 10)
    assert s.iloc[9] == pytest.approx(0.09) and m.iloc[9] == 9      # 9 of 10 valid: kept
    r2 = r.copy()
    r2.iloc[8] = np.nan
    assert np.isnan(run.window_sum(r2, 10)[0].iloc[9])                # 8 of 10: dropped
    assert np.isnan(run.window_sum(pd.Series([0.01, np.nan, 0.02]), 2)[0].iloc[1])  # n = 2 needs both


def test_ewma_sigma_recursion_and_nan_keeps_variance():
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0, 0.01, 60))
    r.iloc[40] = np.nan
    s = run.ewma_sigma(r, lam=0.9, n0=30)
    v = np.mean(r.iloc[:30] ** 2)
    assert np.isnan(s.iloc[28]) and s.iloc[29] == pytest.approx(np.sqrt(v))
    for t in range(30, 60):
        if not np.isnan(r.iloc[t]):
            v = 0.9 * v + 0.1 * r.iloc[t] ** 2
        assert s.iloc[t] == pytest.approx(np.sqrt(v))
    assert s.iloc[40] == s.iloc[39]


def test_z_is_roc_over_sigma_sqrt_valid_count():
    rng = np.random.default_rng(1)
    df = frame(rng.normal(0, 0.02, 80))
    df.loc[df.index[70], "ret"] = np.nan
    f = run.features(df, 14)
    t = 75
    roc = df.ret.iloc[t - 13:t + 1].sum()
    assert f.roc.iloc[t] == pytest.approx(roc)
    assert f.z.iloc[t] == pytest.approx(roc / (f.sigma.iloc[t] * np.sqrt(13)))


def test_outcome_skips_one_observation():
    r = pd.Series(np.arange(1, 21) / 100.0)
    y = run.outcome(r, 5)
    assert y.iloc[3] == pytest.approx(r.iloc[5:10].sum())             # rows t+2 .. t+1+h
    assert np.isnan(y.iloc[14]) and not np.isnan(y.iloc[13])


def test_features_have_no_lookahead():
    rng = np.random.default_rng(2)
    df = frame(rng.normal(0, 0.02, 400))

    def signal_fn(bars):
        d = bars["d1"]
        out = [run.features(d, n).assign(n=n) for n in run.NS]
        return pd.concat(out).rename_axis("signal_time").reset_index()[["signal_time", "n", "roc", "z"]].sort_values(
            ["signal_time", "n"]).reset_index(drop=True)

    assert_no_lookahead(signal_fn, {"d1": df}, df.index[[150, 220, 399]])


def test_rule_held_two_rows_later_with_costs_and_roll():
    df = frame([np.nan, 0.01, 0.02, np.nan, 0.03, 0.04])
    pos = pd.Series([1.0, 1, 1, 1, 0, 0], df.index)
    cost = pd.Series(0.001, df.index)
    rr = run.rule_returns(df, pos, cost, pd.Series(0.0, df.index))
    assert rr.gross.tolist() == pytest.approx([0, 0, 0.02, 0, 0.03, 0.04 * 1])
    # entry cost on row 2, roll / gap row 3 held long pays one side; exit on row 6 is beyond the data
    assert (rr.gross - rr.net).tolist() == pytest.approx([0, 0, 0.001, 0.001, 0, 0])


def test_rule_funding_paid_by_longs():
    df = frame([np.nan, 0.01, 0.01, 0.01])
    rr = run.rule_returns(df, pd.Series(-1.0, df.index), pd.Series(0.0, df.index), pd.Series(0.0001, df.index))
    assert rr.net.iloc[3] == pytest.approx(-0.01 + 0.0001)            # short receives positive funding


def test_ic_bootstrap_detects_strong_and_ignores_noise():
    rng = np.random.default_rng(3)
    x = pd.Series(rng.normal(size=600))
    strong = run.ic_bootstrap(x, x + 0.1 * rng.normal(size=600), blocks=(20,), n_boot=300)
    assert strong["ic"] > 0.9 and strong["p"] < 0.01
    noise = run.ic_bootstrap(x, pd.Series(rng.normal(size=600)), blocks=(20,), n_boot=300)
    assert noise["p"] > 0.05


def test_futures_side_cost_formula():
    df = pd.DataFrame({"close": [20000.0], "ret": [np.nan]})
    assert run.side_cost("NQ_FUT", df).iloc[0] == pytest.approx((0.62 / 2 + 0.25) / 20000)
    assert run.side_cost("ES_CASH", df).iloc[0] == pytest.approx((0.62 / 5 + 0.25) / 20000)
    assert run.side_cost("BTC", df).iloc[0] == pytest.approx(0.0006)


# ---------------------------------------------------------------- v1.1 added measures (design_v1_1.md section 3)
from research.foundation.momentum import run_v1_1 as v11


def test_hit_rate_perfect_inverse_and_baseline():
    s = pd.Series([1.0, -1, 1, -1] * 25)
    y = pd.Series([0.01, -0.02, 0.03, -0.01] * 25)
    hr = v11.hit_rate(s, y)
    assert hr["hit"] == 1.0 and hr["baseline_up"] == 0.5 and hr["excess"] == 0.5
    assert v11.hit_rate(-s, y)["hit"] == 0.0
    assert v11.hit_rate(s, y, h=5)["n_eff"] == 20
    lo, hi = v11.hit_rate(pd.Series([1.0] * 100), y)["ci"]                  # always long: hit = share up
    assert lo < 0.5 < hi and v11.hit_rate(pd.Series([1.0] * 100), y)["excess"] == 0


def test_hit_rate_drops_zero_signal_and_zero_outcome():
    hr = v11.hit_rate(pd.Series([0.0] * 10 + [1.0] * 40), pd.Series([0.01] * 45 + [0.0] * 5))
    assert hr["n"] == 35 and hr["hit"] == 1.0


def test_conditional_means_difference_and_effect_size():
    rng = np.random.default_rng(5)
    s = pd.Series(np.where(rng.random(2000) > 0.5, 1.0, -1.0))
    y = pd.Series(0.001 * s + rng.normal(0, 0.01, 2000))
    cm = v11.conditional_means(s, y, block=20, n_boot=300)
    pos, neg = y[s > 0], y[s < 0]
    assert cm["diff_bp"] == pytest.approx((pos.mean() - neg.mean()) * 1e4)
    pooled = np.sqrt(((len(pos) - 1) * pos.var() + (len(neg) - 1) * neg.var()) / (len(y) - 2))
    assert cm["d"] == pytest.approx((pos.mean() - neg.mean()) / pooled)
    assert cm["ci_bp"][0] < cm["diff_bp"] < cm["ci_bp"][1] and cm["ci_bp"][0] > 0 and cm["p"] < 0.05


def test_eval_years_respects_five_year_burn_in():
    idx = pd.date_range("2000-09-18", "2008-06-30", freq="B", tz="UTC")
    assert v11.eval_years(idx) == [2006, 2007, 2008]
    assert v11.eval_years(pd.date_range("2021-01-02", "2025-12-03", freq="D", tz="UTC")) == []


def test_year_ics_match_spearman_and_binomial_tail():
    rng = np.random.default_rng(6)
    idx = pd.date_range("2010-01-01", periods=900, freq="D", tz="UTC")
    z, y = pd.Series(rng.normal(size=900), idx), pd.Series(rng.normal(size=900), idx)
    y.iloc[5] = np.nan
    yrs = [2010, 2011]
    got = v11.year_ics(z.to_numpy(), y.to_numpy(), idx.year.to_numpy(), yrs)
    assert got[1] == pytest.approx(run.spearman(z[idx.year == 2011], y[idx.year == 2011]))
    assert got[0] == pytest.approx(run.spearman(z[idx.year == 2010], y[idx.year == 2010]))
    assert v11.binom_sf(3, 3) == pytest.approx(1 / 8) and v11.binom_sf(0, 4) == 1.0


def test_null_year_ics_shuffle_keeps_nan_positions_and_is_deterministic():
    rng = np.random.default_rng(7)
    df = frame(rng.normal(0, 0.01, 800))
    df.loc[df.index[100:103], "ret"] = np.nan
    a = v11.null_year_ics(df, [2023], draws=3, seed=1)
    b = v11.null_year_ics(df, [2023], draws=3, seed=1)
    assert set(a) == {(n, h) for n in run.NS for h in run.HS}
    assert np.array_equal(a[(14, 1)], b[(14, 1)], equal_nan=True) and a[(14, 1)].shape == (3, 1)


def test_tsmom_position_and_noskip_outcome_have_no_lookahead():
    rng = np.random.default_rng(8)
    df = frame(rng.normal(0, 0.02, 600))
    t = 400
    df2 = df.copy()
    df2.loc[df2.index[t + 1:], "ret"] *= -3
    a, b = v11.tsmom_position(df), v11.tsmom_position(df2)
    assert a.iloc[:t + 1].equals(b.iloc[:t + 1]) and a.iloc[300] != 0
    y0 = v11.outcome_noskip(df["ret"], 5)
    assert y0.iloc[10] == pytest.approx(df["ret"].iloc[11:16].sum())   # rows t+1 .. t+h
