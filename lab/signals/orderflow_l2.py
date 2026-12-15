"""Order-flow features from the rebuilt L2 book (1-second rows) and Binance aggTrades. Definitions, formulas and limits:
research/orderflow/features.md. Shared by research and paper trading.

Three kinds of information, never substituted for one another:
- executed trades (aggTrades: price, quantity, aggressor side) -> trade_flow_1s, cvd, volume_imbalance;
- displayed resting liquidity (L2 market-by-price) -> spread_bp, depth_imbalance, ofi;
- inferred liquidity changes (L2 changes, optionally net of executed volume) -> depth_change, net_replenishment.
L2 market-by-price shows neither queue position nor order identity: nothing here detects spoofing, pulling or
absorption by a particular trader.

Time convention: one row per second s (UTC, local receive clock). A book row s is the state after the first event received
in second s. A trade with exchange time T is counted in second floor((T + lag) / 1000), with lag = (local receive -
exchange event time E) of the depth stream in the same exchange minute, its 99th percentile (l2_book.replay_window
lag_by_minute): the local clock drifted by up to 16 s against Binance in 2026-12 (research/data_quality/l2_coverage.md),
and the high percentile keeps a trade from being used before it could have been received. Every feature at s uses rows <= s only; a rolling window
that crosses a second without a valid book is NaN, never filled.
"""
import numpy as np
import pandas as pd

SEC = pd.Timedelta("1s")


def _contiguous(index, k):
    """True where the k seconds ending at each row are all present (no book gap inside the window)."""
    t = pd.Series((index - pd.Timestamp(0, tz="UTC")) // SEC, index=index)   # whole seconds, any datetime unit
    return (t - t.shift(k)) == k


def spread_bp(book):
    return (book.best_ask - book.best_bid) / book.mid * 1e4


def depth_imbalance(book):
    """(bid qty - ask qty) / (bid qty + ask qty) resting within the band around the mid (l2_book.top_of_book); in [-1, 1]."""
    return book.imbalance_band


def ofi(book):
    """Order flow imbalance at the best level (Cont, Kukanov and Stoikov 2014), between consecutive seconds:
    e = 1{Pb >= Pb'} qb - 1{Pb <= Pb'} qb' - 1{Pa <= Pa'} qa + 1{Pa >= Pa'} qa'   (' = previous second).
    Positive = net buying pressure on the displayed best quotes. NaN after a missing second. 1-second sampling misses
    changes inside the second (an approximation of the event-level OFI)."""
    pb, qb, pa, qa = book.best_bid, book.best_bid_qty, book.best_ask, book.best_ask_qty
    pb0, qb0, pa0, qa0 = pb.shift(1), qb.shift(1), pa.shift(1), qa.shift(1)
    e = ((pb >= pb0) * qb - (pb <= pb0) * qb0 - (pa <= pa0) * qa + (pa >= pa0) * qa0).astype(float)
    return e.where(_contiguous(book.index, 1))


def rolling_sum(x, k):
    """Sum over the k seconds ending at s; NaN unless all k seconds are present and non-NaN."""
    return x.rolling(k, min_periods=k).sum().where(_contiguous(x.index, k - 1))


def depth_change(book, k):
    """Change of displayed quantity within the band over k seconds, per side (BTC). Negative = depletion, positive =
    replenishment of DISPLAYED liquidity. It mixes additions, cancellations and executions, and the band moves with the mid."""
    ok = _contiguous(book.index, k)
    return pd.DataFrame({"bid": (book.bid_qty_band - book.bid_qty_band.shift(k)).where(ok),
                         "ask": (book.ask_qty_band - book.ask_qty_band.shift(k)).where(ok)})


def net_replenishment(book, flow, k):
    """Inferred: displayed change + volume executed against that side over k seconds (bid side: aggressive sells).
    Positive = more quantity added than cancelled. Assumes every aggressive trade executed inside the band; an inference,
    not an observation of individual orders."""
    d = depth_change(book, k)
    f = flow.reindex(book.index, fill_value=0.0)
    return pd.DataFrame({"bid": d.bid + f.sell_qty.rolling(k, min_periods=k).sum(),
                         "ask": d.ask + f.buy_qty.rolling(k, min_periods=k).sum()})


def local_lag(transact_time, lag_ms):
    """lag_ms: a number, or a Series indexed by exchange minute (ms // 60000); minutes without a value take the nearest
    earlier minute's lag, then the nearest later one."""
    if np.isscalar(lag_ms):
        return np.full(len(transact_time), lag_ms, dtype="int64")
    m = np.asarray(transact_time) // 60_000
    s = lag_ms.sort_index()
    s = s.reindex(np.union1d(s.index, m)).ffill().bfill()
    return np.round(s.loc[m].to_numpy()).astype("int64")


def trade_flow_1s(trades, lag_ms):
    """aggTrades (transact_time ms, quantity, is_buyer_maker) -> per second: buy_qty, sell_qty, delta, trades.
    is_buyer_maker True means the buyer's order was resting, so the SELLER was the aggressor."""
    sec = (trades.transact_time.to_numpy() + local_lag(trades.transact_time.to_numpy(), lag_ms)) // 1000
    sell = trades.is_buyer_maker.astype(str).str.lower().isin(["true", "1"]).to_numpy()
    q = trades.quantity.astype(float).to_numpy()
    df = pd.DataFrame({"second": sec, "buy_qty": np.where(sell, 0.0, q), "sell_qty": np.where(sell, q, 0.0), "trades": 1})
    g = df.groupby("second").sum()
    g.index = pd.to_datetime(g.index, unit="s", utc=True)
    return g.assign(delta=g.buy_qty - g.sell_qty)


def cvd(flow):
    """Cumulative delta from the first row given; only its changes carry information (the level depends on the start)."""
    return flow.delta.cumsum()


def volume_imbalance(flow, k):
    """Delta / traded volume over the k seconds ending at s; in [-1, 1]; NaN when nothing traded. Seconds without trades
    are real zeros (trades have no gaps the way the book does), so the window is over calendar seconds."""
    f = flow.asfreq("1s", fill_value=0.0) if len(flow) else flow
    vol = (f.buy_qty + f.sell_qty).rolling(k, min_periods=k).sum()
    return (f.delta.rolling(k, min_periods=k).sum() / vol.replace(0, np.nan))


def trailing_quantile(x, window, q):
    """q-quantile of the `window` values BEFORE s (s itself excluded): a threshold that cannot see s or later."""
    return x.shift(1).rolling(window, min_periods=window).quantile(q)


def price_response(book, flow, threshold, horizon_s):
    """OUTCOME, not a feature: seconds where |delta| >= threshold (a Series aligned to flow, e.g. trailing_quantile of
    |delta|), and sign(delta) x mid change in bps from s to s + horizon_s. Uses data after s by construction: for event
    studies only, never as an input to a decision at s. NaN when the book is missing at either end."""
    d = flow.delta
    ev = d[(d.abs() >= threshold.reindex(d.index)) & (d != 0)]
    m0 = book.mid.reindex(ev.index)
    m1 = book.mid.reindex(ev.index + horizon_s * SEC).to_numpy()
    return pd.DataFrame({"delta": ev, "response_bp": np.sign(ev.to_numpy()) * (m1 / m0.to_numpy() - 1) * 1e4},
                        index=ev.index)


def features(book, flow, k=10):
    """All decision-time features at each valid book second, from data <= s only."""
    f = flow.reindex(book.index, fill_value=0.0)
    dc = depth_change(book, k)
    return pd.DataFrame({"spread_bp": spread_bp(book), "depth_imbalance": depth_imbalance(book),
                         f"ofi_{k}s": rolling_sum(ofi(book), k), f"delta_{k}s": rolling_sum(f.delta, k),
                         f"bid_depth_change_{k}s": dc.bid, f"ask_depth_change_{k}s": dc.ask,
                         f"volume_imbalance_{k}s": volume_imbalance(flow, k).reindex(book.index)}, index=book.index)
