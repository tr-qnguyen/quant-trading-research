"""Daily time-series momentum with volatility targeting (research/article9/design.md)."""
import numpy as np
import pandas as pd

from lab.signals import structure

CFG = {"lookbacks": [20, 60, 120], "target_vol": 0.40, "max_weight": 2.0, "long_only": False}


def tsmom_signal(close, lookbacks):
    """Average sign of the N-day log return over the lookbacks; decided at the close of each day."""
    lp = np.log(close)
    return pd.concat([np.sign(lp - lp.shift(n)) for n in lookbacks], axis=1).mean(axis=1, skipna=False)


def target_weights(close, var_forecast, cfg=CFG):
    """Weight decided at the close of day t, held on day t + 1. var_forecast is indexed by the day it forecasts,
    so the forecast for day t + 1 is var_forecast.shift(-1) at row t (known at the close of t)."""
    s = pd.Series(1.0, index=close.index) if cfg["long_only"] else tsmom_signal(close, cfg["lookbacks"])
    sigma_next = np.sqrt(var_forecast.shift(-1))
    w = s * (cfg["target_vol"] / np.sqrt(365)) / sigma_next
    return w.clip(-cfg["max_weight"], cfg["max_weight"])


MTF_CFG = {"long": 130, "mid": 65, "short": 14, "very_short": 2, "method": "B", "long_filter": True,
           "turn_window": 3, "swing_n": 3, "buffer_atr": 0.5, "max_swing_age": 60, "max_stop_atr_d1": 3.0}


def roc(close, n):
    """Rate of change over n bars: close_t / close_{t-n} - 1."""
    return close / close.shift(n) - 1


def mtf_direction(close, cfg=MTF_CFG):
    """Trade direction decided at the close of bar t (research/article13/design.md section 3), NaN-free {-1, 0, 1}.
    A: mid, short and very short momentum agree. B: mid sets the direction, short momentum is against it now or was
    in the last turn_window bars (the pullback), very short is back with it. long_filter adds sign(long) == d."""
    s = {k: np.sign(roc(close, cfg[k])) for k in ("long", "mid", "short", "very_short")}
    d = s["mid"]
    if cfg["method"] == "A":
        ok = (s["short"] == d) & (s["very_short"] == d)
    else:
        was_against = pd.concat([s["short"].shift(k) == -d for k in range(cfg["turn_window"] + 1)], axis=1).any(axis=1)
        ok = was_against & (s["very_short"] == d)
    if cfg["long_filter"]:
        ok &= s["long"] == d
    return d.where(ok & (d != 0), 0.0).fillna(0.0)


def structure_stops(decisions, swing_bars, swing_lag, d1_atr, cfg=MTF_CFG):
    """Stop for each decision (rows: time, side, ref_price, all known at `time`): the most recently confirmed swing low
    below ref_price for a long (swing high above it for a short), confirmed at most max_swing_age swing bars before,
    moved out by buffer_atr x ATR(14) of the swing timeframe. swing_lag = time from a bar's index stamp until it is
    closed (bar length for open-time bars, 0 for close-time bars). NaN when no valid swing exists or the stop is
    farther than max_stop_atr_d1 x d1_atr (ATR of the decision day, same rows as decisions)."""
    sw = structure.swings(swing_bars, cfg["swing_n"])
    sw["known"] = sw.confirmed + swing_lag
    a = structure.atr(swing_bars)
    a_known = pd.Series(a.to_numpy(), index=swing_bars.index + swing_lag)
    pos = swing_bars.index.get_indexer(sw.time)
    out = []
    for t, side, ref, atr_d1 in zip(decisions.time, decisions.side, decisions.ref_price, d1_atr):
        last = swing_bars.index.searchsorted(t - swing_lag, side="right") - 1   # last closed swing-tf bar
        kind = "low" if side == 1 else "high"
        ok = (sw.kind == kind) & (sw.known <= t) & (pos >= last - cfg["max_swing_age"]) & (side * (ref - sw.price) > 0)
        if not ok.any() or last < 0:
            out.append(np.nan)
            continue
        level = sw.price[ok].iloc[-1]          # swings are sorted by confirmation time
        buffer = cfg["buffer_atr"] * a_known[a_known.index <= t].iloc[-1]
        stop = level - side * buffer
        out.append(stop if abs(ref - stop) <= cfg["max_stop_atr_d1"] * atr_d1 else np.nan)
    return pd.Series(out, index=decisions.index, dtype=float)


def mtf_setups(d1, d1_lag, swing_bars, swing_lag, cfg=MTF_CFG):
    """Daily decisions for article 13: rows (time = close of the D1 bar, side, stop). d1_lag as swing_lag for d1."""
    side = mtf_direction(d1.close, cfg)
    atr_d1 = structure.atr(d1)
    keep = (side != 0) & atr_d1.notna()
    dec = pd.DataFrame({"time": d1.index[keep] + d1_lag, "side": side[keep].astype(int).to_numpy(),
                        "ref_price": d1.close[keep].to_numpy()})
    dec["stop"] = structure_stops(dec, swing_bars, swing_lag, atr_d1[keep].to_numpy(), cfg).to_numpy()
    return dec[dec.stop.notna()].reset_index(drop=True)
