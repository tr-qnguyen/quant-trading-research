import numpy as np
import pandas as pd

from lab.signals import entry
from lab.validation.lookahead import assert_no_lookahead

CFG = dict(entry.CFG, stat_window=3)
T0 = pd.Timestamp("2024-01-01", tz="UTC")


def bars(rows):
    """rows: (open, high, low, close, volume, taker_buy) on a 15-minute grid."""
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume", "taker_buy_volume"], dtype=float)
    df.index = pd.date_range(T0, periods=len(df), freq="15min")
    return df


def pool(level, side, known_bar=0, age="5D"):
    k = T0 + pd.Timedelta(minutes=15 * known_bar)
    return pd.DataFrame({"level": [level], "side": [side], "source": ["test"], "known_from": [k],
                         "expires": [k + pd.Timedelta(age)]})


FLAT = (100, 101, 99, 100, 10, 5)


def test_lb_variants():
    rows = [FLAT] * 3 + [(100, 106, 100, 105, 20, 15),       # bar 3: first close above 104, heavy buying
                         (105, 107, 104.5, 106, 10, 5), (106, 108, 105, 107, 10, 5), FLAT]
    b, p = bars(rows), pool(104.0, 1)
    ev = {k: entry.setup_events(b, "15min", p, "LB", k, CFG) for k in (0, 1, 2)}
    assert ev[0].bar.tolist() == [b.index[3]] and ev[0].direction.tolist() == [1]
    assert ev[1].bar.tolist() == [b.index[3]]                    # delta +10 > 0, volume 20 >= median 10
    assert ev[2].bar.tolist() == [b.index[5]]                    # bars 4 and 5 both close above: accepted
    assert ev[2].time.iloc[0] == b.index[5] + pd.Timedelta("15min")


def test_lb1_rejects_close_through_on_selling_and_level_is_used_once():
    rows = [FLAT] * 3 + [(100, 106, 100, 105, 20, 4), FLAT, (100, 106, 100, 105, 20, 15)]
    b, p = bars(rows), pool(104.0, 1)
    assert entry.setup_events(b, "15min", p, "LB", 0, CFG).bar.tolist() == [b.index[3]]
    assert entry.setup_events(b, "15min", p, "LB", 1, CFG).empty   # first close-through had selling delta


def test_ar_variants_and_breakout_is_not_a_rejection():
    rows = [FLAT] * 3 + [(100, 100.5, 96, 99.5, 30, 5),            # sweeps 98, closes back, heavy selling
                         (99.5, 100.2, 99, 100, 10, 5), (100, 101.5, 99.8, 101, 10, 6), FLAT]
    b, p = bars(rows), pool(98.0, -1)
    ev = {k: entry.setup_events(b, "15min", p, "AR", k, CFG) for k in (0, 1, 2)}
    assert ev[0].bar.tolist() == [b.index[3]] and ev[0].direction.tolist() == [1]
    assert ev[1].bar.tolist() == [b.index[3]]                    # delta -20, |delta| above the recent 75th pct
    assert ev[2].bar.tolist() == [b.index[5]]                    # bar 5 closes above the sweep bar high 100.5
    broke = bars([FLAT] * 3 + [(100, 100, 96, 97, 30, 5), FLAT])
    assert entry.setup_events(broke, "15min", p, "AR", 0, CFG).empty


def test_level_unknown_or_expired_is_ignored():
    rows = [(100, 106, 100, 105, 20, 15)] + [FLAT] * 5
    b = bars(rows)
    assert entry.setup_events(b, "15min", pool(104.0, 1, known_bar=1), "LB", 0, CFG).empty
    assert entry.setup_events(bars([FLAT] * 3 + rows), "15min", pool(104.0, 1, age="30min"), "LB", 0, CFG).empty


def test_events_have_no_lookahead():
    rng = np.random.default_rng(1)
    n = 600
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.003, n)))
    o = np.r_[c[0], c[:-1]]
    hi, lo = np.maximum(o, c) * (1 + rng.uniform(0, 0.002, n)), np.minimum(o, c) * (1 - rng.uniform(0, 0.002, n))
    vol = rng.uniform(5, 15, n)
    b = bars(np.c_[o, hi, lo, c, vol, vol * rng.uniform(0.2, 0.8, n)])
    lv = pd.DataFrame({"level": rng.uniform(95, 105, 80), "side": rng.choice([-1, 1], 80), "source": "x",
                       "known_from": b.index[rng.integers(0, n - 50, 80)]})
    lv["expires"] = lv.known_from + pd.Timedelta("1D")
    for setup in ("LB", "AR"):
        for var in (0, 1, 2):
            fn = lambda d, s=setup, k=var: entry.setup_events(d["b"], "15min", lv, s, k, CFG)
            assert len(fn({"b": b})) > 0
            assert_no_lookahead(fn, {"b": b}, [b.index[i] for i in (150, 333, 512)], time_col="bar")
