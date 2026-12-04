"""Liquidity levels (previous-day, D1 swing and killzone session highs/lows), when they are swept, and sweep signals."""
import numpy as np
import pandas as pd

from lab.signals.structure import swings

NY = "America/New_York"


def daily_levels(d1, n):
    """Previous-day high/low and D1 fractal swing highs/lows. side +1 = buy-side (above highs), -1 = sell-side.
    known_from = close of the bar that makes the level known (day close, or close of the swing-confirming day).
    """
    day = pd.Timedelta("1D")
    prev = pd.concat([
        pd.DataFrame({"level": d1.high, "side": 1, "source": "prev_day", "known_from": d1.index + day}),
        pd.DataFrame({"level": d1.low, "side": -1, "source": "prev_day", "known_from": d1.index + day}),
    ])
    sw = swings(d1, n)
    swing = pd.DataFrame({"level": sw.price, "side": np.where(sw.kind == "high", 1, -1), "source": "d1_swing",
                          "known_from": sw.confirmed + day})
    return pd.concat([prev, swing], ignore_index=True)


def session_levels(df, freq, sessions):
    """High/low of each killzone session. sessions: {name: (start_hour, end_hour)} in New York time; a start later
    than the end wraps over midnight (Asia 20 -> 0 starts the previous evening). known_from = close of the last bar.
    """
    ny = df.index.tz_convert(NY)
    hour = ny.hour + ny.minute / 60
    out = []
    for name, (start, end) in sessions.items():
        inside = (hour >= start) & (hour < end) if start < end else (hour >= start) | (hour < end)
        part = df[inside]
        # session key = NY date on which the session started
        key = (ny[inside] - pd.Timedelta(hours=start)).date
        g = part.groupby(key)
        known = pd.Series(part.index, index=part.index).groupby(key).max() + pd.Timedelta(freq)
        for side, col, agg in ((1, "high", "max"), (-1, "low", "min")):
            out.append(pd.DataFrame({"level": g[col].agg(agg).to_numpy(), "side": side, "source": f"session_{name}",
                                     "known_from": known.to_numpy()}))
    return pd.concat(out, ignore_index=True)


def mark_swept(levels, df):
    """Add `swept` = open time of the first bar (open >= known_from) that trades through the level
    (high > level for buy-side, low < level for sell-side). NaT if never swept within df.
    """
    h, l = df.high.to_numpy(), df.low.to_numpy()
    starts = df.index.searchsorted(levels.known_from.to_numpy())
    swept = []
    for start, level, side in zip(starts, levels.level.to_numpy(), levels.side.to_numpy()):
        hit = h[start:] > level if side == 1 else l[start:] < level
        swept.append(df.index[start + int(np.argmax(hit))] if hit.any() else pd.NaT)
    return levels.assign(swept=pd.DatetimeIndex(swept, tz="UTC"))


def sweep_signal(levels, df):
    """Liquidity sweep on the bar that first takes a level and closes back inside:
    -1 when a buy-side level is taken and close < level, +1 when a sell-side level is taken and close > level.
    Needs `swept` from mark_swept on the same df.
    """
    hit = levels.dropna(subset=["swept"])
    close, level, side = df.close.reindex(hit.swept).to_numpy(), hit.level.to_numpy(), hit.side.to_numpy()
    rejected = np.where(side == 1, close < level, close > level)
    # a bar sweeping both sides at once nets to 0
    votes = pd.Series(-side[rejected], index=pd.DatetimeIndex(hit.swept)[rejected]).groupby(level=0).sum()
    return np.sign(votes).reindex(df.index, fill_value=0).astype(int)
