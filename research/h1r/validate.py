"""H1-R data readiness: validate the BTCUSDT files fetched by research.h1r.fetch (no network: API pages are re-read
from data/raw/h1r_pre2021/api by the same lab.data.binance functions, which reuse saved responses).

Checks: coverage, gaps, duplicates, order, OHLC validity, non-positive values, daily vs 15m aggregation, funding
times / intervals / duplicates, archive vs REST on the overlap, archive 2021-01..02 vs the project's existing
processed data, contract identity. Writes research/h1r/output/data_validation.json.
Run: python -m research.h1r.validate
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import binance as bn
from lab.data import quality as q
from lab.data.store import PROCESSED
from research.h1r import fetch

OUT = Path(__file__).parent / "output"
VIS = fetch.RAW / "vision" / "futures" / "um" / "monthly"
API = fetch.RAW / "api"


def vision(kind, iv=None):
    folder = VIS / kind / "BTCUSDT" / (iv or "")
    parts = [bn.parse_funding_vision(p) if kind == "fundingRate" else bn.parse_klines(p, kind == "klines")
             for p in sorted(folder.glob("*.zip"))]
    return pd.concat(parts)


def api(iv, price_type):
    return bn.fetch_klines_api("BTCUSDT", iv, fetch.API_START, fetch.API_END, price_type, API)


def issues(df):
    return {} if df is None or len(df) == 0 else df.iloc[:, 0].value_counts().to_dict()


def first_examples(df, check, n=5):
    if df is None or len(df) == 0:
        return []
    sel = df[df.iloc[:, 0] == check]
    return [str(t) for t in sel.iloc[:n, 1]]


def coverage(df):
    return {"first": str(df.index.min()), "last": str(df.index.max()), "rows": len(df)}


def candle_report(df, freq):
    iss = q.check_candles(df, freq)
    return coverage(df) | {"issues": issues(iss), "gap examples": first_examples(iss, "gap"),
                           "outlier examples": first_examples(iss, "outlier"),
                           "zero volume rows": int((df["volume"] <= 0).sum()) if "volume" in df else None}


def compare(a, b, names, tol=1e-9):
    iss = q.compare_sources(a, b, tol, names)
    common = a.index.intersection(b.index)
    cols = list(a.columns.intersection(b.columns))
    rel = {c: float(((a.loc[common, c] - b.loc[common, c]).abs() / b.loc[common, c].abs()).max()) for c in cols}
    return {"common rows": len(common), "issues": issues(iss), "max relative diff": rel,
            "examples": [str(x) for x in iss.iloc[:5].to_numpy().tolist()] if len(iss) else []}


def daily_vs_15m(d1, m15):
    g = m15.groupby(m15.index.floor("D"))
    agg = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(), "close": g.close.last()})
    if "volume" in m15:
        agg["volume"] = g.volume.sum()
    full = g.size() == 96
    out = compare(d1[agg.columns], agg[full], ("1d", "15m_agg"), tol=1e-9)
    out["days with incomplete 15m"] = int((~full).sum())
    return out


def funding_report(f):
    iss = q.check_funding(f)
    t = f.index
    offs_ms = (t - t.floor("h")).total_seconds() * 1000
    per_day = pd.Series(1, index=t.floor("D")).groupby(level=0).size()
    days = pd.date_range(t.min().floor("D"), t.max().floor("D"), freq="D")
    return coverage(f) | {"issues": issues(iss), "irregular examples": first_examples(iss, "irregular_interval", 10),
                          "hours of day": sorted({int(h) for h in t.hour}),
                          "ms after the hour: max": float(offs_ms.max()), "events per day": per_day.value_counts().to_dict(),
                          "days with no event": [str(x.date()) for x in days.difference(per_day.index)][:20],
                          "rate min / max": [float(f.rate.min()), float(f.rate.max())]}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rep = {}
    v = {"last_1d": vision("klines", "1d"), "last_15m": vision("klines", "15m"),
         "mark_1d": vision("markPriceKlines", "1d"), "mark_15m": vision("markPriceKlines", "15m"),
         "funding": vision("fundingRate")}
    a = {"last_1d": api("1d", "last"), "last_15m": api("15m", "last"), "mark_1d": api("1d", "mark"),
         "mark_15m": api("15m", "mark")}
    a["funding"] = bn.fetch_funding_api("BTCUSDT", fetch.API_START, fetch.API_END, API)
    freq = {"last_1d": "1D", "last_15m": "15min", "mark_1d": "1D", "mark_15m": "15min"}
    for src, data in (("vision", v), ("api", a)):
        for k, df in data.items():
            rep[f"{src} {k}"] = funding_report(df) if k == "funding" else candle_report(df, freq[k])
    for k in freq:
        rep[f"vision vs api {k}"] = compare(v[k], a[k], ("vision", "api"))
    rep["vision vs api funding rate"] = compare(v["funding"][["rate"]], a["funding"][["rate"]], ("vision", "api"))
    vf, af = v["funding"].index, a["funding"].index
    rep["funding timestamps vision vs api"] = {"vision only": len(vf.difference(af)), "api only": len(af.difference(vf)),
                                               "same to the second": int(vf.floor("s").isin(af.floor("s")).sum())}
    for src, data in (("vision", v), ("api", a)):
        rep[f"{src} last 1d vs 15m aggregation"] = daily_vs_15m(data["last_1d"], data["last_15m"])
        rep[f"{src} mark 1d vs 15m aggregation"] = daily_vs_15m(data["mark_1d"], data["mark_15m"])
    old = pd.read_parquet(PROCESSED / "BTCUSDT_last_1d.parquet")
    win = v["last_1d"].loc["2021-01-01":"2021-02-28"]
    rep["vision 2021-01..02 vs existing processed last_1d"] = compare(win, old.loc[win.index.min():win.index.max(),
                                                                                    win.columns.intersection(old.columns)],
                                                                      ("new_download", "existing"))
    oldf = pd.read_parquet(PROCESSED / "BTCUSDT_funding.parquet")
    winf = v["funding"].loc["2021-01-01":"2021-02-28"]
    rep["vision funding 2021-01..02 vs existing processed"] = compare(
        winf[["rate"]], oldf.loc[winf.index.min():winf.index.max(), ["rate"]], ("new_download", "existing"))
    info = json.loads(next(API.glob("fapi_v1_exchangeInfo_*.json")).read_text(encoding="utf-8"))
    sym = next(s for s in info["symbols"] if s["symbol"] == "BTCUSDT")
    rep["contract"] = {k: sym.get(k) for k in ("symbol", "pair", "contractType", "onboardDate", "deliveryDate",
                                               "quoteAsset", "marginAsset", "pricePrecision", "quantityPrecision")}
    rep["contract"]["onboardDate utc"] = str(pd.Timestamp(sym["onboardDate"], unit="ms", tz="UTC"))
    (OUT / "data_validation.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    main()
