"""Validation of the order-flow inputs and features on recorded BTCUSDT data: python -m research.orderflow.validate_features

Data validation only (exploratory): checks that trades, book and features are correct and consistent. It computes no
strategy result and no forward return, and no SRL2 parameter is set from it (strategy_SRL2_v0.md section 9). Days:
those with both raw L2 and a published Binance Vision aggTrades file.

Checks per day:
1. aggTrades vs Binance 15m klines: traded volume and taker-buy volume per bar must match (completeness of the trade file
   and of the aggressor classification).
2. Trades vs rebuilt book (time join): the first-touch price of each aggressive order (aggTrades with the same exchange
   time and side; a sell's highest price, a buy's lowest) must equal the best bid / ask of the book state received just
   before it. Later aggTrades of the same order walk the book and are not compared. The join is repeated with the trade
   times shifted by -1 s ... +1 s: the match rate must peak at 0 if the lag correction is right.
3. OFI vs mid change over the same 10 s (contemporaneous, Cont-Kukanov-Stoikov): positive slope expected if OFI's sign
   convention and the book are right. Not a prediction.
4. Feature distributions (spread, depth imbalance, OFI, delta).
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lab.data import aggtrades, binance, l2_book as lb  # noqa: E402
from lab.data.download import RAW_VISION  # noqa: E402
from lab.signals import orderflow_l2 as of  # noqa: E402

SYMBOL = "BTCUSDT"
OUT = Path(__file__).resolve().parent / "feature_validation_20261215.md"
KLINE_RAW = ROOT / "data" / "raw" / "binance_api" / "validation_20261215"
TICK = 0.1


def trades_of(day):
    path = RAW_VISION / "futures" / "um" / "daily" / "aggTrades" / SYMBOL / f"{SYMBOL}-aggTrades-{day}.zip"
    if not path.exists():
        return None
    t = pd.concat(aggtrades.read_trades(path))
    return pd.DataFrame({"transact_time": t.t.to_numpy(), "quantity": t.qty.to_numpy(),
                         "is_buyer_maker": ~t.buy.to_numpy(), "price": t.price.to_numpy()})


def day_check(day):
    trades = trades_of(day)
    if trades is None:
        return {"day": day, "skipped": "no aggTrades file"}
    start = pd.Timestamp(day, tz="UTC")
    rows, quotes = [], []

    def on_state(ms, bids, asks):
        bb, ba = max(bids), min(asks)
        quotes.append((ms, bb, ba))
        if not rows or ms // 1000 != rows[-1]["second"]:
            rows.append({"second": ms // 1000, **lb.top_of_book(bids, asks)})

    w = lb.replay_window(SYMBOL, start.value // 10**6, (start + pd.Timedelta("1D")).value // 10**6, on_state=on_state)
    book = pd.DataFrame(rows)
    out = {"day": day, "book_seconds": len(book), "trades": len(trades)}
    # 1. trades vs klines
    k = binance.fetch_klines_api(SYMBOL, "15m", start, start + pd.Timedelta("1D"), "last", KLINE_RAW)
    t = trades.assign(bar=pd.to_datetime(trades.transact_time // 900_000 * 900_000, unit="ms", utc=True),
                      buy_q=np.where(trades.is_buyer_maker, 0.0, trades.quantity))
    agg = t.groupby("bar").agg(agg_volume=("quantity", "sum"), agg_buy=("buy_q", "sum"))
    j = k[["volume", "taker_buy_volume"]].join(agg, how="outer")
    out["bars"] = len(j)
    out["bars_missing"] = int(j.isna().any(axis=1).sum())
    out["max_vol_diff"] = float((j.agg_volume - j.volume).abs().max())
    out["max_buy_diff"] = float((j.agg_buy - j.taker_buy_volume).abs().max())
    if not len(book):
        return out
    book.index = pd.to_datetime(book.pop("second"), unit="s", utc=True)
    lag = np.array(w["lag_ms"])
    lm = w["lag_by_minute"]
    out["lag_p50"], out["lag_p99"] = float(np.median(lag)), float(np.percentile(lag, 99))
    out["lag_drift_ms"] = float(lm.p50.max() - lm.p50.min())
    flow = of.trade_flow_1s(trades, lm.p99)
    # 2. first touch of each aggressive order vs the book state just before it (median lag of the minute)
    touch = trades.groupby(["transact_time", "is_buyer_maker"]).price.agg(["max", "min"]).reset_index()
    touch["price"] = np.where(touch.is_buyer_maker, touch["max"], touch["min"])
    base = touch.transact_time.to_numpy() + of.local_lag(touch.transact_time.to_numpy(), lm.p50)
    qt = pd.DataFrame(quotes, columns=["ms", "bid", "ask"]).astype({"ms": "int64"})
    for off in (-1000, -300, 0, 300, 1000):
        t2 = touch.assign(local=(base + off).astype("int64")).sort_values("local")
        m = pd.merge_asof(t2, qt, left_on="local", right_on="ms", direction="backward").dropna(subset=["bid"])
        m = m[m.local - m.ms < 1000]                           # a book state at most 1 s old (book valid there)
        hit = np.where(m.is_buyer_maker, m.price == m.bid, m.price == m.ask)
        out[f"touch_match_{off:+d}ms"] = float(hit.mean()) if len(m) else np.nan
        if off == 0:
            out["orders_compared"] = len(m)
            near = np.where(m.is_buyer_maker, (m.price - m.bid).abs(), (m.price - m.ask).abs()) <= TICK + 1e-9
            out["touch_within_1tick"] = float(near.mean()) if len(m) else np.nan
    # 3. OFI vs mid change over the same non-overlapping 10 s windows
    o10 = of.rolling_sum(of.ofi(book), 10)
    dmid = (book.mid / book.mid.shift(10) - 1) * 1e4
    dmid = dmid.where(of._contiguous(book.index, 10))
    sel = (((book.index - pd.Timestamp(0, tz="UTC")) // pd.Timedelta("1s")) % 10 == 0)
    x = (o10 / ((book.best_bid_qty + book.best_ask_qty) / 2).rolling(600, min_periods=1).mean())[sel]
    y = dmid[sel]
    m = x.notna() & y.notna()
    if m.sum() > 30:
        b, a = np.polyfit(x[m], y[m], 1)
        out.update(ofi_windows=int(m.sum()), ofi_slope=float(b), ofi_r2=float(np.corrcoef(x[m], y[m])[0, 1] ** 2),
                   ofi_sign_agree=float((np.sign(x[m]) == np.sign(y[m]))[(x[m] != 0) & (y[m] != 0)].mean()))
    # 4. distributions
    sp, im = of.spread_bp(book), of.depth_imbalance(book)
    out.update(spread_p50=float(sp.median()), spread_p99=float(sp.quantile(0.99)), spread_min_ticks=float(
        ((book.best_ask - book.best_bid) / TICK).min()), imb_p10=float(im.quantile(0.1)), imb_p50=float(im.median()),
        imb_p90=float(im.quantile(0.9)), imb_ge0=float((im >= 0).mean()),
        crossed=int((book.best_bid >= book.best_ask).sum()))
    return out


def main(days):
    with Pool(min(4, len(days))) as pool:
        res = pd.DataFrame(pool.map(day_check, days))
    res.to_csv(OUT.with_suffix(".csv"), index=False)
    print(res.to_string())
    return res


if __name__ == "__main__":
    main(list(pd.date_range("2026-12-07", "2026-12-14").strftime("%Y-%m-%d")))
