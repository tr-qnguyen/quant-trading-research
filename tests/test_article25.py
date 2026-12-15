import numpy as np
import pandas as pd
import pytest

from lab.live import state
from research.article25 import model as md
from research.article25 import run as ru

T = pd.Timestamp("2024-03-01", tz="UTC")


def test_logistic_regression_recovers_known_coefficients_and_leaves_the_intercept_unpenalised():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(20_000, 2))
    y = (rng.random(20_000) < 1 / (1 + np.exp(-(0.5 + 1.0 * X[:, 0] - 2.0 * X[:, 1])))).astype(float)
    w = md.lr_fit(X, y, lam=0.0)
    assert np.allclose(w, [0.5, 1.0, -2.0], atol=0.08)
    shrunk = md.lr_fit(X, y, lam=5_000.0)
    assert abs(shrunk[1]) < abs(w[1]) and abs(shrunk[2]) < abs(w[2])
    only_intercept = md.lr_fit(np.zeros((1000, 1)), np.r_[np.ones(800), np.zeros(200)], lam=100.0)
    assert md.lr_predict(only_intercept, np.zeros((1, 1)))[0] == pytest.approx(0.8, abs=1e-6)


def test_isotonic_regression_pools_violators_and_predicts_a_step_function():
    starts, vals = md.isotonic_fit(np.array([1, 2, 3, 4, 5.0]), np.array([0, 1, 0, 1, 1.0]))
    assert list(vals) == [0.0, 0.5, 1.0, 1.0] and list(starts) == [1.0, 2.0, 4.0, 5.0]   # equal blocks need no merge
    assert list(md.isotonic_predict((starts, vals), np.array([0.5, 2.5, 3.9, 9]))) == [0.0, 0.5, 0.5, 1.0]
    s2, v2 = md.isotonic_fit(np.array([1, 1, 2.0]), np.array([1, 0, 0.0]))     # tied x pooled first
    assert list(v2) == [pytest.approx(1 / 3)]


def test_scores_clip_monte_carlo_zeros():
    assert md.brier(np.array([0.2]), np.array([1.0]))[0] == pytest.approx(0.64)
    assert md.log_loss(np.array([0.0]), np.array([1.0]))[0] == pytest.approx(-np.log(md.P_CLIP[0]))


def test_block_bootstrap_ci_brackets_the_mean_and_index_has_the_right_shape():
    rng = np.random.default_rng(1)
    idx = md.block_index(23, 5, rng)
    assert len(idx) == 23 and idx.max() < 23
    assert np.all(np.diff(idx[:5]) == 1)
    x = np.random.default_rng(2).normal(1.0, 1.0, 500)
    lo, hi = md.boot_ci(lambda i: x[i].mean(), len(x), n_boot=300)
    assert lo < x.mean() < hi and hi - lo < 0.4


def test_target_first_maps_long_and_short_to_the_right_levels():
    sigma = 0.01
    up_then_down = np.r_[np.linspace(0, 0.02, 20), np.linspace(0.02, -0.03, 76)][None, :]
    long_p, short_p = ru.target_first(up_then_down, sigma, "B1")         # target 1.5 sigma above hit first
    assert (long_p, short_p) == (1.0, 0.0)
    down = -np.linspace(0, 0.03, 96)[None, :]
    assert ru.target_first(down, sigma, "B1") == (0.0, 1.0)              # SHORT target 1.5 sigma below


def test_risk_matches_the_board_calculator_formula():
    loss, rr = ru.risk_and_rr("LONG", 100.0, 99.0, 101.5, atr15=0.5, rate=0.0001, interval_h=8, hold_h=24)
    fill = 100.01
    stop_fill = 99.0 - max(0.0002 * 99.0, 0.1 * 0.5)
    funding = 0.0001 * fill * 3
    exp_loss = fill - stop_fill + 0.0005 * fill + 0.0005 * stop_fill + funding
    exp_gain = 101.5 - fill - 0.0005 * fill - 0.0002 * 101.5 - funding
    assert loss == pytest.approx(exp_loss) and rr == pytest.approx(exp_gain / exp_loss)
    loss_s, _ = ru.risk_and_rr("SHORT", 100.0, 101.0, 98.5, atr15=0.5, rate=0.0001, interval_h=8, hold_h=24)
    assert loss_s < exp_loss + 0.1                                       # a short receives positive funding: no cost


def test_taker_imbalance_uses_only_the_four_bars_closed_by_t():
    idx = pd.date_range(T - pd.Timedelta("2h"), T + pd.Timedelta("1h"), freq="15min")
    flow = pd.DataFrame({"volume": 10.0, "taker_buy_volume": 5.0}, index=idx)
    flow.loc[T - pd.Timedelta("15min"), "taker_buy_volume"] = 10.0       # the last closed bar: all buys
    x = ru.taker_imbalance(flow, pd.DatetimeIndex([T]))[0]
    assert x == pytest.approx(10 / 40)
    flow.loc[T:, "taker_buy_volume"] = 0.0                               # the bar opening at t is the future
    assert ru.taker_imbalance(flow, pd.DatetimeIndex([T]))[0] == pytest.approx(x)
    gap = flow.drop(T - pd.Timedelta("30min"))
    assert np.isnan(ru.taker_imbalance(gap, pd.DatetimeIndex([T]))[0])


def test_funding_and_open_interest_are_taken_as_of_t():
    funding = pd.DataFrame({"rate": [0.0001, 0.0003], "interval_hours": [8.0, 8.0]},
                           index=pd.DatetimeIndex([T - pd.Timedelta("8h"), T + pd.Timedelta("2ms")]))
    rate, interval = ru.last_funding(funding, pd.DatetimeIndex([T]))
    assert rate[0] == 0.0001 and interval[0] == 8.0                      # paid 2 ms after t: not known at t
    oi_idx = pd.date_range(T - pd.Timedelta("25h"), T + pd.Timedelta("1h"), freq="5min")
    oi = pd.DataFrame({"open_interest": np.arange(len(oi_idx), dtype=float) + 100}, index=oi_idx)
    got = ru.oi_change(oi, pd.DatetimeIndex([T]))[0]
    now, before = oi.open_interest[T - pd.Timedelta("5min")], oi.open_interest[T - pd.Timedelta("24h5min")]
    assert got == pytest.approx(np.log(now / before))


def test_previous_day_extremes_need_a_complete_utc_day():
    idx = pd.date_range(T - pd.Timedelta("1D"), T + pd.Timedelta("6h"), freq="15min", inclusive="left")
    bars = pd.DataFrame({"high": 2.0, "low": 1.0, "close": 1.5}, index=idx)
    hi, lo = ru.prev_day_extremes(bars, pd.DatetimeIndex([T + pd.Timedelta("4h")]))
    assert (hi[0], lo[0]) == (2.0, 1.0)
    hi, _ = ru.prev_day_extremes(bars.drop(idx[3]), pd.DatetimeIndex([T + pd.Timedelta("4h")]))
    assert np.isnan(hi[0])


def test_periods_keep_the_gap_before_the_opened_year_and_stop_before_december_2026():
    t = pd.DatetimeIndex(["2025-12-01 20:00", "2025-12-02 00:00", "2025-12-03 00:00", "2026-11-29 20:00",
                          "2026-11-30 00:00"], tz="UTC")
    assert list(ru.period_of(t)) == ["A", "", "B", "B", ""]
    assert ru.LAST_A + pd.Timedelta(hours=24) < pd.Timestamp("2025-12-03", tz="UTC")
    assert ru.LAST_B + pd.Timedelta(hours=24) + pd.Timedelta("5min") < ru.DATA_END
    assert state.BAR == pd.Timedelta("15min")


def test_plan_rows_keep_the_side_text_next_to_the_numeric_direction_feature():
    assert "side" not in ru.FEATURES and "dir" in ru.FEATURES and len(ru.FEATURES) == 10


def test_zero_open_interest_is_missing_not_infinite():
    oi_idx = pd.date_range(T - pd.Timedelta("25h"), T, freq="5min")
    oi = pd.DataFrame({"open_interest": 100.0}, index=oi_idx)
    oi.loc[T - pd.Timedelta("5min"), "open_interest"] = 0.0
    assert np.isnan(ru.oi_change(oi, pd.DatetimeIndex([T]))[0])


def test_decision_value_with_no_accepted_plan_cannot_pass_condition_4():
    from research.article25 import evaluate as ev
    test = pd.DataFrame({"t": pd.date_range(T, periods=40, freq="4h"), "p_LR": 0.1, "rr": 1.4,
                         "net_r": np.linspace(-1, 1, 40)})
    dv = ev.decision_value(test)
    assert dv["accepted"] == 0 and np.isnan(dv["ci95"][0])
    cmp = {l: {b: {"ci95": (-1.0, -0.5), "years": {}} for b in ev.BENCH} for l in ev.LOSSES}
    assert ev.decide(cmp, [], dv)["4_accept_beats_reject"] is False
