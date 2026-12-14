import numpy as np
import pandas as pd
import pytest

from lab.backtest import engine, metrics, trials
from lab.validation.lookahead import LookAheadError, assert_no_lookahead

UTC = "UTC"
NO_FUNDING = pd.DataFrame({"rate": [], "mark_price": []}, index=pd.DatetimeIndex([], tz=UTC, name="funding_time"))
CFG = dict(engine.BASE_CFG, atr_n=1, slip_entry=0.0, slip_stop_atr=0.0)


def ohlc(rows, start="2024-01-01"):
    idx = pd.date_range(start, periods=len(rows), freq="15min", tz=UTC)
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float)


def setup(df, bar, side, stop, tp):
    return {"signal_time": df.index[bar], "side": side, "stop": stop, "tp": tp}


def run(df, rows, cfg=CFG, mark=None, funding=NO_FUNDING):
    return engine.run_backtest(pd.DataFrame(rows), df, df if mark is None else mark, funding, cfg)


def random_walk(n, seed, vol=0.003):
    rng = np.random.default_rng(seed)
    c = 30000 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.r_[30000, c[:-1]]
    wick = np.abs(rng.normal(0, vol / 2, n)) * c
    return ohlc(np.c_[o, np.maximum(o, c) + wick, np.minimum(o, c) - wick, c])


# --- Tier A #4: hand-computed trades ---

HAND = ohlc([
    [100, 100.5, 99.5, 100],      # 0 signal A (long)
    [100, 101, 99.5, 100.5],      # 1 entry A at 100
    [100.5, 102, 100, 101.5],     # 2
    [101.5, 104.5, 101, 104],     # 3 A hits tp 104
    [104, 104.5, 103, 103.5],     # 4 signal B (short)
    [103.5, 104, 103, 103.8],     # 5 entry B at 103.5
    [103.8, 107, 103.5, 106.5],   # 6 B hits stop 106
    [106.5, 107, 106, 106.2],     # 7 signal C (long)
    [106, 106.8, 105.5, 106.5],   # 8 entry C at 106
    [104, 104.5, 103, 103.5],     # 9 C gaps below stop 105 -> fills at the open 104
    [103.5, 104, 103, 103.8],     # 10 signal D (long)
    [104, 104.5, 103.6, 104.2],   # 11 entry D at 104
    [104.2, 106.5, 102.5, 104],   # 12 D touches stop 103 and tp 106 -> stop first, ambiguous
    [104, 104.2, 103.5, 103.6],   # 13 signal E (short)
    [103.6, 103.8, 103.2, 103.4], # 14 entry E at 103.6
    [103.4, 103.6, 103, 103.2],   # 15 last bar: E closes at 103.2
])


def test_hand_computed_trades():
    rows = [setup(HAND, 0, 1, 98, 104), setup(HAND, 4, -1, 106, 98), setup(HAND, 7, 1, 105, 110),
            setup(HAND, 10, 1, 103, 106), setup(HAND, 13, -1, 105, 95)]
    trades, skipped = run(HAND, rows)
    assert skipped.empty
    assert trades.exit_reason.tolist() == ["tp", "stop", "stop", "stop", "end"]
    assert trades.ambiguous.tolist() == [False, False, False, True, False]
    taker, maker, slip = 0.0005, 0.0002, 0.0002

    # A: equity 1000, risk 20, qty = 20 / (100 - 98) = 10
    net_a = 10 * (104 - 100) - taker * 10 * 100 - maker * 10 * 104
    # B: risk 2% of 1000 + net_a, qty = risk / 2.5; stop fill 106 + 106 * slip
    risk_b = 0.02 * (1000 + net_a)
    qb = risk_b / 2.5
    fill_b = 106 + 106 * slip
    net_b = -qb * (fill_b - 103.5) - taker * qb * 103.5 - taker * qb * fill_b
    # C: gap -> fill at open 104 minus slippage
    risk_c = 0.02 * (1000 + net_a + net_b)
    qc = risk_c / 1
    fill_c = 104 - 104 * slip
    net_c = qc * (fill_c - 106) - taker * qc * 106 - taker * qc * fill_c
    # D: stop 103 wins over tp in the same bar
    risk_d = 0.02 * (1000 + net_a + net_b + net_c)
    qd = risk_d / 1
    fill_d = 103 - 103 * slip
    net_d = qd * (fill_d - 104) - taker * qd * 104 - taker * qd * fill_d
    # E: still open at the end, closed at the last close 103.2
    risk_e = 0.02 * (1000 + net_a + net_b + net_c + net_d)
    qe = risk_e / (105 - 103.6)
    net_e = -qe * (103.2 - 103.6) - taker * qe * 103.6 - taker * qe * 103.2

    np.testing.assert_allclose(trades.net_pnl, [net_a, net_b, net_c, net_d, net_e], rtol=1e-12)
    np.testing.assert_allclose(trades.exit_fill, [104, fill_b, fill_c, fill_d, 103.2], rtol=1e-12)
    np.testing.assert_allclose(trades.gross_pnl, [40, -qb * 2.5, qc * (104 - 106), qd * (103 - 104), qe * 0.4])
    assert trades.qty.iloc[0] == 10 and trades.margin.iloc[0] == 100 and trades.leverage.iloc[0] == 10
    assert trades.liq_price.iloc[0] == pytest.approx((100 - 100 / 10) / (1 - 0.004))


# --- Tier A #1: buy and hold ---

def test_buy_and_hold_matches_price_change_minus_fees():
    df = random_walk(3000, 1)
    trades, _ = run(df, [setup(df, 0, 1, 1.0, 1e9)])
    tr = trades.iloc[0]
    assert tr.exit_reason == "end"
    entry, last = df.open.iloc[1], df.close.iloc[-1]
    engine_return = tr.net_pnl / (tr.qty * entry)
    expected = last / entry - 1 - 0.0005 - 0.0005 * last / entry
    assert abs(engine_return - expected) < 1e-4


# --- Tier A #2: random signals lose about the costs ---

def test_random_signals_ev_is_minus_costs():
    df = random_walk(60000, 2)
    rng = np.random.default_rng(3)
    bars = np.sort(rng.choice(np.arange(20, len(df) - 2), 1000, replace=False))
    c = df.close.to_numpy()
    sides = rng.choice([-1, 1], len(bars))
    rows = [{"signal_time": df.index[b], "side": s, "stop": c[b] * (1 - s * 0.01), "tp": c[b] * (1 + s * 0.01)}
            for b, s in zip(bars, sides)]
    trades, skipped = run(df, rows, dict(engine.BASE_CFG, max_open=10**6))
    assert len(trades) > 900
    se = trades.gross_r.std() / np.sqrt(len(trades))
    assert abs(trades.gross_r.mean()) < 3 * se                     # no edge before costs
    cost_r = (trades.gross_r - trades.net_r).mean()
    assert cost_r > 0
    assert abs(trades.net_r.mean() + cost_r) < 3 * se              # EV after costs ~ -costs


# --- Tier A #3: look-ahead detection ---

def test_peeking_signal_is_caught():
    df = random_walk(400, 4)

    def peeking(b):
        m = b["15m"]
        up_next = m.close.shift(-1) > m.close                      # uses close[t+1]
        t = m.index[up_next.to_numpy()]
        return pd.DataFrame({"signal_time": t, "side": 1})

    def honest(b):
        m = b["15m"]
        t = m.index[(m.close > m.close.shift(1)).to_numpy()]
        return pd.DataFrame({"signal_time": t, "side": 1})

    cuts = df.index[[100, 250]]
    with pytest.raises(LookAheadError):
        assert_no_lookahead(peeking, {"15m": df}, cuts)
    assert_no_lookahead(honest, {"15m": df}, cuts)


def test_engine_fills_only_after_the_signal_bar():
    trades, skipped = run(HAND, [setup(HAND, 0, 1, 98, 104), setup(HAND, 15, 1, 98, 120),
                                 {"signal_time": HAND.index[2] + pd.Timedelta("5min"), "side": 1, "stop": 98,
                                  "tp": 120}])
    assert (trades.entry_time > trades.signal_time).all()
    assert trades.entry_ref.iloc[0] == HAND.open.iloc[1]
    assert sorted(skipped.reason) == ["no_next_bar", "signal_time_not_a_bar"]


# --- Tier A #5: execution ---

def test_mark_price_triggers_stop():
    mark = HAND.copy()
    mark.loc[HAND.index[2], "low"] = 97.5                          # only mark dips below the stop 98
    trades, _ = run(HAND, [setup(HAND, 0, 1, 98, 104)], mark=mark)
    assert trades.exit_reason.iloc[0] == "stop" and trades.exit_time.iloc[0] == HAND.index[2]
    trades, _ = run(HAND, [setup(HAND, 0, 1, 98, 104)], cfg=dict(CFG, stop_trigger="last"), mark=mark)
    assert trades.exit_reason.iloc[0] == "tp"


def test_liq_buffer_and_leverage_rejections():
    # stop 0.1 away: margin/qty = 5 × 0.1, so liquidation ≈ (100 − 0.5)/0.996 ≈ 99.9 sits on the stop
    rows = [setup(HAND, 0, 1, 99.9, 104)]
    _, skipped = run(HAND, rows, dict(CFG, max_leverage=1e9))
    assert skipped.reason.tolist() == ["liq_buffer"]
    _, skipped = run(HAND, rows, dict(CFG, liq_buffer_atr=0.0))
    assert skipped.reason.tolist() == ["max_leverage"]


def test_liquidation_on_gap_loses_margin():
    df = ohlc([[100, 100, 100, 100], [100, 100.5, 99.5, 100], [70, 70, 69, 69.5], [69.5, 70, 69, 69.5]])
    trades, _ = run(df, [setup(df, 0, 1, 95, 110)], dict(CFG, liq_buffer_atr=0.0))
    tr = trades.iloc[0]
    assert tr.exit_reason == "liquidation"                         # qty 4, margin 100: liq (100 - 25)/0.996 ≈ 75.3
    assert tr.net_pnl == pytest.approx(-tr.margin - 0.0005 * tr.qty * 100)


def test_stop_before_liquidation_without_gap():
    # bar 2 opens at 99 (between stop 95 and liquidation ~75.3) and spikes to 70: the stop is met first
    df = ohlc([[100, 100, 100, 100], [100, 100.5, 99.5, 100], [99, 99, 70, 72], [72, 73, 71, 72]])
    trades, _ = run(df, [setup(df, 0, 1, 95, 110)], dict(CFG, liq_buffer_atr=0.0))
    assert trades.exit_reason.iloc[0] == "stop" and trades.exit_fill.iloc[0] == pytest.approx(95 - 95 * 0.0002)


def test_max_open_limits_concurrent_trades():
    rows = [setup(HAND, 0, 1, 98, 104), setup(HAND, 1, 1, 98, 104)]
    trades, skipped = run(HAND, rows)
    assert len(trades) == 1 and skipped.reason.tolist() == ["max_open"]
    trades, _ = run(HAND, rows, dict(CFG, max_open=3))
    assert len(trades) == 2


def test_funding_follows_real_times_when_interval_changes():
    df = ohlc([[100, 100.2, 99.8, 100]] * (4 * 48))                # 2 days of flat 15m bars
    mark = df + 1.0                                                 # mark open 101 used when mark_price is missing
    ft = pd.DatetimeIndex(["2023-12-31 16:00", "2024-01-01 00:00:00.001", "2024-01-01 08:00", "2024-01-01 16:00",
                           "2024-01-02 00:00", "2024-01-02 04:00", "2024-01-02 08:00", "2024-01-02 12:00",
                           "2024-01-02 16:00", "2024-01-02 20:00", "2024-01-03 00:00"], tz=UTC)
    funding = pd.DataFrame({"rate": 0.0001, "mark_price": 100.0}, index=ft)
    funding.iloc[5, 1] = np.nan
    trades, _ = run(df, [setup(df, 0, 1, 90, 200)], dict(CFG, liq_buffer_atr=0.0), mark=mark, funding=funding)
    tr = trades.iloc[0]
    # held from 00:15 day 1 to the close of the last bar (day 2 24:00): funding at 08:00, 16:00 (8h) then every 4h
    # on day 2 (00, 04, 08, 12, 16, 20); 00:00:00.001 on day 1 is before entry, day 3 00:00 is after the data
    marks = [100, 100, 100, 101, 100, 100, 100, 100]
    assert tr.funding == pytest.approx(-sum(0.0001 * tr.qty * m for m in marks))


# --- metrics and trial log ---

def test_metrics_drawdown_and_streak():
    eq = pd.Series([1100.0, 990.0, 1050.0, 880.0], index=pd.date_range("2024-01-01", periods=4, tz=UTC))
    assert metrics.max_drawdown(eq, 1000) == pytest.approx(1 - 880 / 1100)
    assert metrics.longest_losing_streak([1, -1, -2, 0, 3, -1]) == 3


def test_summarize_reports_gross_and_net():
    trades, _ = run(HAND, [setup(HAND, 0, 1, 98, 104), setup(HAND, 4, -1, 106, 98)])
    s = metrics.summarize(trades, 1000)
    assert s["trades"] == 2 and s["win_rate_net"] == 0.5
    assert s["ev_per_trade_gross"] > s["ev_per_trade_net"]
    assert s["exit_reasons"] == {"tp": 1, "stop": 1}


def test_trial_log_appends_and_never_overwrites(tmp_path):
    path = tmp_path / "trials.csv"
    a = trials.log_trial({"strategy": "x", "status": "ok", "params": {"a": 1}}, path)
    b = trials.log_trial({"strategy": "x", "status": "failed", "error": "boom"}, path)
    rows = pd.read_csv(path)
    assert (a, b) == ("T00001", "T00002") and rows.status.tolist() == ["ok", "failed"]
    assert rows.params.iloc[0] == '{"a": 1}'
    with pytest.raises(ValueError):
        trials.log_trial({"bogus": 1}, path)


def test_data_hash_changes_with_content(tmp_path):
    p = tmp_path / "x.bin"
    p.write_bytes(b"abc")
    h1 = trials.data_hash([p])
    p.write_bytes(b"abd")
    assert trials.data_hash([p]) != h1


def test_funding_at_the_entry_bar_open_is_not_paid_by_a_position_not_yet_filled():
    # signal at 23:45, entry at the 00:00 open: the order is sent after the 23:45 bar closes, so the funding stamped
    # 00:00:00.001 is settled before the fill (SPEC section 4: only the position held at fundingTime pays)
    df = ohlc([[100, 100.2, 99.8, 100]] * (4 * 48))
    ft = pd.DatetimeIndex(["2024-01-02 00:00:00.001", "2024-01-02 08:00"], tz=UTC)
    funding = pd.DataFrame({"rate": 0.0001, "mark_price": 100.0}, index=ft)
    trades, _ = run(df, [setup(df, 95, 1, 90, 200)], dict(CFG, liq_buffer_atr=0.0), funding=funding)
    tr = trades.iloc[0]
    assert tr.entry_time == pd.Timestamp("2024-01-02 00:00", tz=UTC)
    assert tr.funding == pytest.approx(-0.0001 * tr.qty * 100.0)    # only 08:00


def test_funding_exec_delay_is_bounded():
    df = ohlc([[100, 100.2, 99.8, 100]] * 8)
    with pytest.raises(ValueError):
        run(df, [setup(df, 0, 1, 90, 200)], dict(CFG, liq_buffer_atr=0.0, exec_delay="15min"))
