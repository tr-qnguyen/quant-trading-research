"""Daily price series of the four target assets (BTC, NQ, ES, GOLD), one loader per instrument.

Every loader returns a DataFrame indexed by a UTC `close_time` with float columns `close` and `ret`
(log return close-to-close). `ret` is NaN wherever it must not be used: first row, a missing close,
or a futures roll day. The loaders never fill a missing price. Instruments with data before the
holdout cutoff (research/holdout.md) are cut there by default (`cut=True`).

Instrument identity matters: a result on ^NDX (cash index) is not a result on NQ futures, and a result
on GLD / GC=F is not a result on XAUUSDT. `INSTRUMENTS` lists what each loader really is.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.qqq import parse_yahoo
from lab.data.store import holdout_start, load

ROOT = Path(__file__).resolve().parents[2]
YAHOO = ROOT / "data" / "raw" / "yahoo" / "agent1_20261209"
BINANCE = ROOT / "data" / "raw" / "binance_api" / "agent1_20261209"
NY = "America/New_York"

INSTRUMENTS = {
    "BTC": "BTCUSDT USD-M perpetual, Binance, last price, UTC day (processed archive data)",
    "NQ_FUT": "NQ=F Yahoo front-month continuous CME E-mini Nasdaq-100 futures, not back-adjusted",
    "NQ_CASH": "^NDX Nasdaq-100 cash index (Yahoo), NOT a futures price",
    "ES_FUT": "ES=F Yahoo front-month continuous CME E-mini S&P 500 futures, not back-adjusted",
    "ES_CASH": "^GSPC S&P 500 cash index (Yahoo), NOT a futures price",
    "GOLD_PERP": "XAUUSDT USD-M perpetual, Binance (TRADIFI_PERPETUAL), UTC day, listed 2025-12-11",
    "GOLD_FUT": "GC=F Yahoo front-month continuous COMEX gold futures, roll NOT modelled",
    "GOLD_ETF": "GLD SPDR Gold Shares ETF (Yahoo, dividend/split adjusted close), NYSE session",
    "QQQ_PERP": "QQQUSDT USD-M perpetual, Binance (TRADIFI_PERPETUAL, 24/7), last price, UTC day, listed 2026-04-06; "
                "NOT the QQQ ETF and NOT NQ futures",
}
QQQ_RAW = ROOT / "data" / "raw" / "binance_api" / "qqqusdt_20261209"
QQQ_FETCH = ("2026-04-01", "2026-12-09")  # end = fetch day 00:00 UTC, so every returned bar was closed when fetched


def _frame(close):
    close = close.astype("float64").rename("close")
    ret = np.log(close).diff()
    return pd.DataFrame({"close": close, "ret": ret})


def _cut(df, cut):
    return df[df.index <= holdout_start()] if cut else df  # a bar closing exactly at the cutoff is pre-holdout


def btc_perp(cut=True):
    bars = load("BTCUSDT_last_1d", include_holdout=not cut)
    close = bars["close"].copy()
    close.index = (bars.index + pd.Timedelta(days=1)).rename("close_time")  # open_time + 1 day = UTC close
    return _cut(_frame(close), cut)


def cash_index(name, cut=True):
    """name: 'NDX' or 'SPX' (processed Yahoo data, close at 16:00 New York)."""
    return _cut(_frame(load(f"{name}_1d", include_holdout=not cut)["close"]), cut)


def third_friday(year, month):
    first = date(year, month, 1)
    return first + timedelta(days=(4 - first.weekday()) % 7 + 14)


def quarterly_expiries(first_year, last_year):
    return [third_friday(y, m) for y in range(first_year, last_year + 1) for m in (3, 6, 9, 12)]


def roll_flags(session_dates):
    """True for the expiry session of each quarterly contract and for the next session after it.

    The expiry session is the last session on or before the third Friday (a holiday Friday such as Good Friday
    2008-03-21 moves expiry to the Thursday).

    Yahoo NQ=F / ES=F switch to the next contract on the expiry Friday or the next business day
    (research/notes/data_source_matrix_20261209.md section 3.2), so the return on both sessions mixes two
    contracts and is excluded. shortcut: third-Friday rule; a holiday-shifted expiry (e.g. 2026-06-18)
    is approximated, upgrade with the CME last-trade calendar when past expiries are available."""
    dates = np.array(session_dates)
    on_expiry = np.zeros(len(dates), dtype=bool)
    for expiry in quarterly_expiries(min(dates).year, max(dates).year):
        i = np.searchsorted(dates, expiry, side="right") - 1
        if i >= 0 and (expiry - dates[i]).days <= 3:
            on_expiry[i] = True
    after_expiry = np.r_[False, on_expiry[:-1]]
    return on_expiry | after_expiry


MISMATCH_LIMIT = 0.03   # futures vs cash daily log-return gap beyond any plausible 1-hour basis move
STALE_CASH_MOVE = 0.005  # futures close unchanged while the cash index moved this much = stale price
CASH_REFERENCE = {"NQ=F": "NDX", "ES=F": "SPX"}


def reference_flags(fut_ret, cash_ret):
    """True where a futures daily return is not credible against the cash index of the same session date.

    Quality check only: the cash index never replaces a futures price. Both inputs are indexed by session date."""
    cash = cash_ret.reindex(fut_ret.index)
    mismatch = (fut_ret - cash).abs() > MISMATCH_LIMIT
    stale = (fut_ret == 0) & (cash.abs() > STALE_CASH_MOVE)
    after_stale = stale.shift(1, fill_value=False)   # next return starts from the stale close: spans two sessions
    return (mismatch | stale | after_stale).to_numpy()


def yahoo_raw(symbol):
    return json.loads((YAHOO / f"{symbol}_since1999_1d.json").read_bytes())


def _closed_at_download(df, symbol):
    """Drop bars whose close_time is after the raw file's modification time (still open when downloaded).
    shortcut: file mtime stands in for the fetch time (not stored in the raw file), so copying the file without
    preserving mtime changes the result; upgrade by recording the fetch time next to the raw file."""
    fetched = pd.Timestamp((YAHOO / f"{symbol}_since1999_1d.json").stat().st_mtime, unit="s", tz="UTC")
    return df[df.index <= fetched]


def futures_daily(symbol, cut=True):
    """symbol: 'NQ=F', 'ES=F' or 'GC=F'. Rows with a missing close are dropped and counted in `attrs`.

    Session date = New York calendar date of the Yahoo stamp; close_time set to 17:00 New York (end of the
    CME session), not Yahoo's stamp. Quarterly roll days are NaN in `ret` for NQ=F / ES=F only."""
    prices, _, _ = parse_yahoo(yahoo_raw(symbol))
    session = prices.index.tz_convert(NY).date
    close = pd.Series(prices["close"].to_numpy(), index=pd.DatetimeIndex(
        [pd.Timestamp(d).tz_localize(NY) + pd.Timedelta(hours=17) for d in session]).tz_convert("UTC"))
    close.index.name = "close_time"
    close = _closed_at_download(close, symbol)
    missing = int(close.isna().sum())
    keep = close.notna().to_numpy()
    after_gap = np.r_[False, ~keep[:-1]][keep]  # return would span two sessions
    close = close[keep]
    session = close.index.tz_convert(NY).date
    df = _frame(close)
    df.loc[after_gap, "ret"] = np.nan
    if symbol in ("NQ=F", "ES=F"):
        rolls = roll_flags(session)
        df.loc[rolls, "ret"] = np.nan
        df.attrs["roll_sessions_excluded"] = int(rolls.sum())
        cash = cash_index(CASH_REFERENCE[symbol], cut=False)
        cash_by_date = pd.Series(cash["ret"].to_numpy(), index=cash.index.tz_convert(NY).date)
        bad = reference_flags(pd.Series(df["ret"].to_numpy(), index=session), cash_by_date) & df["ret"].notna().to_numpy()
        df.loc[bad, "ret"] = np.nan
        df.attrs["reference_mismatch_excluded"] = int(bad.sum())
    df.attrs["missing_close_rows_dropped"] = missing
    return _cut(df, cut)


def gold_etf(cut=True):
    prices, _, _ = parse_yahoo(yahoo_raw("GLD"))
    return _cut(_closed_at_download(_frame(prices["close_adj"].dropna()), "GLD"), cut)


def xauusdt_perp():
    """All available history (it starts after the holdout cutoff, so no cut applies). First day is partial.

    The raw file has no fetch time, so its modification time stands in: a bar whose close time (field 6) is
    after it was still open when downloaded and is dropped."""
    path = BINANCE / "fapi_v1_klines_XAUUSDT_1d_from2019.json"
    fetched_ms = path.stat().st_mtime * 1000
    rows = [r for r in json.loads(path.read_bytes()) if r[6] < fetched_ms]
    close_time = pd.to_datetime([r[0] for r in rows], unit="ms", utc=True) + pd.Timedelta(days=1)
    close = pd.Series([float(r[4]) for r in rows], index=close_time.rename("close_time"))
    df = _frame(close)
    df.attrs["after_holdout_cutoff"] = True  # every XAUUSDT bar is after the cutoff: not clean holdout-free data
    return df


def qqqusdt_perp(price="last"):
    """All history from the cached raw API pages (fetched 2026-12-09). The first day (2026-04-06) starts at 13:00 UTC
    and is partial, so its return is dropped. Every bar is after the holdout cutoff."""
    from lab.data.binance import fetch_klines_api
    bars = fetch_klines_api("QQQUSDT", "1d", *QQQ_FETCH, price, QQQ_RAW)
    close = bars["close"].copy()
    close.index = (bars.index + pd.Timedelta(days=1)).rename("close_time")
    df = _frame(close)
    df = df[df.index > pd.Timestamp("2026-04-07", tz="UTC")]  # drop the partial listing day
    df.iloc[0, df.columns.get_loc("ret")] = np.nan
    df.attrs["after_holdout_cutoff"] = True
    return df


def qqqusdt_funding():
    from lab.data.binance import fetch_funding_api
    return fetch_funding_api("QQQUSDT", *QQQ_FETCH, QQQ_RAW)


LOADERS = {
    "QQQ_PERP": lambda cut=True: qqqusdt_perp(),
    "BTC": btc_perp,
    "NQ_FUT": lambda cut=True: futures_daily("NQ=F", cut),
    "NQ_CASH": lambda cut=True: cash_index("NDX", cut),
    "ES_FUT": lambda cut=True: futures_daily("ES=F", cut),
    "ES_CASH": lambda cut=True: cash_index("SPX", cut),
    "GOLD_PERP": lambda cut=True: xauusdt_perp(),
    "GOLD_FUT": lambda cut=True: futures_daily("GC=F", cut),
    "GOLD_ETF": gold_etf,
}
