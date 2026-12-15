import numpy as np
import pandas as pd
import pytest

from lab.signals import orderflow_l2 as of

T0 = pd.Timestamp("2026-12-10 14:00:00", tz="UTC")


def book(rows, seconds=None):
    """rows: (best_bid, bid_qty, best_ask, ask_qty, bid_band, ask_band)."""
    idx = [T0 + pd.Timedelta(seconds=s) for s in (seconds or range(len(rows)))]
    df = pd.DataFrame(rows, columns=["best_bid", "best_bid_qty", "best_ask", "best_ask_qty", "bid_qty_band", "ask_qty_band"],
                      index=pd.DatetimeIndex(idx))
    df["mid"] = (df.best_bid + df.best_ask) / 2
    df["imbalance_band"] = (df.bid_qty_band - df.ask_qty_band) / (df.bid_qty_band + df.ask_qty_band)
    return df


def test_ofi_matches_the_hand_calculation_and_is_nan_after_a_missing_second():
    b = book([(100.0, 5, 100.1, 4, 50, 40),     # s0
              (100.0, 7, 100.1, 4, 52, 40),     # s1: bid qty +2 at the same price -> e = 7 - 5 = +2
              (100.1, 3, 100.2, 6, 52, 41),     # s2: bid up (+3), ask up (+ previous ask qty 4) -> e = 3 + 4 = +7
              (100.0, 9, 100.1, 2, 50, 30)],    # s3: bid down (- previous 3), ask down (- new 2) -> e = -5
             seconds=[0, 1, 2, 3])
    assert of.ofi(b).tolist()[1:] == [2.0, 7.0, -5.0]
    gap = book([(100.0, 5, 100.1, 4, 50, 40), (100.0, 7, 100.1, 4, 52, 40)], seconds=[0, 5])
    assert np.isnan(of.ofi(gap).iloc[1])                                   # book invalid in between: no value
    assert of.rolling_sum(of.ofi(b), 2).tolist()[2:] == [9.0, 2.0]


def test_spread_and_depth_imbalance():
    b = book([(100.0, 1, 100.1, 1, 30, 10)])
    assert of.spread_bp(b).iloc[0] == pytest.approx(0.1 / 100.05 * 1e4)
    assert of.depth_imbalance(b).iloc[0] == pytest.approx(0.5)


def test_aggressor_side_lag_and_delta():
    t = pd.DataFrame({"transact_time": [T0.value // 10**6 + 100, T0.value // 10**6 + 950, T0.value // 10**6 + 1200],
                      "quantity": [2.0, 1.0, 0.5], "is_buyer_maker": ["false", "true", "True"]})
    f = of.trade_flow_1s(t, lag_ms=0)
    assert f.buy_qty.tolist() == [2.0, 0.0] and f.sell_qty.tolist() == [1.0, 0.5] and f.delta.tolist() == [1.0, -0.5]
    late = of.trade_flow_1s(t, lag_ms=100)                       # the 950 ms trade is received in the next second
    assert late.delta.tolist() == [2.0, -1.5]
    assert of.cvd(late).tolist() == [2.0, 0.5]


def test_volume_imbalance_counts_seconds_without_trades_as_zero_volume():
    t = pd.DataFrame({"transact_time": [T0.value // 10**6, T0.value // 10**6 + 3000], "quantity": [3.0, 1.0],
                      "is_buyer_maker": [False, True]})
    vi = of.volume_imbalance(of.trade_flow_1s(t, 0), 4)
    assert vi.iloc[-1] == pytest.approx((3 - 1) / 4) and vi.isna().sum() == 3


def test_depth_change_and_inferred_replenishment():
    b = book([(100.0, 5, 100.1, 4, 50, 40), (100.0, 5, 100.1, 4, 45, 40), (100.0, 5, 100.1, 4, 48, 43)])
    flow = pd.DataFrame({"buy_qty": [0.0, 0.0, 1.0], "sell_qty": [0.0, 6.0, 0.0], "delta": [0.0, -6.0, 1.0]},
                        index=b.index)
    d = of.depth_change(b, 2)
    assert d.bid.iloc[-1] == -2.0 and d.ask.iloc[-1] == 3.0
    n = of.net_replenishment(b, flow, 2)
    assert n.bid.iloc[-1] == -2.0 + 6.0 and n.ask.iloc[-1] == 3.0 + 1.0    # 6 sold into the bids, yet only -2 shown


def test_trailing_quantile_never_sees_the_current_second():
    x = pd.Series([1.0, 2.0, 3.0, 100.0])
    assert of.trailing_quantile(x, 3, 1.0).tolist()[3] == 3.0


def test_price_response_is_an_outcome_measured_after_the_event():
    b = book([(100.0, 1, 100.2, 1, 1, 1), (100.0, 1, 100.2, 1, 1, 1), (101.0, 1, 101.2, 1, 1, 1)])
    flow = pd.DataFrame({"buy_qty": [5.0, 0.0, 0.0], "sell_qty": [0.0, 0.0, 0.0], "delta": [5.0, 0.0, 0.0]}, index=b.index)
    r = of.price_response(b, flow, pd.Series(1.0, index=b.index), horizon_s=2)
    assert len(r) == 1 and r.response_bp.iloc[0] == pytest.approx((101.1 / 100.1 - 1) * 1e4)


def test_features_have_no_lookahead():
    rng = np.random.default_rng(0)
    n = 300
    secs = sorted(rng.choice(400, n, replace=False))
    bid = 100 + np.cumsum(rng.choice([-0.1, 0, 0.1], n))
    b = book([(p, q1, p + 0.1, q2, d1, d2) for p, q1, q2, d1, d2 in
              zip(bid, rng.uniform(1, 9, n), rng.uniform(1, 9, n), rng.uniform(20, 60, n), rng.uniform(20, 60, n))],
             seconds=secs)
    t = pd.DataFrame({"transact_time": T0.value // 10**6 + rng.integers(0, 400_000, 2000),
                      "quantity": rng.uniform(0, 2, 2000), "is_buyer_maker": rng.random(2000) < 0.5})
    full = of.features(b, of.trade_flow_1s(t, 300), k=10)
    for cut in (T0 + pd.Timedelta(seconds=s) for s in (50, 151, 299, 377)):
        part = of.features(b[b.index < cut], of.trade_flow_1s(t, 300).loc[lambda f: f.index < cut], k=10)
        pd.testing.assert_frame_equal(full[full.index < cut], part)


def test_per_minute_lag_follows_a_drifting_clock_and_fills_minutes_without_a_value():
    m0 = T0.value // 10**6 // 60_000
    lag = pd.Series([-1000.0, -3000.0], index=[m0, m0 + 2])          # local clock drifting behind the exchange
    t = np.array([m0 * 60_000 + 5, (m0 + 1) * 60_000, (m0 + 2) * 60_000 + 7, (m0 + 9) * 60_000, (m0 - 3) * 60_000])
    assert of.local_lag(t, lag).tolist() == [-1000, -1000, -3000, -3000, -1000]
    trades = pd.DataFrame({"transact_time": t[:3], "quantity": 1.0, "is_buyer_maker": False})
    f = of.trade_flow_1s(trades, lag)
    assert list(f.index) == [pd.Timestamp((x + l) // 1000, unit="s", tz="UTC") for x, l in zip(t[:3], [-1000, -1000, -3000])]
