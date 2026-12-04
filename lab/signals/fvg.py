"""Fair value gaps (FVG) and inverted FVGs (IFVG) as zones with a known-from / invalid-from lifetime."""
import numpy as np
import pandas as pd

from lab.signals.structure import atr

COLUMNS = ["kind", "direction", "created", "top", "bottom", "known_from", "invalid_from", "end_reason"]


def _lifetime(close, start, direction, top, bottom, max_age):
    """First bar after `start` whose close goes fully through the zone against it, else expiry after max_age bars.
    Returns (end position, reason) or (None, None) when the data ends first.
    """
    window = close[start + 1:start + 1 + max_age]
    through = window < bottom if direction == 1 else window > top
    if through.any():
        return start + 1 + int(np.argmax(through)), "inverted"
    if len(window) == max_age:
        return start + max_age, "expired"
    return None, None


def fvg_zones(df, freq, cfg):
    """Zones from 3-bar gaps. Bullish at bar t: low[t] > high[t-2], zone [high[t-2], low[t]]; bearish mirrored.
    Gaps narrower than min_atr_frac * ATR(atr_n) are dropped.
    A zone is usable on bars with known_from <= open time < invalid_from (both are times the fact becomes known:
    the close of the creating / invalidating bar). It ends when a close goes fully through it ("inverted")
    or after max_age bars ("expired"). An inverted FVG becomes an IFVG of the opposite direction with the same
    bounds and the same lifetime rules; an IFVG that is closed through simply ends.
    """
    step = pd.Timedelta(freq)
    h, l, c = (df[k].to_numpy() for k in ("high", "low", "close"))
    a = atr(df, cfg["atr_n"]).to_numpy()
    idx = df.index
    rows = []

    def add(kind, direction, pos, top, bottom):
        end, reason = _lifetime(c, pos, direction, top, bottom, cfg["max_age"])
        rows.append((kind, direction, idx[pos], top, bottom, idx[pos] + step,
                     idx[end] + step if end is not None else pd.NaT, reason))
        return end, reason

    for t in range(2, len(df)):
        for direction, top, bottom in ((1, l[t], h[t - 2]), (-1, l[t - 2], h[t])):
            if top <= bottom or np.isnan(a[t]) or top - bottom < cfg["min_atr_frac"] * a[t]:
                continue
            end, reason = add("fvg", direction, t, top, bottom)
            if reason == "inverted":
                add("ifvg", -direction, end, top, bottom)
    return pd.DataFrame(rows, columns=COLUMNS)
