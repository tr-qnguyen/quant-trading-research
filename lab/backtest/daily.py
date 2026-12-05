"""Daily portfolio backtest for weight-based strategies (research/article9_design.md).

Weight w decided at the close of day t is held during day t + 1: return = w × (close / open − 1) of day t + 1,
minus cost × |change of weight| at the open, minus w × the funding rates paid on day t + 1 (real times and rates;
positive rate: longs pay). Returns are fractions of equity; equity compounds daily.
"""
import numpy as np
import pandas as pd

CFG = {"fee": 0.0005, "slippage": 0.0001, "mmr": 0.004}


def run_daily(daily, weights, funding, start, cfg=CFG):
    """daily: 1d OHLC (UTC); weights: decided weight per day (index = decision day); funding: index funding_time,
    column rate. Returns one row per holding day from `start`."""
    hold = weights.shift(1).reindex(daily.index)
    d = daily[daily.index >= start].copy()
    w = hold.loc[d.index]
    if w.isna().any():
        raise ValueError(f"no weight for {w.index[w.isna()][0]}: start later")
    traded = (w - w.shift(1, fill_value=0.0)).abs()
    fund = funding.rate.groupby(funding.index.floor("D")).sum().reindex(d.index).fillna(0.0)
    out = pd.DataFrame({"weight": w, "asset_ret": d.close / d.open - 1}, index=d.index)
    out["gross"] = w * out.asset_ret
    out["cost"] = traded * (cfg["fee"] + cfg["slippage"])
    out["funding"] = w * fund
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
