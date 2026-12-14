"""Order-flow and volume-profile rules from research/legacy/orderflow/article5/design.md, shared by research and live.

Input `m`: M15 bars indexed by open time (UTC) with open, high, low, close, volume, taker_buy_volume.
Every rule returns a ±1/0 Series decided at the close of bar t, using data up to and including t only.
"""
import numpy as np
import pandas as pd

CFG = {"window": 2880,             # trailing threshold window: 30 days of M15 bars
       "h1_k": 4, "h1_q": 0.9,     # delta momentum: imbalance of the last k bars vs trailing quantiles
       "h2_n": 96,                 # CVD divergence lookback (1 day)
       "h3_q": 0.95,               # absorption: extreme bar imbalance with a small body
       "vp_bin": 0.001, "vp_value": 0.7}


def delta(m):
    """Aggressive buy volume minus aggressive sell volume."""
    return 2 * m.taker_buy_volume - m.volume


def imbalance(m, k):
    return delta(m).rolling(k).sum() / m.volume.rolling(k).sum().replace(0, np.nan)


def _side(bull, bear, index):
    return pd.Series(np.where(bull, 1, np.where(bear, -1, 0)), index=index)


def delta_momentum(m, cfg=CFG):
    imb = imbalance(m, cfg["h1_k"])
    roll = imb.rolling(cfg["window"], min_periods=cfg["window"])
    return _side(imb >= roll.quantile(cfg["h1_q"]), imb <= roll.quantile(1 - cfg["h1_q"]), m.index)


def cvd_divergence(m, cfg=CFG):
    """New n-bar closing low while CVD stays above its prior n-bar low -> +1; mirror for highs."""
    n, cvd, c = cfg["h2_n"], delta(m).cumsum(), m.close
    bull = (c <= c.rolling(n).min()) & (cvd > cvd.shift(1).rolling(n).min())
    bear = (c >= c.rolling(n).max()) & (cvd < cvd.shift(1).rolling(n).max())
    return _side(bull, bear, m.index)


def absorption(m, cfg=CFG):
    """Extreme one-bar imbalance that barely moved price: the aggressive side was absorbed -> fade it."""
    imb, body, w = imbalance(m, 1), (m.close - m.open).abs(), cfg["window"]
    roll = imb.rolling(w, min_periods=w)
    small = body <= body.rolling(w, min_periods=w).median()
    return _side((imb <= roll.quantile(1 - cfg["h3_q"])) & small, (imb >= roll.quantile(cfg["h3_q"])) & small,
                 m.index)


def daily_profile(m, cfg=CFG):
    """Per UTC day: POC, VAL, VAH. Each bar's volume is spread evenly over [low, high] (bar-level approximation);
    bins are cfg['vp_bin'] × the day's open wide. Value area grows from the POC towards the heavier neighbour
    until it holds cfg['vp_value'] of the volume. Indexed by the day it describes (known from the next day)."""
    rows = {}
    for day, g in m.groupby(m.index.floor("D")):
        width = cfg["vp_bin"] * g.open.iloc[0]
        lo_k = np.floor(g.low.min() / width)
        hi_k = max(np.ceil(g.high.max() / width), lo_k + 1)
        edges = np.arange(lo_k, hi_k + 1) * width
        vol = np.zeros(len(edges) - 1)
        for lo, hi, v in zip(g.low.to_numpy(), g.high.to_numpy(), g.volume.to_numpy()):
            if hi > lo:
                vol += v * np.clip(np.minimum(edges[1:], hi) - np.maximum(edges[:-1], lo), 0, None) / (hi - lo)
            else:
                vol[min(np.searchsorted(edges, lo, side="right") - 1, len(vol) - 1)] += v
        poc = int(np.argmax(vol))
        a, b, total = poc, poc, vol[poc]
        while total < cfg["vp_value"] * vol.sum():
            up = vol[b + 1] if b + 1 < len(vol) else -1
            down = vol[a - 1] if a > 0 else -1
            if up >= down:
                b += 1
                total += up
            else:
                a -= 1
                total += down
        rows[day] = {"poc": (edges[poc] + edges[poc + 1]) / 2, "val": edges[a], "vah": edges[b + 1]}
    return pd.DataFrame.from_dict(rows, orient="index").rename_axis("day")


def value_area_reentry(m, cfg=CFG):
    """Day opens outside yesterday's value area; the first M15 close back inside -> trade towards the other edge."""
    prof = daily_profile(m, cfg)
    day = m.index.floor("D")
    prev = prof.shift(1)
    prev = prev[prof.index.to_series().diff() == pd.Timedelta("1D")]   # yesterday must exist
    val, vah = (prev[k].reindex(day).to_numpy() for k in ("val", "vah"))
    day_open = m.open.groupby(day).transform("first").to_numpy()
    inside = (m.close.to_numpy() >= val) & (m.close.to_numpy() <= vah)
    out = pd.Series(np.where(inside & (day_open < val), 1, np.where(inside & (day_open > vah), -1, 0)), index=m.index)
    first = (out != 0).groupby(day).cumsum() == 1
    return out.where(first & (out != 0), 0)


RULES = {"H1 delta momentum": delta_momentum, "H2 CVD divergence": cvd_divergence,
         "H3 absorption": absorption, "H4 value-area re-entry": value_area_reentry}


def events(side, h):
    """Non-zero signals, skipping any that fall within h bars after a kept one (outcomes do not overlap)."""
    pos, out, nxt = np.flatnonzero(side.to_numpy()), [], -1
    for p in pos:
        if p >= nxt:
            out.append(p)
            nxt = p + h
    return pd.DataFrame({"signal_time": side.index[out], "side": side.to_numpy()[out]})


def outcomes(m, ev, h):
    """side × return from the next bar's open to the close h bars after the signal, in bps (GROSS)."""
    i = m.index.get_indexer(ev.signal_time)
    ok = i + h < len(m)
    i, ev = i[ok], ev[ok]
    ret = m.close.to_numpy()[i + h] / m.open.to_numpy()[i + 1] - 1
    return ev.assign(bps=ev.side.to_numpy() * ret * 1e4).reset_index(drop=True)


# --- research article 6: footprint, bubbles, delta divergence. `m` also has big_buy, big_sell and
# stack_{buy,sell}_{low,high} from lab/data/aggtrades.py (NaN when the bar has no stack).

def delta_divergence_candle(m, n=16):
    """Green bar at a new n-bar closing high with negative delta -> −1; red bar at a new low with positive delta -> +1."""
    d, c = delta(m), m.close
    bull = (c <= c.rolling(n).min()) & (c < m.open) & (d > 0)
    bear = (c >= c.rolling(n).max()) & (c > m.open) & (d < 0)
    return _side(bull, bear, m.index)


def stack_continuation(m):
    b, s = m.stack_buy_low.notna(), m.stack_sell_low.notna()
    return _side(b & ~s, s & ~b, m.index)


def stack_retest(m, max_bars=96):
    """First later touch of a stacked-imbalance zone, before any close beyond it -> trade the bounce."""
    n = len(m)
    low, high, close = (m[k].to_numpy() for k in ("low", "high", "close"))
    hit = {1: np.zeros(n, bool), -1: np.zeros(n, bool)}
    for d, side in ((1, "buy"), (-1, "sell")):
        zlo, zhi = m[f"stack_{side}_low"].to_numpy(), m[f"stack_{side}_high"].to_numpy()
        for t in np.flatnonzero(~np.isnan(zlo)):
            seg = slice(t + 1, min(t + 1 + max_bars, n))
            touch = low[seg] <= zhi[t] if d == 1 else high[seg] >= zlo[t]
            if not touch.any():
                continue
            k = int(np.argmax(touch))
            broken = close[seg][:k + 1] < zlo[t] if d == 1 else close[seg][:k + 1] > zhi[t]
            if not broken.any():
                hit[d][t + 1 + k] = True
    return _side(hit[1] & ~hit[-1], hit[-1] & ~hit[1], m.index)


def bubble_flow(m, cfg=CFG):
    net, w = m.big_buy - m.big_sell, cfg["window"]
    roll = net.rolling(w, min_periods=w)
    return _side((net >= roll.quantile(0.9)) & (net > 0), (net <= roll.quantile(0.1)) & (net < 0), m.index)


def bubble_extreme(m, cfg=CFG, n=96):
    """Large aggressive selling at a new n-bar low (capitulation) -> +1; large buying at a new high -> −1."""
    c, w = m.close, cfg["window"]
    q = lambda x: x.rolling(w, min_periods=w).quantile(0.95)
    bull = (c <= c.rolling(n).min()) & (m.big_sell >= q(m.big_sell)) & (m.big_sell > 0)
    bear = (c >= c.rolling(n).max()) & (m.big_buy >= q(m.big_buy)) & (m.big_buy > 0)
    return _side(bull, bear, m.index)


RULES6 = {"D1 delta-divergence candle": delta_divergence_candle, "F1 stacked imbalance": stack_continuation,
          "F2 stacked imbalance retest": stack_retest, "B1 bubble flow": bubble_flow,
          "B2 bubble at extreme": bubble_extreme}
