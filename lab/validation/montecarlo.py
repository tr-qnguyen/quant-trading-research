"""Trade-level Monte Carlo (G1) and regime-conditional Monte Carlo (G2) on R-multiples.

Input is a vector of per-trade net R (profit / initial risk, costs included). Output is a distribution of
equity paths under fixed-fractional sizing: equity_k = equity_{k-1} * (1 + risk * R_k).
Resampling only reshuffles the observed trades: it cannot create edge that the trade record does not contain,
and its results inherit every bias of the backtest that produced the trades.
"""
import numpy as np
import pandas as pd


def resample_iid(r, n_paths, n_trades, rng):
    r = np.asarray(r, dtype=float)
    return r[rng.integers(0, len(r), size=(n_paths, n_trades))]


def resample_block(r, n_paths, n_trades, block, rng):
    """Circular block bootstrap: keeps runs of `block` consecutive trades, so serial dependence
    (streaks of losses) survives the resampling."""
    r = np.asarray(r, dtype=float)
    n_blocks = -(-n_trades // block)
    starts = rng.integers(0, len(r), size=(n_paths, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)) % len(r)
    return r[idx.reshape(n_paths, -1)[:, :n_trades]]


def resample_conditional(r, regimes, regime_path, n_paths, rng):
    """G2: position k draws a trade only from the pool of trades whose entry regime equals regime_path[k]."""
    r, regimes = np.asarray(r, dtype=float), np.asarray(regimes)
    out = np.empty((n_paths, len(regime_path)))
    for g in np.unique(regime_path):
        pool = r[regimes == g]
        if len(pool) == 0:
            raise ValueError(f"no trades in regime {g!r}")
        cols = np.flatnonzero(np.asarray(regime_path) == g)
        out[:, cols] = pool[rng.integers(0, len(pool), size=(n_paths, len(cols)))]
    return out


def equity_paths(r_paths, risk):
    growth = 1.0 + risk * r_paths
    if (growth <= 0).any():
        growth = np.clip(growth, 0.0, None)  # a loss beyond 1/risk R wipes the account; equity stays at 0
    return np.cumprod(growth, axis=1)


def max_drawdown(equity):
    """Per-path maximum drawdown as a positive fraction; the start equity 1.0 counts as a peak."""
    peak = np.maximum.accumulate(np.concatenate([np.ones((len(equity), 1)), equity], axis=1), axis=1)[:, 1:]
    return (1.0 - equity / peak).max(axis=1)


def longest_loss_run(r_paths):
    out = np.zeros(len(r_paths), dtype=int)
    run = np.zeros(len(r_paths), dtype=int)
    for col in (r_paths < 0).T:
        run = np.where(col, run + 1, 0)
        out = np.maximum(out, run)
    return out


def summarize(r_paths, risk, ruin_dd=0.5):
    eq = equity_paths(r_paths, risk)
    final = eq[:, -1] - 1.0
    dd = max_drawdown(eq)
    q = lambda x, p: float(np.quantile(x, p))
    return {
        "n_paths": int(r_paths.shape[0]), "n_trades": int(r_paths.shape[1]), "risk_per_trade": risk,
        "mean_r": float(r_paths.mean()),
        "final_return_p05": q(final, 0.05), "final_return_p50": q(final, 0.50), "final_return_p95": q(final, 0.95),
        "p_final_loss": float((final < 0).mean()),
        "max_dd_p50": q(dd, 0.50), "max_dd_p95": q(dd, 0.95), "max_dd_p99": q(dd, 0.99),
        f"p_dd_ge_{ruin_dd:g}": float((dd >= ruin_dd).mean()),
        "loss_run_p50": q(longest_loss_run(r_paths), 0.50), "loss_run_p95": q(longest_loss_run(r_paths), 0.95),
        "es5_trade_r": float(np.sort(r_paths.ravel())[: max(1, int(0.05 * r_paths.size))].mean()),
    }


def stressed_r(gross_r, net_r, cost_mult):
    """Scale the per-trade cost (gross - net, in R) by cost_mult; 1.0 returns net_r unchanged."""
    gross_r, net_r = np.asarray(gross_r, float), np.asarray(net_r, float)
    return gross_r - cost_mult * (gross_r - net_r)


def entry_regimes(decision_times, close, vol_window=20, mom_window=130):
    """Regime known at each decision time, from closes with close_time <= decision time only.

    vol: trailing `vol_window`-day realised volatility above/below its own expanding median (both use past data);
    trend: sign of the `mom_window`-day log return. Labels like 'hivol_up'. NaN regime when history is too short."""
    ret = np.log(close).diff()
    vol = ret.rolling(vol_window, min_periods=vol_window).std()
    hi = vol > vol.expanding(min_periods=250).median()
    trend = np.log(close).diff(mom_window) > 0
    ok = vol.notna() & vol.expanding(min_periods=250).median().notna() & np.log(close).diff(mom_window).notna()
    lab = pd.Series(np.where(hi, "hivol", "lovol"), index=close.index) + "_" + np.where(trend, "up", "down")
    lab = lab.where(ok)
    pos = close.index.searchsorted(pd.DatetimeIndex(decision_times), side="right") - 1
    out = np.where(pos >= 0, lab.to_numpy()[np.clip(pos, 0, None)], None)
    return pd.Series(out, index=pd.DatetimeIndex(decision_times), dtype=object)
