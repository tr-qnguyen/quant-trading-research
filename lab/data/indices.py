"""Daily index and FX data (research/article12/design.md).

Nasdaq-100 (^NDX) and S&P 500 (^GSPC) are what the XM cash CFDs US100Cash / US500Cash track. Financing of a CFD is
estimated from the 13-week T-bill yield (^IRX); dividends a CFD holder receives / pays are taken from the ETFs that
track each index (QQQ, SPY). EUR/USD spot from Yahoo; euro rate = ECB deposit facility rate (changes only, carried
forward). Raw files go to data/raw/yahoo/ and data/raw/ecb/ (never overwritten).
Run: python -m lab.data.indices
"""
import io
from pathlib import Path

import pandas as pd

from lab.data import qqq
from lab.data.binance import _get
from lab.data.download import RAW_YAHOO
from lab.data.store import save_processed

TICKERS = {"NDX": "%5ENDX", "SPX": "%5EGSPC", "IRX": "%5EIRX", "QQQ": "QQQ", "SPY": "SPY", "EURUSD": "EURUSD%3DX"}
ECB_URL = ("https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.DFR.LEV"
           "?format=csvdata&startPeriod=1999-01-01")
RAW_ECB = RAW_YAHOO.parent / "ecb"


def ecb_deposit_rate(raw_csv):
    """ECB CSV (one row per rate change) -> Series of the annual rate (fraction) indexed by change date (UTC)."""
    df = pd.read_csv(io.BytesIO(raw_csv), usecols=["TIME_PERIOD", "OBS_VALUE"])
    return pd.Series(df.OBS_VALUE.to_numpy() / 100, index=pd.to_datetime(df.TIME_PERIOD).dt.tz_localize("UTC"),
                     name="eur_rate").sort_index()
ETF_OF = {"NDX": "QQQ", "SPX": "SPY"}


def build(day=None):
    now = pd.Timestamp.now(tz="UTC")
    day = day or now.strftime("%Y-%m-%d")
    parsed = {}
    for name, t in TICKERS.items():
        raw = qqq.fetch_raw(qqq.YAHOO.format(ticker=t, end=int(now.timestamp())), RAW_YAHOO / f"{name}_chart_{day}.json")
        parsed[name] = qqq.parse_yahoo(raw)
    rate = parsed["IRX"][0].close / 100                     # annual yield, fraction
    for idx, etf in ETF_OF.items():
        px = parsed[idx][0][["open", "high", "low", "close"]].dropna()
        e, divs, _ = parsed[etf]
        prev_close = e.close_raw.shift(1).reindex(divs.index)
        px["div_yield"] = (divs / prev_close).reindex(px.index).fillna(0.0)   # on the ETF ex-date
        px["rate"] = rate.reindex(px.index).ffill().shift(1)                  # yield known at the previous close
        save_processed(px, f"{idx}_1d")
        print(idx, len(px), flush=True)
    path = RAW_ECB / f"DFR_{day}.csv"
    if not path.exists():
        data = _get(ECB_URL)
        if not data:
            raise RuntimeError("ECB download failed")
        RAW_ECB.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    eur = ecb_deposit_rate(path.read_bytes())
    fx = parsed["EURUSD"][0][["open", "high", "low", "close"]].dropna()
    fx = fx[(fx.high >= fx.low) & (fx.high > 0)]
    fx["usd_rate"] = rate.reindex(fx.index).ffill().shift(1)
    fx["eur_rate"] = eur.reindex(fx.index.union(eur.index)).ffill().reindex(fx.index).shift(1)
    save_processed(fx, "EURUSD_1d")
    print("EURUSD", len(fx), flush=True)


if __name__ == "__main__":
    build()
