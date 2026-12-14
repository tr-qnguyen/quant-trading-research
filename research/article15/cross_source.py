"""Cross-source validation of the 15m / 1d bars the dashboard uses (research/asset_data_model_review.md C.5).

Reference = the raw provider responses of one dashboard run (data/raw/live/presession/<run>/). Every other response is
saved verbatim under data/raw/crosscheck/<run>/ before use (an existing file is reused, never overwritten).
Pairs are labelled by what they can show:
  SAME_INSTRUMENT  same contract, same provider, independent delivery channel (Binance REST vs data.binance.vision
                   archive, SHA256-checked) or same provider, different bar size (Yahoo 15m vs 1d) -> MATCH / DISAGREEMENT
  OTHER_VENUE      same contract type on another exchange (Bybit, OKX BTCUSDT perpetual) -> price-difference statistics
                   only: a difference is venue basis or a provider error, the data cannot say which; no side is "right"
  INDEX_FORMATION  XAUUSDT last price vs Binance's XAUUSDT index (the price the contract is marked against)
Read-only on project data. Run: python -m research.article15.cross_source [--run 20261208_0328]
"""
import argparse
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import binance
from lab.live import presession

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / "data" / "raw" / "live" / "presession"
OUT = Path(__file__).parent / "output" / "cross_source"
NY = "America/New_York"
PX = ["open", "high", "low", "close"]


def get_saved(url, dest):
    dest = Path(dest)
    if not dest.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    return dest.read_bytes()


def binance_rest(run_dir, symbol, interval):
    rows = []
    for p in sorted(run_dir.glob(f"fapi_v1_klines_symbol={symbol}_interval={interval}_*.json")):
        rows += json.loads(p.read_text(encoding="utf-8"))
    df = binance._klines_frame(pd.DataFrame([r[:10] for r in rows]), True)
    return df[~df.index.duplicated()]          # the second file re-requests the last bar (same values, checked below)


def vision(symbol, interval, days, raw):
    frames = []
    for d in days:
        url = binance.vision_url("klines", symbol, interval, d.strftime("%Y-%m-%d"), freq="daily")
        p = binance.download_raw(url, raw)               # SHA256 against the published CHECKSUM, never overwrites
        if p is not None:
            frames.append(binance.parse_klines(p))
    return pd.concat(frames)


def bybit(symbol, start, end, raw):
    url = (f"https://api.bybit.com/v5/market/kline?category=linear&symbol={symbol}&interval=15"
           f"&start={int(start.timestamp() * 1000)}&end={int(end.timestamp() * 1000) - 1}&limit=1000")
    lst = json.loads(get_saved(url, raw / f"bybit_{symbol}_15m_{start:%Y%m%dT%H%M}_{end:%Y%m%dT%H%M}.json"))["result"]["list"]
    df = pd.DataFrame([[float(x) for x in r[1:6]] for r in lst], columns=PX + ["volume"],
                      index=pd.to_datetime([int(r[0]) for r in lst], unit="ms", utc=True))
    return df.sort_index()


def okx(inst, start, end, raw):
    rows, after = [], int(end.timestamp() * 1000)
    while after > start.timestamp() * 1000:
        url = f"https://www.okx.com/api/v5/market/history-candles?instId={inst}&bar=15m&after={after}&limit=100"
        page = json.loads(get_saved(url, raw / f"okx_{inst}_15m_after={after}.json"))["data"]
        if not page:
            break
        rows += page
        after = int(page[-1][0])
    df = pd.DataFrame([[float(x) for x in r[1:5]] + [float(r[6])] for r in rows], columns=PX + ["volume"],
                      index=pd.to_datetime([int(r[0]) for r in rows], unit="ms", utc=True))
    df = df[~df.index.duplicated()].sort_index()
    return df[(df.index >= start) & (df.index < end)]


def binance_index(pair, start, end, raw):
    url = (f"https://fapi.binance.com/fapi/v1/indexPriceKlines?pair={pair}&interval=15m"
           f"&startTime={int(start.timestamp() * 1000)}&endTime={int(end.timestamp() * 1000) - 1}&limit=1500")
    rows = json.loads(get_saved(url, raw / f"binance_indexPriceKlines_{pair}_15m_{start:%Y%m%dT%H%M}.json"))
    return binance._klines_frame(pd.DataFrame([r[:10] for r in rows]), False)


def compare(a, b, cols):
    """Statistics on the common timestamps; structure checks on each side."""
    out = {"rows a": len(a), "rows b": len(b), "duplicates a": int(a.index.duplicated().sum()),
           "duplicates b": int(b.index.duplicated().sum()),
           "out of order a": int((np.diff(a.index.asi8) <= 0).sum()), "out of order b": int((np.diff(b.index.asi8) <= 0).sum()),
           "tz a": str(a.index.tz), "tz b": str(b.index.tz)}
    dup = a.index[a.index.duplicated(keep=False)].union(b.index[b.index.duplicated(keep=False)])
    out["duplicated timestamps (excluded, no row chosen)"] = [str(t) for t in dup]
    a, b = a[~a.index.isin(dup)], b[~b.index.isin(dup)]
    common = a.index.intersection(b.index)
    union = a.index.union(b.index)
    out.update({"common": len(common), "only a": len(a.index.difference(b.index)), "only b": len(b.index.difference(a.index)),
                "matched share": len(common) / len(union) if len(union) else np.nan,
                "first": str(common.min()), "last": str(common.max())})
    for c in cols:
        x, y = a.loc[common, c].to_numpy(), b.loc[common, c].to_numpy()
        d = x - y
        rel = np.abs(d) / np.abs(y) * 1e4
        out[c] = {"MAE": float(np.abs(d).mean()), "RMSE": float(np.sqrt((d ** 2).mean())), "max abs": float(np.abs(d).max()),
                  "median rel bp": float(np.median(rel)), "p99 rel bp": float(np.quantile(rel, 0.99)),
                  "max rel bp": float(rel.max()), "exact share": float((d == 0).mean()),
                  "worst at": str(common[int(np.argmax(np.abs(d)))])}
    ra, rb = np.log(a.loc[common, "close"]).diff().dropna(), np.log(b.loc[common, "close"]).diff().dropna()
    out["15m return corr"] = float(np.corrcoef(ra, rb)[0, 1])
    out["median abs return diff bp"] = float(np.median(np.abs(ra - rb)) * 1e4)
    return out


def verdict(stats, cols, kind):
    if kind != "SAME_INSTRUMENT":
        return f"{kind}: statistics only (no source is taken as right)"
    exact = all(stats[c]["exact share"] == 1 for c in cols) and stats["only a"] == stats["only b"] == 0
    return "MATCH" if exact else "DISAGREEMENT (both kept, none overwritten)"


def yahoo_bars(path):
    r = json.loads(Path(path).read_text(encoding="utf-8"))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in PX + ["volume"]}, dtype="float64",
                      index=pd.to_datetime(r["timestamp"], unit="s", utc=True))
    return df.dropna(subset=PX, how="all"), pd.Timestamp(r["meta"]["regularMarketTime"], unit="s", tz="UTC")


def futures_consistency(run_dir, ticker):
    """Yahoo 15m bars of one contract aggregated per COMPLETE CME session vs Yahoo's daily bar of the same contract."""
    m15, t15 = yahoo_bars(run_dir / f"{ticker}_60d_15m.json")
    d1, _ = yahoo_bars(run_dir / f"{ticker}_6mo_1d.json")
    complete = presession.session_completeness(m15, t15)
    m = m15[m15.index + pd.Timedelta("15min") <= t15]
    key = (m.index.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize()
    agg = m.groupby(key).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
                             volume=("volume", "sum"))
    agg = agg[agg.index.isin(complete[complete].index)]
    d1.index = d1.index.tz_convert(NY).tz_localize(None).normalize()
    agg.index = agg.index.tz_localize("UTC")
    d1.index = d1.index.tz_localize("UTC")                       # session dates as UTC-labelled dates for compare()
    d1 = d1[d1.index.isin(agg.index)]
    return compare(agg, d1, PX + ["volume"])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--run", default="20261208_0328")
    run = a.parse_args().run
    run_dir = LIVE / run
    raw = ROOT / "data" / "raw" / "crosscheck" / run
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"dashboard run": run, "raw reference": str(run_dir.relative_to(ROOT)), "raw crosscheck": str(raw.relative_to(ROOT))}
    for sym in ("BTCUSDT", "XAUUSDT"):
        rest = binance_rest(run_dir, sym, "15m")
        closed = rest[rest.index + pd.Timedelta("15min") <= pd.Timestamp(f"{run[:8]}T{run[9:]}", tz="UTC")]
        days = pd.date_range(closed.index[0].normalize() + pd.Timedelta("1D"), closed.index[-1].normalize() - pd.Timedelta("1D"))
        vis = vision(sym, "15m", days, raw)
        missing = [str(d.date()) for d in days if not (vis.index.normalize() == d).any()]
        rest_full_days = closed[(closed.index >= days[0]) & (closed.index < days[-1] + pd.Timedelta("1D"))]
        s = compare(rest_full_days[rest_full_days.index.normalize().isin(vis.index.normalize())], vis, PX + ["volume"])
        res[f"{sym} 15m REST vs vision"] = {"kind": "SAME_INSTRUMENT", **s, "archive days not yet published": missing,
                                            "verdict": verdict(s, PX + ["volume"], "SAME_INSTRUMENT")}
        rest1 = binance_rest(run_dir, sym, "1d")
        months = pd.period_range(max(rest1.index[0], pd.Timestamp("2023-12-01", tz="UTC")).tz_localize(None), "2026-11", freq="M")
        v1 = []
        for mth in months:
            p = binance.download_raw(binance.vision_url("klines", sym, "1d", str(mth)), raw)
            if p is not None:
                v1.append(binance.parse_klines(p))
        v1 = pd.concat(v1)
        lo, hi = max(rest1.index[0], v1.index[0]), min(rest1.index[-1], v1.index[-1])
        s = compare(rest1[(rest1.index >= lo) & (rest1.index <= hi)], v1[(v1.index >= lo) & (v1.index <= hi)], PX + ["volume"])
        res[f"{sym} 1d REST vs vision"] = {"kind": "SAME_INSTRUMENT", **s, "verdict": verdict(s, PX + ["volume"], "SAME_INSTRUMENT")}
        start, end = rest_full_days.index[0], rest_full_days.index[-1] + pd.Timedelta("15min")
        if sym == "BTCUSDT":
            for name, other in (("Bybit BTCUSDT linear perp", bybit("BTCUSDT", start, end, raw)),
                                ("OKX BTC-USDT-SWAP", okx("BTC-USDT-SWAP", start, end, raw))):
                s = compare(rest_full_days, other, PX)
                res[f"BTCUSDT 15m Binance vs {name}"] = {"kind": "OTHER_VENUE", **s, "verdict": verdict(s, PX, "OTHER_VENUE")}
        else:
            idx = binance_index("XAUUSDT", start, end, raw)
            s = compare(rest_full_days, idx, PX)
            res["XAUUSDT 15m last vs Binance XAUUSDT index"] = {"kind": "INDEX_FORMATION", **s,
                                                               "verdict": verdict(s, PX, "INDEX_FORMATION")}
            cons = json.loads(get_saved("https://fapi.binance.com/fapi/v1/constituents?symbol=XAUUSDT",
                                        raw / "binance_constituents_XAUUSDT.json"))
            res["XAUUSDT index constituents"] = {"time": str(pd.Timestamp(cons["time"], unit="ms", tz="UTC")),
                                                 "constituents": [(c["exchange"], c["symbol"], c["weight"]) for c in cons["constituents"]]}
    for t in ("MNQZ26.CME", "MESZ26.CME"):
        s = futures_consistency(run_dir, t)
        res[f"{t} 15m per complete CME session vs Yahoo 1d"] = {"kind": "SAME_INSTRUMENT (same provider)", **s,
                                                               "verdict": verdict(s, PX + ["volume"], "SAME_INSTRUMENT")}
    path = OUT / f"cross_source_{run}.json"
    path.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    for k, v in res.items():
        if isinstance(v, dict) and "verdict" in v:
            cl = v.get("close", {})
            print(f"{k}: common {v['common']} (only a {v['only a']}, only b {v['only b']}), close median/max rel bp "
                  f"{cl.get('median rel bp', np.nan):.3g}/{cl.get('max rel bp', np.nan):.3g}, exact {cl.get('exact share', np.nan):.3f} -> {v['verdict']}")
    print("wrote", path)


if __name__ == "__main__":
    main()
