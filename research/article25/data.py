"""Article 25 data (design.md, Data): 1m last / mark klines and 5-minute open interest from Binance Vision.

Run once:  python -m research.article25.data
Raw zips stay unchanged under data/raw/binance_vision (SHA256 checked by lab.data.binance.download_raw);
processed parquet: BTCUSDT_last_1m, BTCUSDT_mark_1m, BTCUSDT_oi_5m. Nothing after LAST_DAY is kept.
"""
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from lab.data import binance
from lab.data.download import RAW_VISION
from lab.data.store import save_processed

SYMBOL = "BTCUSDT"
FIRST_MONTH, LAST_MONTH = "2021-08", "2026-11"
LAST_DAY = pd.Timestamp("2026-11-30", tz="UTC")
END = LAST_DAY + pd.Timedelta("1D")                       # exclusive: data after 2026-11-30 is never kept


def months():
    return [p.strftime("%Y-%m") for p in pd.period_range(FIRST_MONTH, LAST_MONTH, freq="M")]


def metrics_url(day):
    return f"{binance.VISION}/daily/metrics/{SYMBOL}/{SYMBOL}-metrics-{day}.zip"


def parse_metrics(path):
    """metrics zip -> sum_open_interest indexed by create_time (UTC; the file's text time is UTC)."""
    df = binance._read_zip_csv(path, "create_time")
    out = pd.DataFrame({"open_interest": df["sum_open_interest"].astype("float64").to_numpy()})
    out.index = pd.DatetimeIndex(pd.to_datetime(df["create_time"], utc=True), name="create_time")
    return out


def _fetch_all(urls, workers=4):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda u: (u, binance.download_raw(u, RAW_VISION)), urls))


def _frame(parts):
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="first")]
    return df[df.index < END]


def main():
    missing = []
    for kind, name, has_volume in (("klines", "BTCUSDT_last_1m", True), ("markPriceKlines", "BTCUSDT_mark_1m", False)):
        got = _fetch_all([binance.vision_url(kind, SYMBOL, "1m", m) for m in months()])
        missing += [u for u, p in got if p is None]
        df = _frame([binance.parse_klines(p, has_volume) for _, p in got if p is not None])
        save_processed(df, name)
        print(name, len(df), df.index[0], df.index[-1], flush=True)
    days = pd.date_range(f"{FIRST_MONTH}-01", LAST_DAY.tz_localize(None), freq="D").strftime("%Y-%m-%d")
    got = _fetch_all([metrics_url(d) for d in days])
    missing += [u for u, p in got if p is None]
    oi = _frame([parse_metrics(p) for _, p in got if p is not None])
    save_processed(oi, "BTCUSDT_oi_5m")
    print("BTCUSDT_oi_5m", len(oi), oi.index[0], oi.index[-1], flush=True)
    print("files not on the server:", len(missing), *missing[:20], sep="\n")


if __name__ == "__main__":
    main()
