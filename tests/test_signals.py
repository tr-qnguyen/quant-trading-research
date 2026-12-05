import numpy as np
import pandas as pd
import pytest

from lab.signals import fvg, ict, liquidity, mtf, structure
from lab.validation.lookahead import assert_no_lookahead

UTC = "UTC"


def bars(high, low=None, close=None, start="2024-01-01", freq="D"):
    high = np.asarray(high, float)
    low = high - 1 if low is None else np.asarray(low, float)
    close = (high + low) / 2 if close is None else np.asarray(close, float)
    idx = pd.date_range(start, periods=len(high), freq=freq, tz=UTC)
    return pd.DataFrame({"open": close, "high": high, "low": low, "close": close}, index=idx)


def zigzag(up, down, cycles, sign=1):
    """Close path rising `up` steps then falling `down` steps; sign=-1 mirrors it."""
    path = [0.0]
    for _ in range(cycles):
        path += [path[-1] + k for k in range(1, up + 1)]
        path += [path[-1] - k for k in range(1, down + 1)]
    p = 100 + sign * np.array(path)
    return bars(p + 0.5, p - 0.5, p)


def random_15m(days, seed, drift=0.0):
    rng = np.random.default_rng(seed)
    n = days * 96
    c = 30000 * np.exp(np.cumsum(rng.normal(drift, 0.003, n)))
    o = np.r_[c[0], c[:-1]]
    wick = np.abs(rng.normal(0, 0.0015, n)) * c
    idx = pd.date_range("2024-01-01", periods=n, freq="15min", tz=UTC)
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + wick, "low": np.minimum(o, c) - wick, "close": c},
                        index=idx)


def resample(df, rule):
    return df.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"})


def all_bars(m):
    return {"15m": m, "1h": resample(m, "1h"), "4h": resample(m, "4h"), "1d": resample(m, "1D")}


# --- multi-timeframe alignment (SPEC Tier A #6) ---

def test_align_closed_sees_only_closed_bars():
    d1 = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], index=pd.date_range("2024-01-01", periods=5, freq="D", tz=UTC))
    h4 = pd.Series(np.arange(30.0), index=pd.date_range("2024-01-01", periods=30, freq="4h", tz=UTC))
    t = pd.DatetimeIndex(["2024-01-05 09:00", "2024-01-04 23:00", "2024-01-04 22:00", "2024-01-05 07:00"], tz=UTC)
    # 10:00 on day 5 (close of the 09:00 bar) sees D1 of day 4 and the H4 bar closed at 08:00
    assert mtf.align_closed(d1, "1D", t, "1h").tolist() == [4.0, 4.0, 3.0, 4.0]
    assert mtf.align_closed(h4, "4h", t[:1], "1h").iloc[0] == h4[pd.Timestamp("2024-01-05 04:00", tz=UTC)]
    assert mtf.align_closed(h4, "4h", t[3:], "1h").iloc[0] == h4[pd.Timestamp("2024-01-05 04:00", tz=UTC)]


def test_align_closed_ignores_the_unclosed_bar():
    d1 = pd.Series([1.0, 2.0, 3.0], index=pd.date_range("2024-01-01", periods=3, freq="D", tz=UTC))
    ltf = pd.date_range("2024-01-03", periods=23, freq="1h", tz=UTC)  # inside day 3, before it closes
    leaked = d1.copy()
    leaked.iloc[-1] = 999.0
    pd.testing.assert_series_equal(mtf.align_closed(d1, "1D", ltf, "1h"), mtf.align_closed(leaked, "1D", ltf, "1h"))
    assert (mtf.align_closed(d1, "1D", ltf, "1h") == 2.0).all()


# --- structure ---

def test_swings_found_and_confirmed_n_bars_later():
    df = bars([1, 2, 5, 2, 1, 3, 4, 3, 2, 1], [0, 1, 4, 1, -2, 2, 3, 2, 1, 0])
    sw = structure.swings(df, 2)
    hi, lo = sw[sw.kind == "high"], sw[sw.kind == "low"]
    assert hi.time.tolist() == [df.index[2], df.index[6]] and hi.price.tolist() == [5, 4]
    assert hi.confirmed.tolist() == [df.index[4], df.index[8]]
    assert lo.time.tolist() == [df.index[4]] and lo.confirmed.tolist() == [df.index[6]]


def test_swings_tie_is_not_a_swing():
    assert structure.swings(bars([1, 2, 5, 5, 2, 1]), 2).query("kind == 'high'").empty


def test_structure_trend_up_down_and_warmup():
    up = structure.structure_trend(zigzag(4, 2, 8), 2)
    down = structure.structure_trend(zigzag(4, 2, 8, sign=-1), 2)
    assert up.iloc[:10].isna().all()
    assert (up.dropna() == 1).all() and (down.dropna() == -1).all() and up.notna().sum() > 20


def test_structure_trend_sideways():
    flat = np.tile([100, 101, 102, 103, 102, 101], 8).astype(float)
    assert (structure.structure_trend(bars(flat + 0.5, flat - 0.5, flat), 2).dropna() == 0).all()


def test_regime_structure_pullback():
    df = zigzag(4, 2, 8)
    lab = structure.regime_structure(df, 2)
    sw = structure.swings(df, 2)
    last = sw.iloc[-1]
    expected = "pullback_up" if last.kind == "high" else "up"
    assert lab[last.confirmed] == expected
    assert set(lab.dropna()) == {"up", "pullback_up"}


def test_atr_constant_range():
    df = bars(np.full(30, 11.0), np.full(30, 9.0), np.full(30, 10.0))
    assert structure.atr(df, 14).dropna().tolist() == pytest.approx([2.0] * 17)


@pytest.mark.parametrize("fn", [
    lambda df: structure.structure_trend(df, 2),
    lambda df: structure.regime_structure(df, 2),
    lambda df: structure.atr(df, 14),
])
def test_structure_no_lookahead(fn):
    df = random_15m(3, 1)
    changed = df.copy()
    changed.iloc[200:, :] *= 1.5
    pd.testing.assert_series_equal(fn(df).iloc[:200], fn(changed).iloc[:200])


# --- FVG ---

CFG0 = {"atr_n": 1, "min_atr_frac": 0.0, "max_age": 50}


def test_fvg_bullish_then_inverted_to_ifvg():
    # bar0 high 10, bar2 low 12 -> bullish zone [10, 12]; bar 5 closes at 9.5 < 10 -> inverted
    df = bars([10, 13, 14, 14, 13, 12], [9, 11, 12, 12, 11, 9], [9.5, 12, 13.5, 13, 12, 9.5], freq="1h")
    z = fvg.fvg_zones(df, "1h", CFG0)
    f = z[z.kind == "fvg"].iloc[0]
    assert (f.direction, f.top, f.bottom) == (1, 12, 10)
    assert f.known_from == df.index[2] + pd.Timedelta("1h")
    assert f.end_reason == "inverted" and f.invalid_from == df.index[5] + pd.Timedelta("1h")
    i = z[z.kind == "ifvg"].iloc[0]
    assert (i.direction, i.top, i.bottom, i.known_from) == (-1, 12, 10, f.invalid_from)


def test_fvg_bearish_expires():
    df = bars([20, 19, 15, 16, 16, 16], [19, 17, 14, 15, 15, 15], [19, 18, 14.5, 15.5, 15.5, 15.5], freq="1h")
    z = fvg.fvg_zones(df, "1h", dict(CFG0, max_age=2))
    f = z.iloc[0]
    assert (f.direction, f.top, f.bottom, f.end_reason) == (-1, 19, 15, "expired")
    assert f.invalid_from == df.index[4] + pd.Timedelta("1h")


def test_fvg_open_ended_and_min_width():
    df = bars([10, 13, 14], [9, 11, 12], [9.5, 12, 13.5], freq="1h")
    z = fvg.fvg_zones(df, "1h", CFG0)
    assert len(z) == 1 and pd.isna(z.invalid_from.iloc[0]) and z.end_reason.iloc[0] is None
    assert fvg.fvg_zones(df, "1h", dict(CFG0, min_atr_frac=10.0)).empty


# --- liquidity ---

def test_daily_levels_known_after_close():
    d1 = bars([10, 12, 15, 12, 11], [5, 6, 7, 6, 5])
    lv = liquidity.daily_levels(d1, 2)
    prev = lv[(lv.source == "prev_day") & (lv.side == 1)]
    assert prev.known_from.iloc[0] == d1.index[1] and prev.level.iloc[0] == 10
    sw = lv[lv.source == "d1_swing"]
    assert sw.level.tolist() == [15] and sw.known_from.iloc[0] == d1.index[4] + pd.Timedelta("1D")


def test_session_levels_asia_wraps_previous_evening():
    # winter: 20:00 NY = 01:00 UTC, 00:00 NY = 05:00 UTC
    m = bars(np.arange(96.0) + 100, freq="15min", start="2024-01-10")
    lv = liquidity.session_levels(m, "15min", {"asia": (20, 0)})
    hi = lv[lv.side == 1].iloc[0]
    assert hi.known_from == pd.Timestamp("2024-01-10 05:00", tz=UTC)
    assert hi.level == m.high[pd.Timestamp("2024-01-10 04:45", tz=UTC)]


def test_mark_swept_and_sweep_signal():
    m = bars([10, 11, 12, 10], [9, 10, 9, 8], [9.5, 10.5, 10.8, 9], freq="15min")
    lv = pd.DataFrame({"level": [11.5, 8.5], "side": [1, -1], "source": "x", "known_from": [m.index[1], m.index[1]]})
    lv = liquidity.mark_swept(lv, m)
    assert lv.swept.tolist() == [m.index[2], m.index[3]]
    # bar 2 takes 11.5 and closes back below -> -1; bar 3 takes 8.5 but closes above -> +1
    assert liquidity.sweep_signal(lv, m).tolist() == [0, 0, -1, 1]


# --- ICT setup ---

def levels(lv, side):
    n = len(lv)
    return {"level": np.array(lv, float), "side": np.full(n, side), "known": np.zeros(n, np.int64),
            "swept": np.full(n, ict.NEVER)}


@pytest.mark.parametrize("mode,tp", [("first", 125.0), ("farthest", 140.0)])
def test_take_profit_modes(mode, tp):
    cfg = dict(ict.BASE_CFG, tp_mode=mode, fee_rate=0.0)
    # entry 100, stop 90 -> risk 10; 110 is only 1R, 125 is the first level >= 2R
    assert ict._take_profit(100.0, 90.0, 1, levels([110, 125, 140], 1), 1, cfg)[0] == tp


def test_take_profit_fixed_nets_out_fees():
    cfg = dict(ict.BASE_CFG, tp_mode="fixed", fee_rate=0.001)
    tp, rr = ict._take_profit(100.0, 90.0, 1, levels([], 1), 1, cfg)
    cost = 0.2
    assert ((tp - 100 - cost) / (10 + cost)) == pytest.approx(2.0) and rr == 2.0


def test_take_profit_rejects_when_fees_break_rr_and_ignores_swept():
    cfg = dict(ict.BASE_CFG, fee_rate=0.001)
    assert ict._take_profit(100.0, 90.0, 1, levels([120], 1), 1, cfg)[0] is None  # 2R gross < 2R net
    lv = levels([150], 1)
    lv["swept"][:] = 0
    assert ict._take_profit(100.0, 90.0, 1, lv, 1, cfg)[0] is None


@pytest.fixture(scope="module")
def synthetic():
    return all_bars(random_15m(120, 7, drift=0.0002))


@pytest.mark.parametrize("layer", [0, 2, 4])
def test_ict_setups_invariants(synthetic, layer):
    cfg = dict(ict.BASE_CFG, **ict.LAYERS[layer], tp_mode="fixed")
    s = ict.ict_setups(synthetic, cfg)
    assert len(s) > 0
    m = synthetic["15m"]
    long, short = s[s.side == 1], s[s.side == -1]
    assert ((long.stop < long.entry_ref) & (long.entry_ref < long.tp)).all()
    assert ((short.stop > short.entry_ref) & (short.entry_ref > short.tp)).all()
    assert (s.touch_time <= s.signal_time).all() and (s.rr_net >= cfg["min_rr"] - 1e-9).all()
    assert (s.entry_ref.to_numpy() == m.close.reindex(s.signal_time).to_numpy()).all()
    touched_low = m.low.reindex(s.touch_time).to_numpy()
    touched_high = m.high.reindex(s.touch_time).to_numpy()
    assert np.where(s.side == 1, touched_low <= s.zone_top, touched_high >= s.zone_bottom).all()
    assert not s.duplicated(["signal_time", "side"]).any()
    for r in s.itertuples():  # the stop swing is still liquidity: nothing traded through it before the signal
        after = m.loc[r.stop_swing:r.signal_time].iloc[1:]
        assert (after.low.min() >= r.stop_level) if r.side == 1 else (after.high.max() <= r.stop_level)


def test_stop_skips_swept_swing():
    # lows: swing at bar 2 (5), swing at bar 6 (8); bar 9 trades down to 7 -> swing 8 is swept, swing 5 remains
    low = np.array([9, 7, 5, 7, 9, 9.5, 8, 9.5, 10, 7, 9.0])
    high = low + 1
    j = ict._nearest_unswept_swing(np.array([5.0, 8.0]), np.array([2, 6]), np.array([4, 8]), 10, 1, 9.5, low, high)
    assert j == 0
    j = ict._nearest_unswept_swing(np.array([5.0, 8.0]), np.array([2, 6]), np.array([4, 8]), 8, 1, 9.5, low, high)
    assert j == 1


def test_trend_filter_off_trades_both_directions(synthetic):
    on = ict.ict_setups(synthetic, dict(ict.BASE_CFG, tp_mode="fixed"))
    off_cfg = dict(ict.BASE_CFG, tp_mode="fixed", trend_filter=False)
    off = ict.ict_setups(synthetic, off_cfg)
    assert len(off) > len(on) and set(off.side) == {1, -1}
    assert_no_lookahead(lambda b: ict.ict_setups(b, off_cfg), synthetic,
                        synthetic["15m"].index[[len(synthetic["15m"]) // 2]])


def test_wide_stop_is_beyond_zone_and_swing(synthetic):
    base = dict(ict.BASE_CFG, tp_mode="fixed", trend_filter=False)
    wide_cfg = dict(base, stop_mode="wide")
    w = ict.ict_setups(synthetic, wide_cfg)
    assert len(w) > 0
    edge = np.where(w.side == 1, w.zone_bottom, w.zone_top)
    assert (w.side * (edge - w.stop_level) >= -1e-9).all()
    assert (w.side * (w.entry_ref - w.stop) > 0).all()
    assert_no_lookahead(lambda b: ict.ict_setups(b, wide_cfg), synthetic,
                        synthetic["15m"].index[[len(synthetic["15m"]) // 2]])


def test_reaction_entry_after_bounce(synthetic):
    base = dict(ict.BASE_CFG, tp_mode="fixed", trend_filter=False, stop_mode="wide")
    r_cfg = dict(base, confirm_reaction=True)
    r = ict.ict_setups(synthetic, r_cfg)
    assert len(r) > 0
    m = synthetic["15m"]
    a = ict.atr(m, r_cfg["atr_n"])
    for x in r.itertuples():
        assert x.touch_time < x.signal_time <= x.touch_time + 8 * pd.Timedelta("15min")
        seg = m.loc[x.touch_time:x.signal_time]
        ext = seg.low.min() if x.side == 1 else seg.high.max()
        assert x.side * (x.entry_ref - ext) >= a[x.signal_time] - 1e-9
        # the first bar that bounced enough is the signal bar
        for t in seg.index[1:-1]:
            sub = m.loc[x.touch_time:t]
            e = sub.low.min() if x.side == 1 else sub.high.max()
            assert x.side * (m.close[t] - e) < a[t]
    assert_no_lookahead(lambda b: ict.ict_setups(b, r_cfg), synthetic,
                        synthetic["15m"].index[[len(synthetic["15m"]) // 2]])


def test_ict_setups_no_lookahead(synthetic):
    cfg = dict(ict.BASE_CFG, **ict.LAYERS[4], tp_mode="first")
    assert_no_lookahead(lambda b: ict.ict_setups(b, cfg), synthetic,
                        synthetic["15m"].index[[len(synthetic["15m"]) // 3, len(synthetic["15m"]) // 2]])
    full = ict.ict_setups(synthetic, cfg)
    cut = synthetic["15m"].index[len(synthetic["15m"]) // 2]
    part = ict.ict_setups({k: v[v.index < cut] for k, v in synthetic.items()}, cfg)
    # every setup decided before the cut (with a next bar to fill on) must be identical
    full_before = full[full.signal_time + pd.Timedelta("15min") < cut].reset_index(drop=True)
    assert len(full_before) > 0
    pd.testing.assert_frame_equal(full_before, part.reset_index(drop=True))


# --- layer 2: premium / discount ---

def test_premium_discount_bullish_zone_in_discount_and_premium():
    # swing low 1 at bar 2, impulse up, swing high 20 at bar 8; zones created at bar 5
    high = [6, 5, 2, 5, 8, 12, 16, 19, 20, 18, 17]
    df = bars(high, np.array(high) - 1, freq="1h")
    t = df.index[5]
    zones = pd.DataFrame({"direction": [1, 1], "created": [t, t], "top": [8.0, 16.0], "bottom": [6.0, 14.0]})
    passes, known = ict.premium_discount(zones, df, "1h", 2)
    assert passes.tolist() == [True, False]  # impulse midpoint = (1 + 20) / 2 = 10.5
    assert (known == df.index[10] + pd.Timedelta("1h")).all()  # swing high at bar 8 confirmed at close of bar 10


def test_premium_discount_unknown_without_swings():
    df = bars([1, 2, 3, 4, 5, 6], freq="1h")
    zones = pd.DataFrame({"direction": [1], "created": [df.index[3]], "top": [3.0], "bottom": [2.0]})
    passes, known = ict.premium_discount(zones, df, "1h", 2)
    assert not passes[0] and pd.isna(known[0])
