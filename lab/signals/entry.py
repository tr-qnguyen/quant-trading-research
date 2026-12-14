"""Entry timing without order book data (research/article14/design.md): liquidity levels and the price / executed
volume parts of Liquidity Breakout (LB) and Absorption Rejection (AR). Every decision uses closed bars only.

Bars (any entry timeframe) are indexed by open time and carry open, high, low, close, volume, taker_buy_volume.
"""
import numpy as np
import pandas as pd

from lab.signals import liquidity, structure

CFG = {"max_age": "5D", "swing_n": 3, "equal_tol_atr": 0.1, "equal_min_bars": 5,
       "sessions": {"asia": (20, 0), "london": (2, 5)},       # New York hours, SPEC section 9
       "stat_window": 96, "lb_accept_bars": 2, "ar_abs_q": 0.75, "ar_break_bars": 3}


def _weekly_levels(d1):
    week = d1.index - pd.to_timedelta(d1.index.day_of_week, unit="D")           # ISO week start (Monday, UTC)
    g = d1.groupby(week)
    known = g.high.max().index + pd.Timedelta("7D")
    return pd.concat([pd.DataFrame({"level": g.high.max().to_numpy(), "side": 1, "source": "prev_week",
                                    "known_from": known}),
                      pd.DataFrame({"level": g.low.min().to_numpy(), "side": -1, "source": "prev_week",
                                    "known_from": known})])


def _equal_levels(sw, h4, cfg):
    """Two H4 swings of one kind within equal_tol_atr x ATR(14, H4) and at least equal_min_bars apart."""
    a = structure.atr(h4).reindex(sw.time).to_numpy()
    pos = h4.index.get_indexer(sw.time)
    out = []
    for kind, side in (("high", 1), ("low", -1)):
        k = np.flatnonzero((sw.kind == kind).to_numpy())
        for j_i, j in enumerate(k):
            for i in k[:j_i]:
                if (sw.known.iloc[j] - sw.known.iloc[i] <= pd.Timedelta(cfg["max_age"])
                        and pos[j] - pos[i] >= cfg["equal_min_bars"]
                        and abs(sw.price.iloc[j] - sw.price.iloc[i]) <= cfg["equal_tol_atr"] * a[j]):
                    lvl = max if side == 1 else min
                    out.append((lvl(sw.price.iloc[i], sw.price.iloc[j]), side, "equal", sw.known.iloc[j]))
    return pd.DataFrame(out, columns=["level", "side", "source", "known_from"])


def liquidity_pool(d1, h4, m15, cfg=CFG):
    """All levels with the time they become known (UTC) and expire. side +1 = buy-side (a high), -1 = sell-side."""
    prev_day = liquidity.daily_levels(d1, cfg["swing_n"])
    prev_day = prev_day[prev_day.source == "prev_day"]
    sw = structure.swings(h4, cfg["swing_n"])
    sw["known"] = sw.confirmed + pd.Timedelta("4h")
    swing = pd.DataFrame({"level": sw.price, "side": np.where(sw.kind == "high", 1, -1), "source": "h4_swing",
                          "known_from": sw.known})
    parts = [prev_day, _weekly_levels(d1), liquidity.session_levels(m15, "15min", cfg["sessions"]), swing,
             _equal_levels(sw, h4, cfg)]
    pool = pd.concat(parts, ignore_index=True)
    pool["known_from"] = pd.DatetimeIndex(pool.known_from).tz_convert("UTC")
    pool["expires"] = pool.known_from + pd.Timedelta(cfg["max_age"])
    return pool.sort_values("known_from", ignore_index=True)


def setup_events(bars, freq, pool, setup, variant, cfg=CFG):
    """Events of one setup variant: rows (bar = open time of the event bar, time = its close, direction, level,
    source). direction is the setup's own trade direction (LB: through the level; AR: back from it); the bias filter
    is applied by the caller. Each level gives at most one event."""
    o, h, l, c, v = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    delta = 2 * bars.taker_buy_volume.to_numpy(float) - v
    w = cfg["stat_window"]
    vol_med = bars.volume.shift(1).rolling(w).median().to_numpy()
    abs_q = pd.Series(np.abs(delta), index=bars.index).shift(1).rolling(w).quantile(cfg["ar_abs_q"]).to_numpy()
    idx = bars.index
    bar_len = pd.Timedelta(freq)
    # a bar can be used once it is fully after the level became known (its open >= known_from)
    start = idx.searchsorted(pool.known_from.to_numpy())
    stop = idx.searchsorted(pool.expires.to_numpy())
    out = []
    for s0, s1, level, side, src in zip(start, stop, pool.level.to_numpy(), pool.side.to_numpy(),
                                        pool.source.to_numpy()):
        if s0 >= s1:
            continue
        if setup == "LB":
            d = side
            hit = np.flatnonzero(d * c[s0:s1] > d * level)
            if not len(hit):
                continue
            t = s0 + hit[0]
            if variant >= 1 and not (delta[t] * d > 0 and v[t] >= vol_med[t]):
                continue
            if variant >= 2:
                n = cfg["lb_accept_bars"]
                if t + n >= len(c) or not np.all(d * c[t + 1:t + n + 1] > d * level):
                    continue
                t += n
        else:
            d = -side
            through = np.flatnonzero((h[s0:s1] > level) if side == 1 else (l[s0:s1] < level))
            if not len(through):
                continue
            t = s0 + through[0]
            if not d * c[t] > d * level:                   # closed beyond: a breakout, not a rejection
                continue
            if variant >= 1 and not (delta[t] * d < 0 and abs(delta[t]) >= abs_q[t]):
                continue
            if variant >= 2:
                ref = h[t] if d == 1 else l[t]
                nxt = np.flatnonzero(d * c[t + 1:t + 1 + cfg["ar_break_bars"]] > d * ref)
                if not len(nxt):
                    continue
                t = t + 1 + nxt[0]
        out.append((idx[t], idx[t] + bar_len, int(d), level, src))
    cols = list(zip(*out)) if out else [[]] * 5
    ev = pd.DataFrame({"bar": pd.DatetimeIndex(cols[0], dtype=idx.dtype), "time": pd.DatetimeIndex(cols[1], dtype=idx.dtype),
                       "direction": np.asarray(cols[2], dtype=int), "level": np.asarray(cols[3], dtype=float),
                       "source": pd.Series(cols[4], dtype=object)})
    return ev.sort_values(["time", "level"], kind="stable", ignore_index=True)
