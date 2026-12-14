"""Daily portfolio backtest for weight-based strategies (research/article9/design.md).

Weight w decided at the close of day t is held during day t + 1: return = w × (close / open − 1) of day t + 1,
minus cost × |change of weight| at the open, minus the funding paid on day t + 1 (real times and rates; positive
rate: longs pay). Returns are fractions of equity; equity compounds daily.

Funding timing (SPEC section 4: only the position held at fundingTime pays): the new weight is executed at the
open + exec_delay, because the order can only be sent after the 00:00 UTC close is known. A funding event before that
moment (the 00:00 event, often stamped a few ms after midnight) is paid by the previous day's weight; later events
by the new weight. Any exec_delay between a few ms and the next funding time gives the same result.
"""
import numpy as np
import pandas as pd

CFG = {"fee": 0.0005, "slippage": 0.0001, "mmr": 0.004, "exec_delay": "1min"}


def run_daily(daily, weights, funding, start, cfg=CFG):
    """daily: 1d OHLC (UTC); weights: decided weight per day (index = decision day); funding: index funding_time,
    column rate. Returns one row per holding day from `start`."""
    delay = pd.Timedelta(cfg.get("exec_delay", CFG["exec_delay"]))
    if str(funding.index.tz) != "UTC" or funding.index.has_duplicates or funding.rate.isna().any():
        raise ValueError("funding must have a UTC index without duplicates and no missing rate")
    if not pd.Timedelta(0) <= delay < pd.Timedelta("1h"):          # 1 h = shortest Binance funding interval
        raise ValueError(f"exec_delay {delay} must be in [0, 1h)")
    hold = weights.shift(1).reindex(daily.index)
    d = daily[daily.index >= start].copy()
    if (d.index.to_series().diff().iloc[1:] != pd.Timedelta("1D")).any():
        raise ValueError("daily bars must be consecutive days: a missing day has no known position")
    w = hold.loc[d.index]
    if w.isna().any():
        raise ValueError(f"no weight for {w.index[w.isna()][0]}: start later")
    w_prev = w.shift(1, fill_value=0.0)                  # nothing is held before the first day
    traded = (w - w_prev).abs()
    ev = funding[(funding.index >= d.index[0]) & (funding.index < d.index[-1] + pd.Timedelta("1D"))]
    day = ev.index.floor("D")
    executed = ev.index >= day + delay
    held = np.where(executed, w.reindex(day).to_numpy(), w_prev.reindex(day).to_numpy())
    paid = pd.Series(held * ev.rate.to_numpy(), index=day)
    out = pd.DataFrame({"weight": w, "asset_ret": d.close / d.open - 1}, index=d.index)
    out["gross"] = w * out.asset_ret
    out["cost"] = traded * (cfg["fee"] + cfg["slippage"])
    out["funding"] = paid.groupby(level=0).sum().reindex(d.index).fillna(0.0)
    out["funding_events"] = paid.groupby(level=0).size().reindex(d.index).fillna(0).astype(int)  # 0 = none in input
    out["net"] = out.gross - out.cost - out.funding
    # worst intraday move against the position, as a fraction of equity (equity is the only margin)
    adverse = np.where(w > 0, w * (d.low / d.open - 1), np.where(w < 0, w * (d.high / d.open - 1), 0.0))
    out["worst_intraday"] = adverse
    out["liquidated"] = adverse <= -(1 - cfg["mmr"])
    return out


def summary(r, periods=365):
    """r: daily net returns. CAGR, vol, Sharpe, max drawdown, worst month."""
    eq = (1 + r).cumprod()
    years = len(r) / periods
    dd = eq / eq.cummax() - 1
    monthly = (1 + r).groupby(r.index.strftime("%Y-%m")).prod() - 1
    return {"CAGR": eq.iloc[-1] ** (1 / years) - 1, "ann vol": r.std(ddof=1) * np.sqrt(periods),
            "Sharpe": r.mean() / r.std(ddof=1) * np.sqrt(periods), "max DD": dd.min(),
            "worst month": monthly.min(), "final equity ×": eq.iloc[-1]}
