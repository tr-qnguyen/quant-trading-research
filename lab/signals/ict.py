"""ICT setup from research/ICT_RULES.md, shared by backtest and live.

A setup is decided at the CLOSE of M15 bar `signal_time`; the engine fills it at the next bar's open.
BASE_CFG is layer 0 of the rulebook (section 9); later layers are config overrides, see LAYERS.
"""
import numpy as np
import pandas as pd

from lab.signals.fvg import fvg_zones
from lab.signals.liquidity import daily_levels, mark_swept, session_levels
from lab.signals.mtf import align_closed
from lab.signals.structure import atr, structure_trend, swings

FREQ = {"15m": "15min", "1h": "1h", "4h": "4h", "1d": "1D"}
SESSION_SOURCES = ["session_asia", "session_london", "session_ny"]

BASE_CFG = {
    "swing_n": 2,                       # rulebook 1: fractal N, variants {2, 3}
    "trend_filter": True,               # research article 1: False = trade zones of both directions in any trend
    "zone_tfs": ["1h", "4h"],           # rulebook 3
    "fvg": {"atr_n": 14, "min_atr_frac": 0.1, "max_age": 50},
    "use_ifvg": False,                  # layer 1
    "premium_discount": False,          # layer 2
    "confirm_m15": False,               # layer 4: wait for an M15 FVG instead of entering on the touch
    "confirm_reaction": False,          # research article 4: enter after price bounces off the zone
    "reaction_atr": 1.0,                # bounce from the extreme since the touch, in M15 ATR
    "max_wait": 8,                      # M15 bars allowed between touch and confirmation
    "atr_n": 14,
    "stop_atr_buffer": 0.2,             # rulebook 6
    "stop_mode": "swing",               # swing | wide (research article 2: farther of swing and zone far edge)
    "tp_mode": "first",                 # rulebook 7: first | farthest | fixed
    "min_rr": 2.0,
    "fee_rate": 0.0005,                 # per side, taker default, UNVERIFIED (SPEC section 9)
    "tp_sources": ["prev_day", "d1_swing"],
    "sessions": {"asia": (20, 0), "london": (2, 5), "ny": (7, 10)},  # New York time killzones
}
LAYERS = {
    0: {},
    1: {"use_ifvg": True},
    2: {"use_ifvg": True, "premium_discount": True},
    3: {"use_ifvg": True, "premium_discount": True, "tp_sources": BASE_CFG["tp_sources"] + SESSION_SOURCES},
    4: {"use_ifvg": True, "premium_discount": True, "tp_sources": BASE_CFG["tp_sources"] + SESSION_SOURCES,
        "confirm_m15": True},
}

NEVER = np.iinfo(np.int64).max


def _ns(times):
    """Times as int64 nanoseconds (NaT -> NEVER). pandas may store us or ns, so the unit is pinned here."""
    return np.where(pd.isna(times), NEVER, pd.DatetimeIndex(times).as_unit("ns").asi8)


def premium_discount(zones, df, freq, n):
    """Layer 2 filter for zones of one timeframe. Returns (passes, known_from) per zone.
    Impulse of a zone created at bar t = from the last swing against its direction at or before bar t-2
    to the first swing in its direction at or after bar t-1 (an IFVG's t is the bar that inverted it).
    A long zone passes when its midpoint is below the impulse midpoint (discount), a short zone when above
    (premium). The answer is only known once both swings are confirmed.
    """
    sw = swings(df, n)
    pos = {k: df.index.get_indexer(sw.time[sw.kind == k]) for k in ("high", "low")}
    known = {k: sw.confirmed[sw.kind == k].to_numpy() for k in ("high", "low")}
    price = {k: sw.price[sw.kind == k].to_numpy() for k in ("high", "low")}
    step = pd.Timedelta(freq)
    passes, known_from = [], []
    for z in zones.itertuples():
        t = df.index.get_loc(z.created)
        against, along = ("low", "high") if z.direction == 1 else ("high", "low")
        i = np.searchsorted(pos[against], t - 2, side="right") - 1
        j = np.searchsorted(pos[along], t - 1, side="left")
        if i < 0 or j >= len(pos[along]):
            passes.append(False)
            known_from.append(pd.NaT)
            continue
        impulse_mid = (price[against][i] + price[along][j]) / 2
        zone_mid = (z.top + z.bottom) / 2
        passes.append(bool(zone_mid < impulse_mid) if z.direction == 1 else bool(zone_mid > impulse_mid))
        known_from.append(max(known[against][i], known[along][j]) + step)
    return np.array(passes, bool), pd.DatetimeIndex(known_from)


def _nearest_unswept_swing(price, bar, confirmed, u, d, entry, low, high):
    """Index of the stop swing for a trade decided at bar u: the most recent swing (low for long, high for short)
    confirmed by bar u that no later bar up to u has traded through. Unswept lows can only rise over time,
    so the most recent unswept one is also the nearest below price. None if there is none behind entry.
    """
    for j in range(np.searchsorted(confirmed, u, side="right") - 1, -1, -1):
        after = slice(bar[j] + 1, u + 1)
        swept = low[after].min() < price[j] if d == 1 else high[after].max() > price[j]
        if not swept:
            return j if (price[j] < entry if d == 1 else price[j] > entry) else None
    return None


def _take_profit(entry, stop, d, levels, t_close, cfg):
    """Pick the take-profit. Net R:R = (reward − cost) / (risk + cost), cost = round-trip fee at the entry price."""
    cost = 2 * cfg["fee_rate"] * entry
    risk = abs(entry - stop)
    if cfg["tp_mode"] == "fixed":
        return entry + d * (cfg["min_rr"] * (risk + cost) + cost), cfg["min_rr"]
    lv = levels
    ok = (lv["side"] == d) & (lv["known"] <= t_close) & (lv["swept"] > t_close) & (d * (lv["level"] - entry) > 0)
    cand = lv["level"][ok]
    if not len(cand):
        return None, None
    rr = (d * (cand - entry) - cost) / (risk + cost)
    dist = d * (cand - entry)
    if cfg["tp_mode"] == "first":
        good = rr >= cfg["min_rr"]
        if not good.any():
            return None, None
        i = np.flatnonzero(good)[np.argmin(dist[good])]
    else:
        i = np.argmax(dist)
        if rr[i] < cfg["min_rr"]:
            return None, None
    return cand[i], rr[i]


def ict_setups(bars, cfg):
    """bars: {"15m", "1h", "4h", "1d"} -> last-price OHLC DataFrames indexed by open time (UTC), gap-free.
    Returns one row per setup: signal_time, side (+1 long / −1 short), entry_ref (signal-bar close, used only
    for stop/TP sizing), stop, tp, rr_net and the zone that triggered it.
    """
    m = bars["15m"]
    idx, f = m.index, pd.Timedelta(FREQ["15m"])
    high, low, close = (m[k].to_numpy() for k in ("high", "low", "close"))
    n = cfg["swing_n"]

    trend_d1 = align_closed(structure_trend(bars["1d"], n), FREQ["1d"], idx, FREQ["15m"])
    trend_h4 = align_closed(structure_trend(bars["4h"], n), FREQ["4h"], idx, FREQ["15m"])
    trend = trend_d1.where(trend_d1 == trend_h4, 0).fillna(0).to_numpy()
    allowed = {d: (trend == d) if cfg["trend_filter"] else np.ones(len(idx), bool) for d in (1, -1)}

    zone_list = []
    for tf in cfg["zone_tfs"]:
        z = fvg_zones(bars[tf], FREQ[tf], cfg["fvg"]).assign(tf=tf)
        if not cfg["use_ifvg"]:
            z = z[z.kind == "fvg"]
        if cfg["premium_discount"]:
            passes, pd_known = premium_discount(z, bars[tf], FREQ[tf], n)
            later = pd.concat([z.known_from, pd.Series(pd_known, index=z.index)], axis=1).max(axis=1)
            z = z.assign(known_from=later)[passes]
        zone_list.append(z)
    zones = pd.concat(zone_list, ignore_index=True)
    zone_start = idx.searchsorted(zones.known_from)
    zone_end = np.where(zones.invalid_from.isna(), len(idx), idx.searchsorted(zones.invalid_from.fillna(idx[0])))

    conf = {}
    if cfg["confirm_m15"]:
        m_fvg = fvg_zones(m, FREQ["15m"], cfg["fvg"])
        for d in (1, -1):
            conf[d] = np.zeros(len(idx), bool)
            conf[d][idx.get_indexer(m_fvg.created[(m_fvg.kind == "fvg") & (m_fvg.direction == d)])] = True

    sw = swings(m, n)
    sw_pos = {k: idx.get_indexer(sw.confirmed[sw.kind == k]) for k in ("high", "low")}
    sw_price = {k: sw.price[sw.kind == k].to_numpy() for k in ("high", "low")}
    sw_bar = {k: idx.get_indexer(sw.time[sw.kind == k]) for k in ("high", "low")}
    a = atr(m, cfg["atr_n"]).to_numpy()

    lv = daily_levels(bars["1d"], n)
    if any(s in SESSION_SOURCES for s in cfg["tp_sources"]):
        lv = pd.concat([lv, session_levels(m, FREQ["15m"], cfg["sessions"])], ignore_index=True)
    lv = mark_swept(lv[lv.source.isin(cfg["tp_sources"])].reset_index(drop=True), m)
    levels = {"level": lv.level.to_numpy(), "side": lv.side.to_numpy(),
              "known": _ns(lv.known_from), "swept": _ns(lv.swept)}

    rows = []
    for z, start, end in zip(zones.itertuples(), zone_start, zone_end):
        d = z.direction
        if start >= end:
            continue
        seg = slice(start, end)
        touched = ((low[seg] <= z.top) if d == 1 else (high[seg] >= z.bottom)) & allowed[d][seg]
        if not touched.any():
            continue
        s = start + int(np.argmax(touched))
        u = s
        if cfg["confirm_m15"]:
            window = conf[d][s + 1:s + 1 + cfg["max_wait"]]
            if not window.any():
                continue
            u = s + 1 + int(np.argmax(window))
        elif cfg["confirm_reaction"]:
            stop_bar = min(s + 1 + cfg["max_wait"], len(idx))
            # extreme since the touch, up to and including each candidate bar
            ext = (np.minimum.accumulate(low[s:stop_bar]) if d == 1 else np.maximum.accumulate(high[s:stop_bar]))[1:]
            moved = d * (close[s + 1:stop_bar] - ext) >= cfg["reaction_atr"] * a[s + 1:stop_bar]
            if not moved.any():
                continue
            u = s + 1 + int(np.argmax(moved))
        broken = (close[s:u + 1] < z.bottom) if d == 1 else (close[s:u + 1] > z.top)
        if broken.any() or (~allowed[d][s:u + 1]).any():
            continue

        entry = close[u]
        kind = "low" if d == 1 else "high"
        j = _nearest_unswept_swing(sw_price[kind], sw_bar[kind], sw_pos[kind], u, d, entry, low, high)
        if np.isnan(a[u]) or (j is None and cfg["stop_mode"] == "swing"):
            continue
        stop_level, stop_swing = (sw_price[kind][j], idx[sw_bar[kind][j]]) if j is not None else (np.nan, pd.NaT)
        if cfg["stop_mode"] == "wide":
            edge = z.bottom if d == 1 else z.top
            if j is None or d * (edge - stop_level) < 0:
                stop_level, stop_swing = edge, pd.NaT
            if d * (entry - stop_level) <= 0:
                continue
        stop = stop_level - d * cfg["stop_atr_buffer"] * a[u]
        tp, rr = _take_profit(entry, stop, d, levels, (idx[u] + f).value, cfg)
        if tp is None:
            continue
        rows.append((idx[u], d, entry, stop, tp, rr, idx[s], z.tf, z.kind, z.top, z.bottom, z.created,
                     stop_level, stop_swing))

    out = pd.DataFrame(rows, columns=["signal_time", "side", "entry_ref", "stop", "tp", "rr_net", "touch_time",
                                      "zone_tf", "zone_kind", "zone_top", "zone_bottom", "zone_created",
                                      "stop_level", "stop_swing"])
    # several zones can fire on the same bar: keep the one nearest to price (rulebook 3)
    out["nearness"] = np.where(out.side == 1, out.zone_top, -out.zone_bottom)
    out = out.sort_values(["signal_time", "side", "nearness"], ascending=[True, True, False])
    return out.drop_duplicates(["signal_time", "side"]).drop(columns="nearness").reset_index(drop=True)
