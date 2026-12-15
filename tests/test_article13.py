from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from lab.backtest import engine, futures_d1
from lab.data.us_calendar import next_ny_open
from lab.signals import momentum
from lab.validation.lookahead import assert_no_lookahead

SMALL = dict(momentum.MTF_CFG, long=8, mid=4, short=2, very_short=1, turn_window=1, swing_n=1, max_swing_age=60,
             max_stop_atr_d1=100.0)


def days(n, start="2024-01-01"):
    return pd.date_range(start, periods=n, freq="D", tz="UTC")


def bars_from_close(close, spread=1.0):
    close = pd.Series(close, dtype=float)
    o = close.shift().fillna(close.iloc[0])
    return pd.DataFrame({"open": o, "high": np.maximum(o, close) + spread, "low": np.minimum(o, close) - spread,
                         "close": close.to_numpy()}).set_index(days(len(close)))


def test_roc():
    c = pd.Series([100.0, 110.0, 121.0], index=days(3))
    assert momentum.roc(c, 2).iloc[2] == pytest.approx(0.21) and np.isnan(momentum.roc(c, 2).iloc[1])


def test_direction_method_a_needs_agreement_and_b_needs_a_pullback():
    # steady rise, a 2-bar dip, then a 1-bar recovery at the last bar
    close = pd.Series([100, 102, 104, 106, 108, 110, 112, 114, 116, 113, 111, 112], index=days(12), dtype=float)
    cfg = dict(SMALL, mid=6)
    a = momentum.mtf_direction(close, dict(cfg, method="A"))
    b = momentum.mtf_direction(close, dict(cfg, method="B"))
    assert a.iloc[8] == 1 and b.iloc[8] == 0          # all up: A trades, B waits for a pullback
    assert a.iloc[11] == 0 and b.iloc[11] == 1        # short (113 -> 112) against, very short (111 -> 112) back up
    assert (a.iloc[:8] == 0).all()                    # long horizon (8) not yet known -> no trade


def test_direction_long_filter():
    close = pd.Series([200, 190, 180, 170, 160, 100, 101, 102, 103, 104, 105], index=days(11), dtype=float)
    on = momentum.mtf_direction(close, dict(SMALL, method="A", long_filter=True))
    off = momentum.mtf_direction(close, dict(SMALL, method="A", long_filter=False))
    assert on.iloc[10] == 0 and off.iloc[10] == 1     # 8-bar momentum is down: filter blocks the long


def test_structure_stop_uses_only_confirmed_swings_below_price():
    low = np.arange(100.0, 120.0)
    low[12], low[16] = 90.0, 105.0                    # the only swing lows (n=1)
    swing_bars = pd.DataFrame({"open": low + 1, "high": low + 2, "low": low, "close": low + 1}, index=days(20))
    known_16 = swing_bars.index[17] + pd.Timedelta("1D")   # confirmed by bar 17, known when bar 17 closes
    dec = pd.DataFrame({"time": [known_16 - pd.Timedelta("1h"), known_16], "side": [1, 1], "ref_price": [120.0, 120.0]})
    cfg = dict(SMALL, buffer_atr=0.0)
    stops = momentum.structure_stops(dec, swing_bars, pd.Timedelta("1D"), [100.0, 100.0], cfg)
    assert stops.tolist() == [90.0, 105.0]            # before bar 17 closes, the bar 16 swing is not known
    far = momentum.structure_stops(dec, swing_bars, pd.Timedelta("1D"), [1.0, 1.0], dict(cfg, max_stop_atr_d1=20.0))
    assert np.isnan(far.iloc[0]) and far.iloc[1] == 105.0   # 120 - 90 = 30 > 20 x ATR 1 -> no trade
    buf = momentum.structure_stops(dec.iloc[1:], swing_bars, pd.Timedelta("1D"), [100.0], dict(cfg, buffer_atr=0.5))
    a17 = momentum.structure.atr(swing_bars).iloc[17]
    assert buf.iloc[0] == pytest.approx(105.0 - 0.5 * a17)   # ATR of the last closed bar at decision time


def test_setups_have_no_lookahead():
    rng = np.random.default_rng(3)
    h4_close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 6 * 160)))
    h4 = bars_from_close(h4_close, spread=0.0)
    h4["high"] += rng.uniform(0.05, 0.5, len(h4))     # random wicks: adjacent bars must not tie (strict fractals)
    h4["low"] -= rng.uniform(0.05, 0.5, len(h4))
    h4.index = pd.date_range("2024-01-01", periods=len(h4), freq="4h", tz="UTC")
    d1 = h4.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"})

    def fn(b):
        return momentum.mtf_setups(b["d1"], pd.Timedelta("1D"), b["h4"], pd.Timedelta("4h"), SMALL)

    out = fn({"d1": d1, "h4": h4})
    assert len(out) > 10
    # decisions are stamped at the D1 close; data cut at that moment must not change them
    cuts = [d1.index[i] for i in (40, 77, 120)]
    assert_no_lookahead(lambda b: fn(b).assign(time=lambda x: x.time - pd.Timedelta("1D")),
                        {"d1": d1, "h4": h4}, cuts, time_col="time")


CFG = dict(futures_d1.CFG, commission=0.0, slip_ticks=0, slip_stop_atr=0.0, tick=0.25, tp_through_ticks=1)


def run(rows, setups, cfg=CFG):
    bars = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=days(len(rows)), dtype=float)
    s = pd.DataFrame(setups, columns=["bar", "side", "stop"])
    s["signal_time"] = bars.index[s.bar]
    return futures_d1.run_futures_d1(s, bars, cfg)


def test_futures_tp_hand_computed():
    # entry 100, stop 95 -> risk 5, cost 1 tick (stop slippage estimate) = 0.25 -> tp = 100 + 2*5.25 + 0.25 = 110.75
    tr, _ = run([[99, 100, 98, 99], [100, 101, 99, 100], [100, 111, 99, 110], [110, 112, 109, 111]],
                [(0, 1, 95)])
    t = tr.iloc[0]
    assert t.tp == 110.75 and t.exit_reason == "tp" and t.exit_time == tr.entry_time.iloc[0] + pd.Timedelta("1D")
    assert t.net_r == pytest.approx(10.75 / 5)


def test_futures_tp_touch_is_not_a_fill_and_gap_stop_fills_at_open():
    tr, _ = run([[99, 100, 98, 99], [100, 110.75, 99, 100], [90, 91, 89, 90]], [(0, 1, 95)])
    t = tr.iloc[0]
    # gap below the stop: filled at the open 90 minus one tick of stop slippage
    assert t.exit_reason == "stop" and t.exit_ref == 90 and t.exit_fill == 89.75 and t.net_r == pytest.approx(-2.05)


def test_futures_same_bar_is_stop_first_and_flagged():
    tr, _ = run([[99, 100, 98, 99], [100, 101, 99, 100], [100, 112, 94, 100]], [(0, 1, 95)])
    assert tr.exit_reason.iloc[0] == "stop" and tr.ambiguous.iloc[0]


def test_futures_short_costs_and_one_position_at_a_time():
    cfg = dict(CFG, commission=0.5, point_value=2.0, slip_ticks=1)   # 0.25 pt commission per side
    rows = [[100, 101, 99, 100], [100, 101, 99, 100], [100, 101, 99, 100], [100, 106, 99, 100], [100, 101, 99, 100]]
    tr, sk = run(rows, [(0, -1, 105), (1, -1, 105), (3, -1, 107)], cfg)
    t = tr.iloc[0]
    assert t.entry_fill == 99.75 and t.exit_reason == "stop"
    # stop 105 hit on bar 3: fill 105 + 1 tick = 105.25; net = -(105.25 - 99.75) - 2 x 0.25 = -6.0
    assert t.net_pts == pytest.approx(-6.0) and t.net_r == pytest.approx(-6.0 / 5.25)
    assert sk.reason.tolist() == ["position_open"]          # bar-1 setup enters on bar 2 while bar 0's trade is open
    assert len(tr) == 2                                      # bar-3 setup enters on bar 4, after the exit on bar 3


def test_engine_tp_from_fill_when_tp_is_nan():
    idx = pd.date_range("2024-01-01", periods=4, freq="15min", tz="UTC")
    last = pd.DataFrame({"open": [100, 100, 101, 112.0], "high": [100, 101, 113, 113.0], "low": [99, 99, 100, 111.0],
                         "close": [100, 101, 112, 112.0]}, index=idx)
    cfg = dict(engine.BASE_CFG, atr_n=1, slip_entry=0.0, slip_stop_frac=0.0, slip_stop_atr=0.0, fee_taker=0.0,
               liq_buffer_atr=0.0)
    setups = pd.DataFrame({"signal_time": [idx[0]], "side": [1], "stop": [95.0], "tp": [np.nan]})
    funding = pd.DataFrame({"rate": [], "mark_price": []}, index=pd.DatetimeIndex([], tz="UTC", name="funding_time"))
    tr, _ = engine.run_backtest(setups, last, last, funding, cfg)
    assert tr.tp.iloc[0] == pytest.approx(110.0) and tr.exit_reason.iloc[0] == "tp"


def test_next_ny_open_handles_dst():
    t = pd.DatetimeIndex(["2024-01-11 00:00", "2024-07-11 00:00", "2024-07-11 13:30", "2024-03-10 00:00"], tz="UTC")
    got = next_ny_open(t).strftime("%Y-%m-%d %H:%M").tolist()
    # winter EST 14:30 UTC, summer EDT 13:30 UTC; exactly at the open -> next day; DST starts 2024-03-10
    assert got == ["2024-01-11 14:30", "2024-07-11 13:30", "2024-07-12 13:30", "2024-03-10 13:30"]


def test_in_sample_report_leaves_out_the_holdout_trials():
    from research.article13.run import STRATEGY, in_sample_layer1
    log = pd.read_csv(Path(__file__).parents[1] / "research" / "trials.csv")
    ids = in_sample_layer1(log[log.strategy == STRATEGY]).trial_id
    assert list(ids) == [f"T00{n}" for n in range(101, 113)]
