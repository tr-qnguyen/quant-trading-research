"""Per-run metrics from a trade log (SPEC section 5), GROSS and NET side by side.
Bootstrap confidence intervals and the regime breakdown belong to Module 5 and are not computed here.
"""
import numpy as np
import pandas as pd


def _equity(trades, pnl_col, initial):
    """Realized equity after each exit, in exit order, starting from `initial`."""
    t = trades.sort_values("exit_time")
    return pd.Series(initial + t[pnl_col].cumsum().to_numpy(), index=t.exit_time)


def max_drawdown(equity, initial):
    path = np.r_[initial, equity.to_numpy()]
    peak = np.maximum.accumulate(path)
    return float(np.max(1 - path / peak))


def longest_losing_streak(pnl):
    best = run = 0
    for x in pnl:
        run = run + 1 if x <= 0 else 0
        best = max(best, run)
    return best


def sharpe_daily(equity, initial):
    """Annualized Sharpe of daily realized-equity returns, 365 days (crypto trades every day), zero risk-free rate."""
    if equity.empty:
        return np.nan
    start = equity.index[0].floor("D") - pd.Timedelta("1D")
    daily = pd.concat([pd.Series([initial], index=[start]), equity]).resample("1D").last().ffill()
    r = daily.pct_change().dropna()
    return float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else np.nan


def summarize(trades, initial_equity):
    out = {"trades": len(trades)}
    if trades.empty:
        return out
    t = trades.sort_values("exit_time")
    for kind in ("gross", "net"):
        pnl, r = t[f"{kind}_pnl"], t[f"{kind}_r"]
        eq = _equity(t, f"{kind}_pnl", initial_equity)
        wins, losses = pnl[pnl > 0].sum(), -pnl[pnl <= 0].sum()
        out.update({
            f"win_rate_{kind}": float((pnl > 0).mean()),
            f"mean_r_{kind}": float(r.mean()),
            f"ev_per_trade_{kind}": float(pnl.mean()),
            # t-stat assumes independent trades with finite variance; fat tails and clustering make it optimistic
            f"t_stat_r_{kind}": float(r.mean() / r.std() * np.sqrt(len(r))) if len(r) > 1 and r.std() > 0 else np.nan,
            f"profit_factor_{kind}": float(wins / losses) if losses > 0 else np.inf,
            f"max_drawdown_{kind}": max_drawdown(eq, initial_equity),
            f"longest_losing_streak_{kind}": longest_losing_streak(pnl),
            f"sharpe_{kind}": sharpe_daily(eq, initial_equity),
            f"final_equity_{kind}": float(eq.iloc[-1]),
        })
    out.update({
        "liquidations": int((t.exit_reason == "liquidation").sum()),
        "ambiguous_pct": float(t.ambiguous.mean() * 100),
        "exit_reasons": t.exit_reason.value_counts().to_dict(),
        "mean_leverage": float(t.leverage.mean()),
        "max_leverage": float(t.leverage.max()),
        "total_fees": float(t.fees.sum()),
        "total_funding": float(t.funding.sum()),
        "mark_missing_bars": int(t.mark_missing_bars.sum()),
    })
    return out
