import numpy as np
import pandas as pd
import pytest

from lab.signals import orderflow as of
from lab.validation.lookahead import assert_no_lookahead


def frame(close, volume=None, buy=None, start="2024-01-01", spread=1.0):
    close = np.asarray(close, float)
    n = len(close)
    idx = pd.date_range(start, periods=n, freq="15min", tz="UTC")
    open_ = np.r_[close[0], close[:-1]]
    volume = np.full(n, 10.0) if volume is None else np.asarray(volume, float)
    buy = volume / 2 if buy is None else np.asarray(buy, float)
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) + spread,
                         "low": np.minimum(open_, close) - spread, "close": close,
                         "volume": volume, "taker_buy_volume": buy}, index=idx)


def test_delta_and_imbalance():
    m = frame([1, 2, 3], volume=[10, 10, 20], buy=[10, 5, 5])
    assert of.delta(m).tolist() == [10, 0, -10]
    assert of.imbalance(m, 2).iloc[-1] == pytest.approx(-10 / 30)


def test_cvd_divergence_bull_and_bear():
    cfg = dict(of.CFG, h2_n=3)
    # price makes a new low on the last bar, but the buying there keeps CVD above its prior low
    m = frame([10, 9, 8, 7, 6], buy=[5, 0, 0, 0, 10])
    assert of.cvd_divergence(m, cfg).iloc[-1] == 1
    m = frame([10, 9, 8, 7, 6], buy=[5, 0, 0, 0, 0])
    assert of.cvd_divergence(m, cfg).iloc[-1] == 0
    m = frame([6, 7, 8, 9, 10], buy=[5, 10, 10, 10, 0])
    assert of.cvd_divergence(m, cfg).iloc[-1] == -1


def test_daily_profile_poc_and_value_area():
    # one day, 96 bars: 90 bars sit at 100 (range 99.95..100.05), 6 bars spread wide -> POC at 100
    close = np.r_[np.full(90, 100.0), [102, 98, 102, 98, 102, 98]]
    m = frame(close, spread=0.05)
    m.loc[m.index[:90], "open"] = 100.0
    p = of.daily_profile(m, dict(of.CFG, vp_bin=0.001)).iloc[0]
    assert p.val <= 100 <= p.vah and abs(p.poc - 100) <= 0.1
    assert p.vah - p.val < 1.0        # 90 of 96 bars' volume is concentrated near 100


def test_value_area_reentry():
    day1 = np.full(96, 100.0)                                    # value area ≈ [99.9, 100.1]
    day2 = np.r_[np.full(3, 98.0), 100.0, 98.0, 100.0, np.full(90, 98.0)]
    m = frame(np.r_[day1, day2], spread=0.05)
    m.iloc[96, m.columns.get_loc("open")] = 97.0                 # day 2 opens below VAL
    s = of.value_area_reentry(m)
    assert s[s != 0].index.tolist() == [m.index[99]] and s.iloc[99] == 1


def test_events_skip_overlap_and_outcomes():
    m = frame(np.arange(1, 11, dtype=float))
    side = pd.Series([1, 1, 0, -1, 0, 0, 0, 1, 0, 0], index=m.index)
    ev = of.events(side, 3)
    assert ev.signal_time.tolist() == [m.index[0], m.index[3], m.index[7]]
    out = of.outcomes(m, ev, 3)
    assert len(out) == 2   # the last event has no bar t + 3
    # event 0: buy open[1] = 1, exit close[3] = 4 -> +30000 bps; event 3 is short: open[4] = 4, close[6] = 7
    assert out.bps.tolist() == pytest.approx([30000, -1e4 * (7 / 4 - 1)])


@pytest.mark.parametrize("rule", list(of.RULES))
def test_rules_no_lookahead(rule):
    rng = np.random.default_rng(1)
    n = 96 * 40
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.003, n)))
    vol = rng.uniform(5, 15, n)
    m = frame(close, volume=vol, buy=vol * rng.uniform(0, 1, n), spread=0.1)
    cfg = dict(of.CFG, window=96 * 5)
    fn = lambda b: of.events(of.RULES[rule](b["15m"], cfg), 4)
    full = fn({"15m": m})
    assert len(full) > 0
    assert_no_lookahead(fn, {"15m": m}, m.index[[n // 2, n // 2 + 37, n - 50]])


def with_flow(m, rng=None):
    m = m.copy()
    for k in ("stack_buy_low", "stack_buy_high", "stack_sell_low", "stack_sell_high"):
        m[k] = np.nan
    m["big_buy"] = m["big_sell"] = 0.0
    if rng is not None:
        n = len(m)
        m["big_buy"], m["big_sell"] = rng.exponential(1, n) * (rng.random(n) < 0.3), rng.exponential(1, n) * (rng.random(n) < 0.3)
        for side, sign in (("buy", -1), ("sell", 1)):
            pick = rng.random(n) < 0.02
            edge = m.close + sign * 0.2
            m.loc[pick, f"stack_{side}_low"] = np.minimum(edge, m.close)[pick]
            m.loc[pick, f"stack_{side}_high"] = np.maximum(edge, m.close)[pick]
    return m


def test_delta_divergence_candle():
    close = np.r_[np.arange(10, 26, dtype=float), 27.0]
    m = frame(close, buy=np.r_[np.full(16, 5.0), 2.0])       # new 16-bar high on a green bar, delta −6
    assert of.delta_divergence_candle(m).iloc[-1] == -1
    m = frame(close, buy=np.r_[np.full(16, 5.0), 8.0])
    assert of.delta_divergence_candle(m).iloc[-1] == 0


def test_stack_continuation_and_retest():
    m = with_flow(frame([100, 101, 102, 101.5, 100.6, 100.2, 99.0], spread=0.1))
    m.loc[m.index[1], ["stack_buy_low", "stack_buy_high"]] = [100.4, 100.8]
    m.loc[m.index[2], ["stack_buy_low", "stack_buy_high"]] = [99.5, 99.6]
    m.loc[m.index[2], ["stack_sell_low", "stack_sell_high"]] = [102.0, 102.1]
    c = of.stack_continuation(m)
    assert c.tolist() == [0, 1, 0, 0, 0, 0, 0]               # bar 2 has both stacks -> no signal
    r = of.stack_retest(m, max_bars=10)
    # zone 1 [100.4, 100.8]: bar 4 low 100.5 touches its top with no close below 100.4 -> +1 at bar 4
    # zone 2 [99.5, 99.6]: bar 6 closes at 99.0 (below the zone) on the touching bar -> no signal
    # sell zone [102.0, 102.1] from bar 2: high of bar 3 (102.1) touches its bottom -> −1 at bar 3
    assert r.iloc[4] == 1 and r.iloc[3] == -1 and (r.drop(r.index[[3, 4]]) == 0).all()


@pytest.mark.parametrize("rule", list(of.RULES6))
def test_article6_rules_no_lookahead(rule):
    rng = np.random.default_rng(2)
    n = 96 * 40
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.003, n)))
    vol = rng.uniform(5, 15, n)
    m = with_flow(frame(close, volume=vol, buy=vol * rng.uniform(0, 1, n), spread=0.1), rng)
    fn = lambda b: of.events(of.RULES6[rule](b["15m"], *([dict(of.CFG, window=96 * 5)] if "bubble" in rule.lower() else [])), 4)
    assert len(fn({"15m": m})) > 0
    assert_no_lookahead(fn, {"15m": m}, m.index[[n // 2, n // 2 + 37, n - 50]])
