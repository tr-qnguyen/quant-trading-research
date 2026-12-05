"""Daily time-series momentum with volatility targeting (research/article9/design.md)."""
import numpy as np
import pandas as pd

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
