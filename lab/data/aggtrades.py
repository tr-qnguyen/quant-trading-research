"""Footprint and large-trade features per M15 bar from Binance aggTrades (research/legacy/orderflow/article6/design.md).

Raw zips are kept under data/raw (checksum-verified, never modified); one feature file per symbol and month goes to
data/processed/aggflow/. Run: python -m lab.data.aggtrades --symbol BTCUSDT
"""
import argparse
import io
import zipfile

import numpy as np
import pandas as pd

from lab.data import binance
from lab.data.download import RAW_VISION
from lab.data.store import PROCESSED

OUT_DIR = PROCESSED / "aggflow"
BAR_MS = 15 * 60 * 1000
CFG = {"row_bps": 2.0,          # footprint row height: 2 bps of price (log-spaced, same meaning at any price)
       "imb_ratio": 3.0,        # diagonal imbalance: buy at row i ≥ 3 × sell at row i − 1 (mirror for sells)
       "stack_rows": 3,         # stacked imbalance = at least 3 consecutive imbalanced rows
       "big_q": 0.999}          # large trade ("bubble"): size ≥ previous month's 99.9th percentile
COLS = ["agg_trade_id", "price", "quantity", "first_trade_id", "last_trade_id", "transact_time", "is_buyer_maker"]


def url(symbol, period):
    freq = "monthly" if len(period) == 7 else "daily"
    return f"{binance.VISION}/{freq}/aggTrades/{symbol}/{symbol}-aggTrades-{period}.zip"


def periods(start="2021-01", end_month="2025-11", extra_days=("2025-12-01", "2025-12-02")):
    """Complete months up to the last month before the holdout cutoff, then the days before the cutoff."""
    return [p.strftime("%Y-%m") for p in pd.period_range(start, end_month, freq="M")] + list(extra_days)


def read_trades(path, chunksize=5_000_000):
    """Yield chunks with price, quantity, time_ms, is_buyer_maker. Old files have no header row."""
    with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as f:
        head = f.peek(64)[:20]
        has_header = head.lstrip().startswith(b"agg")
        for c in pd.read_csv(io.TextIOWrapper(f), header=0 if has_header else None, names=COLS,
                             usecols=["price", "quantity", "transact_time", "is_buyer_maker"], chunksize=chunksize,
                             dtype={"price": "float64", "quantity": "float64", "transact_time": "int64"}):
            t = c.transact_time.to_numpy()
            maker = c.is_buyer_maker
            if maker.dtype != bool:
                maker = maker.astype(str).str.lower().eq("true")
            yield pd.DataFrame({"price": c.price.to_numpy(), "qty": c.quantity.to_numpy(),
                                "t": np.where(t > 10**14, t // 1000, t), "buy": ~maker.to_numpy()})


def imbalanced_rows(fp, ratio, side):
    """Rows of fp (one per bar and level, with buy, sell) that are diagonal imbalances on `side`."""
    fp = fp.sort_values(["bar", "level"]).reset_index(drop=True)
    g = fp.groupby("bar")["level"]
    vol = fp.set_index(["bar", "level"])
    if side == 1:   # ask (buy) at row i against bid (sell) one row below
        other = vol.sell.reindex(pd.MultiIndex.from_arrays([fp.bar, fp.level - 1]))
        mine, inside = fp.buy.to_numpy(), (fp.level > g.transform("min")).to_numpy()
    else:           # bid (sell) at row i against ask (buy) one row above
        other = vol.buy.reindex(pd.MultiIndex.from_arrays([fp.bar, fp.level + 1]))
        mine, inside = fp.sell.to_numpy(), (fp.level < g.transform("max")).to_numpy()
    other = np.nan_to_num(other.to_numpy())
    mean_row = (fp.buy + fp.sell).groupby(fp.bar).transform("mean").to_numpy()
    # a row with almost no volume is noise, so the imbalanced side must also beat the bar's average row
    return fp[inside & (mine >= ratio * other) & (mine >= mean_row)]


def stacked(fp, ratio, rows, side):
    """Per bar the [min, max] level of the stacked-imbalance run nearest the bar's extreme
    (buy side: the lowest run = support; sell side: the highest run = resistance)."""
    f = imbalanced_rows(fp, ratio, side)
    run = ((f.level.diff() != 1) | (f.bar.diff() != 0)).cumsum()
    runs = f.groupby([f.bar, run])["level"].agg(["min", "max", "size"]).reset_index(level=0)
    runs = runs[runs["size"] >= rows].sort_values("min", ascending=side == 1)
    return runs.drop_duplicates("bar").set_index("bar")[["min", "max"]]


def footprint(path, step, threshold=None):
    """One raw file -> (fp: bar, level, buy, sell volume; per-chunk large-trade sums; trade sizes)."""
    parts, big, qtys = [], [], []
    for c in read_trades(path):
        c["bar"] = c.t // BAR_MS
        c["level"] = np.floor(np.log(c.price) / step).astype("int64")
        c["b"] = np.where(c.buy, c.qty, 0.0)
        c["s"] = np.where(c.buy, 0.0, c.qty)
        parts.append(c.groupby(["bar", "level"])[["b", "s"]].sum())
        if threshold is not None:
            k = c[c.qty >= threshold]
            big.append(k.groupby("bar")[["b", "s"]].sum())
        qtys.append(c.qty.to_numpy())
    fp = pd.concat(parts).groupby(level=[0, 1]).sum().rename(columns={"b": "buy", "s": "sell"}).reset_index()
    return fp, big, qtys


def imbalance_counts(path, ratio, cfg=CFG):
    """Per bar: number of buy-side and sell-side diagonal imbalance rows at `ratio` (article 7: 4.0 = 400%)."""
    fp, _, _ = footprint(path, np.log1p(cfg["row_bps"] / 1e4))
    out = pd.DataFrame(index=pd.Index(np.sort(fp.bar.unique()), name="bar"))
    for side, name in ((1, "imb_buy_rows"), (-1, "imb_sell_rows")):
        out[name] = imbalanced_rows(fp, ratio, side).groupby("bar").size().reindex(out.index).fillna(0).astype(int)
    out.index = pd.to_datetime(out.index * BAR_MS, unit="ms", utc=True).rename("open_time")
    return out


def build_imbalance(symbol, ratio=4.0):
    """Resumable, from the raw files already on disk (no download)."""
    out_dir = PROCESSED / f"aggimb_{int(ratio * 100)}"
    out_dir.mkdir(parents=True, exist_ok=True)
    for p in periods():
        dest = out_dir / f"{symbol}_{p}.parquet"
        if not dest.exists():
            path = binance.download_raw(url(symbol, p), RAW_VISION)
            imbalance_counts(path, ratio).to_parquet(dest)
            print(symbol, p, "imbalance rows done", flush=True)


def month_features(path, threshold, cfg=CFG):
    """Per-bar features of one raw aggTrades file. threshold: large-trade size (None -> no bubbles this month).
    Returns (features DataFrame indexed by bar open time, this file's large-trade quantile for the next month)."""
    step = np.log1p(cfg["row_bps"] / 1e4)
    fp, big, qtys = footprint(path, step, threshold)
    bars = fp.groupby("bar")[["buy", "sell"]].sum()
    out = pd.DataFrame({"volume": bars.buy + bars.sell, "taker_buy_volume": bars.buy})
    if big:
        bb = pd.concat(big).groupby(level=0).sum()
        out["big_buy"] = bb.b.reindex(out.index).fillna(0.0)
        out["big_sell"] = bb.s.reindex(out.index).fillna(0.0)
    else:
        out["big_buy"] = out["big_sell"] = np.nan
    for side, name in ((1, "stack_buy"), (-1, "stack_sell")):
        s = stacked(fp, cfg["imb_ratio"], cfg["stack_rows"], side)
        out[f"{name}_low"] = np.exp(s["min"].reindex(out.index) * step)
        out[f"{name}_high"] = np.exp((s["max"].reindex(out.index) + 1) * step)
    out.index = pd.to_datetime(out.index * BAR_MS, unit="ms", utc=True).rename("open_time")
    return out, float(np.quantile(np.concatenate(qtys), cfg["big_q"]))


def build(symbol, cfg=CFG):
    """Process every period in order (resumable: finished periods are re-read, not recomputed)."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    threshold = None
    for p in periods():
        dest = OUT_DIR / f"{symbol}_{p}.parquet"
        if dest.exists():
            q = pd.read_parquet(dest, columns=["file_big_q"]).file_big_q.iloc[0]
        else:
            path = binance.download_raw(url(symbol, p), RAW_VISION)
            if path is None:
                raise RuntimeError(f"{symbol} {p}: aggTrades file not on data.binance.vision")
            feats, q = month_features(path, threshold, cfg)
            feats.assign(big_threshold=threshold, file_big_q=q).to_parquet(dest)
            print(symbol, p, len(feats), "bars, big threshold used:", threshold, flush=True)
        if len(p) == 7:     # daily files are too short to set next month's threshold
            threshold = q


def load_aggflow(symbol):
    """All monthly feature files of a symbol, holdout dropped like store.load()."""
    from lab.data.store import holdout_start
    df = pd.concat([pd.read_parquet(f) for f in sorted(OUT_DIR.glob(f"{symbol}_*.parquet"))]).sort_index()
    return df[df.index < holdout_start()]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", required=True)
    ap.add_argument("--imbalance", type=float, help="only count imbalance rows at this ratio (article 7)")
    a = ap.parse_args()
    build_imbalance(a.symbol, a.imbalance) if a.imbalance else build(a.symbol)
