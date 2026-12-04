"""Market structure: ATR, fractal swings, trend and regime labels. Every output uses data up to bar t only."""
import numpy as np
import pandas as pd


def atr(df, n=14):
    """Wilder ATR: true range = max(high-low, |high-prev close|, |low-prev close|), smoothed with alpha = 1/n."""
    prev = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - prev).abs(), (df.low - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def swings(df, n):
    """Fractal swings: a swing high at bar i has high[i] strictly above the n highs before and the n highs after it.
    It only exists once bar i+n has closed, so `confirmed` = open time of bar i+n (known at that bar's close).
    Bars are counted by position: the caller passes a gap-free series.
    """
    rev = lambda s: s.iloc[::-1]
    h, l = df.high, df.low
    is_high = (h > h.shift(1).rolling(n).max()) & (h > rev(rev(h).shift(1).rolling(n).max()))
    is_low = (l < l.shift(1).rolling(n).min()) & (l < rev(rev(l).shift(1).rolling(n).min()))
    out = []
    for kind, mask, price in (("high", is_high, h), ("low", is_low, l)):
        pos = np.flatnonzero(mask.to_numpy())
        out.append(pd.DataFrame({"time": df.index[pos], "confirmed": df.index[pos + n], "kind": kind,
                                 "price": price.to_numpy()[pos]}))
    return pd.concat(out).sort_values(["confirmed", "time"], ignore_index=True)


def _asof(events, col, index):
    """Value of `col` from the latest event with confirmed <= t, for every t in index."""
    s = events.drop_duplicates("confirmed", keep="last").set_index("confirmed")[col]
    return s.reindex(index, method="ffill")


def structure_trend(df, n):
    """+1 when the last two confirmed swing highs AND lows both rise (HH + HL), -1 when both fall (LH + LL),
    0 otherwise (sideways). NaN until two highs and two lows are confirmed.
    """
    sw = swings(df, n)
    state = {}
    for kind in ("high", "low"):
        k = sw[sw.kind == kind].copy()
        k["rising"] = np.sign(k.price.diff())
        state[kind] = _asof(k.iloc[1:], "rising", df.index)
    both = state["high"] + state["low"]
    return pd.Series(np.select([both == 2, both == -2], [1.0, -1.0], 0.0), index=df.index).where(both.notna())


def regime_structure(df, n):
    """Structure regime: up/down from structure_trend; pullback_up = up while the latest confirmed swing is a high
    (price is in the retrace leg after a new high); pullback_down mirrors it; range otherwise.
    """
    trend = structure_trend(df, n)
    last_kind = _asof(swings(df, n), "kind", df.index)
    lab = pd.Series("range", index=df.index, dtype=object)
    lab[trend == 1] = np.where(last_kind[trend == 1] == "high", "pullback_up", "up")
    lab[trend == -1] = np.where(last_kind[trend == -1] == "low", "pullback_down", "down")
    lab[trend.isna()] = np.nan
    return lab


def regime_ma(close, cfg):
    """MA regime. up/down: close vs the long MA, and the long-MA slope (% change over slope_n bars) beyond a threshold.
    pullback_up: up but close < mid MA; pullback_down: down but close > mid MA. range: everything else.
    NaN during the MA warm-up.
    """
    ma_long = close.rolling(cfg["ma_long"]).mean()
    ma_mid = close.rolling(cfg["ma_mid"]).mean()
    slope = ma_long.pct_change(cfg["slope_n"], fill_method=None)
    up = (close > ma_long) & (slope > cfg["slope_min"])
    down = (close < ma_long) & (slope < -cfg["slope_min"])
    lab = pd.Series("range", index=close.index, dtype=object)
    lab[up] = np.where(close[up] < ma_mid[up], "pullback_up", "up")
    lab[down] = np.where(close[down] > ma_mid[down], "pullback_down", "down")
    lab[slope.isna() | ma_mid.isna()] = np.nan
    return lab


def regime_momentum(close, cfg):
    """Regime by n-bar return: > +thr up, < -thr down, otherwise range."""
    ret = close / close.shift(cfg["n"]) - 1
    lab = pd.Series(np.where(ret > cfg["thr"], "up", np.where(ret < -cfg["thr"], "down", "range")),
                    index=close.index, dtype=object)
    lab[ret.isna()] = np.nan
    return lab
