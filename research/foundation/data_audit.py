"""Data readiness audit of the four target assets (BTC, NQ, ES, GOLD). Read-only; prints every number quoted in
research/foundation/data_audit_*.md and data_readiness_summary.md.

Run: python -m research.foundation.data_audit [--section btc|nq|es|gold|loader]

Rules: nothing in data/raw is written; no trial is logged (no strategy is evaluated). Data on or after the holdout
cutoff (research/holdout.md, opened once on 2026-12-07) is counted separately and used for coverage/quality counts
only. Outliers: |log return| > K_SIGMA times the standard deviation of the previous WINDOW returns (trailing, the
current return is not in its own sigma).
"""
import argparse
import glob
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import holdout_start, load
from lab.live.checks import missing_bars
from research.foundation import series

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
Y1 = RAW / "yahoo" / "agent1_20261209"
Y2 = RAW / "yahoo" / "reset_20261209"
BV2 = RAW / "binance_vision" / "reset_20261209"
CROSS = RAW / "crosscheck"
NY = "America/New_York"
K_SIGMA, WINDOW = 8.0, 250
CUT = holdout_start()
CASH_SESSIONS = set(load("SPX_1d", include_holdout=True).index.tz_convert(NY).date) | {
    pd.Timestamp(x).date() for x in ("2026-12-07", "2026-12-08")}  # SPX_1d ends 2026-12-04; 12-07/08 were NYSE sessions


# ---------- pure checks (tested in tests/test_foundation_data_audit.py) ----------

def ohlc_problems(df):
    """Counts and first examples of rule violations on an OHLC frame (index = bar time). NaN rows are counted
    separately and excluded from the inequality checks."""
    px = df[["open", "high", "low", "close"]]
    nan = px.isna().any(axis=1)
    ok = px[~nan]
    rules = {
        "nan_rows": nan,
        "non_positive": pd.Series(False, index=df.index).where(nan, (px <= 0).any(axis=1)).astype(bool),
        "high_below_open_close": pd.Series(False, index=df.index).where(nan, ok["high"] < ok[["open", "close"]].max(axis=1)).astype(bool),
        "low_above_open_close": pd.Series(False, index=df.index).where(nan, ok["low"] > ok[["open", "close"]].min(axis=1)).astype(bool),
    }
    out = {"rows": len(df), "duplicates": int(df.index.duplicated().sum()),
           "unsorted": bool(not df.index.is_monotonic_increasing)}
    for name, mask in rules.items():
        out[name] = int(mask.sum())
        out[name + "_examples"] = [str(t) for t in df.index[mask.to_numpy()][:3]]
    return out


def outliers(close, k=K_SIGMA, window=WINDOW):
    """Log returns whose size exceeds k times the trailing std of the previous `window` returns."""
    r = np.log(close.astype("float64")).diff()
    sd = r.rolling(window, min_periods=window).std().shift(1)
    z = r / sd
    hit = z.abs() > k
    return pd.DataFrame({"ret": r[hit], "z": z[hit]})


def split_counts(index):
    """Rows before the holdout cutoff and on/after it."""
    idx = pd.DatetimeIndex(index)
    return int((idx < CUT).sum()), int((idx >= CUT).sum())


# ---------- readers of raw files ----------

def yahoo_bars(path):
    """Yahoo chart JSON -> OHLCV indexed by Yahoo's bar stamp (UTC). Rows where all prices are NaN are kept
    (they are counted as NaN placeholders)."""
    r = json.loads(Path(path).read_bytes())["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({c: q[c] for c in ("open", "high", "low", "close", "volume")}, dtype="float64")
    df.index = pd.to_datetime(r["timestamp"], unit="s", utc=True)
    df.attrs["meta"] = r["meta"]
    return df


def drop_live_row(df, freq):
    """Yahoo appends a live row stamped at the data time (off the bar grid); remove it."""
    on_grid = df.index == df.index.floor(freq)
    return df[on_grid]


def binance_zip(folder):
    """Concatenate data.binance.vision monthly kline zips -> OHLC indexed by UTC open time."""
    parts = []
    for z in sorted(glob.glob(str(folder / "*.zip"))):
        with zipfile.ZipFile(z) as f:
            raw = f.read(f.namelist()[0]).decode()
        lines = [ln for ln in raw.splitlines() if ln and not ln.startswith("open_time")]
        parts.append(pd.read_csv(io.StringIO("\n".join(lines)), header=None).iloc[:, :6])
    df = pd.concat(parts, ignore_index=True)
    df.columns = ["open_time", "open", "high", "low", "close", "volume"]
    df.index = pd.to_datetime(df.pop("open_time"), unit="ms", utc=True)
    return df.astype("float64")


def file_mtime(path):
    return pd.Timestamp(Path(path).stat().st_mtime, unit="s", tz="UTC")


# ---------- printing helpers ----------

def show(title, d):
    print(f"  {title}: " + ", ".join(f"{k}={v}" for k, v in d.items() if not (k.endswith("_examples") and not v)))


def coverage(name, df):
    pre, post = split_counts(df.index)
    print(f"  {name}: {df.index[0]} -> {df.index[-1]}, rows {len(df)} (pre-cutoff {pre}, on/after cutoff {post})")


def list_outliers(name, close, other=None, other_name=None):
    o = outliers(close)
    print(f"  {name} |r| > {K_SIGMA:g} sigma (trailing {WINDOW}): {len(o)}")
    for t, row in o.iterrows():
        extra = ""
        if other is not None:
            ro = np.log(other).diff()
            v = ro.get(t, np.nan)
            extra = f" | {other_name} same date r={v:+.4f}" if np.isfinite(v) else f" | {other_name}: no value"
        print(f"    {t}  r={row.ret:+.4f}  z={row.z:+.1f}{extra}")
    return o


def intraday_block(name, df, freq, venue):
    df = drop_live_row(df, freq)
    p = ohlc_problems(df)
    show(f"{name} {freq}", p)
    good = df.dropna(subset=["close"])
    coverage(f"{name} {freq} non-NaN", good)
    miss = missing_bars(good.index, good.index[0], good.index[-1], freq, venue)
    print(f"  {name} {freq} missing vs schedule: {len(miss)} of {len(miss) + len(good)} expected "
          f"({len(miss) / (len(miss) + len(good)):.2%}); first {[str(t) for t in miss[:3]]}")
    sd = (miss.tz_convert(NY) + pd.Timedelta(hours=6)).date  # CME trade date: session 18:00 -> 17:00 New York
    hol = np.array([d not in CASH_SESSIONS for d in sd], dtype=bool)
    rest = miss[~hol]
    runs = pd.Series(rest, index=rest).groupby((rest.to_series().diff() != pd.Timedelta(freq)).cumsum())
    print(f"    on trade dates that are not NYSE sessions (holidays/weekend edges): {int(hol.sum())}; other: {len(rest)} "
          f"in {runs.ngroups} runs (start UTC, bars): {[(str(g.iloc[0]), len(g)) for _, g in runs][:40]}")
    extra = good.index.difference(good.index[good.index.isin(
        pd.date_range(good.index[0], good.index[-1], freq=freq))])
    if len(extra):
        print(f"  {name} {freq} off-grid stamps: {len(extra)}")
    return good


# ---------- sections ----------

def btc():
    print("BTC: BTCUSDT USD-M perpetual (Binance), processed archive data")
    for n, freq in (("BTCUSDT_last_1d", "1D"), ("BTCUSDT_last_1h", "1h"), ("BTCUSDT_last_15m", "15min"),
                    ("BTCUSDT_flow_5m", "5min"), ("BTCUSDT_mark_15m", "15min"), ("BTCUSDT_mark_1d", "1D")):
        d = load(n, include_holdout=True)
        coverage(n, d)
        show(n, ohlc_problems(d))
        grid = pd.date_range(d.index[0], d.index[-1], freq=freq)
        miss = grid.difference(d.index)
        print(f"  {n} missing on the 24/7 grid: {len(miss)} {[str(t) for t in miss[:5]]}")
    f = load("BTCUSDT_funding", include_holdout=True)
    gaps = f.index.to_series().diff().dt.round("min").value_counts()
    coverage("BTCUSDT_funding", f)
    print(f"  funding spacing counts: {dict(gaps)}; NaN rate {int(f['rate'].isna().sum())}; "
          f"interval_hours NaN {int(f['interval_hours'].isna().sum())} "
          f"({f.index[f['interval_hours'].isna()].min()} -> {f.index[f['interval_hours'].isna()].max()}), else "
          f"{sorted(f['interval_hours'].dropna().unique())}")
    # daily vs 15m aggregation (last price, all days)
    d = load("BTCUSDT_last_1d", include_holdout=True)
    m = load("BTCUSDT_last_15m", include_holdout=True)
    agg = m.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    agg = agg[m.resample("1D").size() == 96]
    j = d.join(agg, how="inner", rsuffix="_15m")
    diff = {c: int((~np.isclose(j[c], j[c + "_15m"], rtol=0, atol=1e-6)).sum()) for c in ("open", "high", "low", "close")}
    print(f"  1d vs 15m aggregate (full days {len(j)}): mismatches {diff}")
    # 5m flow vs 15m last
    f5 = load("BTCUSDT_flow_5m", include_holdout=True)
    a5 = f5.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    a5 = a5[f5.resample("15min").size() == 3]
    j5 = m.join(a5, rsuffix="_5m", how="inner")
    d5 = {c: int((~np.isclose(j5[c], j5[c + "_5m"], rtol=0, atol=1e-6)).sum()) for c in ("open", "high", "low", "close")}
    print(f"  15m vs 5m aggregate ({len(j5)} bars): mismatches {d5}")
    bad = j5[~np.isclose(j5["close"], j5["close_5m"], rtol=0, atol=1e-6) | ~np.isclose(j5["open"], j5["open_5m"], rtol=0, atol=1e-6)]
    print(f"    open/close mismatch bars: {[(str(t), r.open, r.open_5m, r.close, r.close_5m) for t, r in bad.iterrows()]}")
    md = load("BTCUSDT_mark_1d", include_holdout=True)
    ma = mk15 = load("BTCUSDT_mark_15m", include_holdout=True)
    ma = mk15.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    ma = ma[mk15.resample("1D").size() == 96]
    jm = md.join(ma, rsuffix="_15m", how="inner")
    bad = {c: [str(t.date()) for t in jm.index[~np.isclose(jm[c], jm[c + "_15m"], rtol=0, atol=1e-6)]] for c in ("open", "high", "low", "close")}
    print(f"  mark 1d vs mark 15m aggregate ({len(jm)} full days): {bad}")
    # mark vs last (15m close), stop-trigger relevance
    mk = load("BTCUSDT_mark_15m", include_holdout=True)
    b = np.log(mk["close"] / m["close"].reindex(mk.index)).dropna() * 1e4
    print(f"  mark/last 15m close basis bp: median {b.median():.2f}, p0.1 {b.quantile(.001):.1f}, "
          f"p99.9 {b.quantile(.999):.1f}, max |.| {b.abs().max():.1f} at {b.abs().idxmax()}")
    # outliers + second source (Coinbase BTC-USD spot, UTC days)
    cb = []
    for p in sorted(CROSS.glob("coinbase_BTC-USD_1d_*.json")):
        cb += json.loads(p.read_bytes())
    cbs = pd.Series({pd.Timestamp(r[0], unit="s", tz="UTC"): float(r[4]) for r in cb}).sort_index()
    list_outliers("BTC 1d close", d["close"], cbs, "Coinbase BTC-USD")
    rb = np.log(d["close"]).diff()
    rc = np.log(cbs).diff().reindex(rb.index)
    both = pd.concat([rb, rc], axis=1).dropna()
    print(f"  BTCUSDT vs Coinbase daily return corr {both.corr().iloc[0, 1]:.4f} on {len(both)} days; "
          f"|diff| > 1%: {int(((both.iloc[:, 0] - both.iloc[:, 1]).abs() > 0.01).sum())}")
    dd = both[(both.iloc[:, 0] - both.iloc[:, 1]).abs() > 0.01]
    for t in dd.index:
        print(f"    {t.date()}: BTCUSDT r {dd.loc[t].iloc[0]:+.4f} close {d['close'][t]}, Coinbase r {dd.loc[t].iloc[1]:+.4f} "
              f"close {cbs.get(t)}")
    # REST (dashboard run) vs archive on the overlap
    rest = sorted((RAW / "live" / "presession" / "20261208_1800").glob("*BTCUSDT_interval=1d_startTime=1701*"))
    if rest:
        rows = json.loads(rest[0].read_bytes())
        rs = pd.Series({pd.Timestamp(r[0], unit="ms", tz="UTC"): float(r[4]) for r in rows})
        ov = rs.reindex(d.index).dropna()
        print(f"  REST 1d (dashboard run 20261208_1800) vs archive close: {len(ov)} common days, "
              f"differences {int((ov != d['close'].reindex(ov.index)).sum())}")
    print(f"  L2 depth files (data/raw/binance_l2/BTCUSDT): "
          f"{ {p.name: len(list(p.glob('*.jsonl.gz'))) for p in sorted((RAW / 'binance_l2' / 'BTCUSDT').glob('2026-*'))} } hour-files")


def futures_section(sym, cash_name, cash_file, micro):
    print(f"{sym}: Yahoo continuous futures vs {cash_name} cash index")
    raw = series.yahoo_raw(sym)
    d = yahoo_bars(Y1 / f"{sym}_since1999_1d.json")
    fetched = file_mtime(Y1 / f"{sym}_since1999_1d.json")
    coverage(f"{sym} 1d raw", d)
    show(f"{sym} 1d", ohlc_problems(d))
    ny = d.index.tz_convert(NY)
    print(f"  {sym} 1d stamp (NY clock) counts: {dict(pd.Series(ny.strftime('%H:%M')).value_counts())}")
    print(f"  {sym} 1d zero/NaN volume rows: {int((d['volume'].fillna(0) == 0).sum())}; "
          f"NaN-close dates first 5: {[str(t.date()) for t in ny[d['close'].isna().to_numpy()][:5]]}")
    print(f"  file fetched (mtime) {fetched}; last bar stamp {d.index[-1]} = session {ny[-1].date()} "
          f"(running bar if the session had not ended at fetch time)")
    cash = load(cash_file, include_holdout=True)
    cash_dates = pd.Index(cash.index.tz_convert(NY).date)
    fut_dates = pd.Index(ny.date[d["close"].notna().to_numpy()])
    common = fut_dates.intersection(cash_dates)
    lo = max(fut_dates.min(), cash_dates.min())
    hi = min(fut_dates.max(), cash_dates.max())
    cd = cash_dates[(cash_dates >= lo) & (cash_dates <= hi)]
    fd = fut_dates[(fut_dates >= lo) & (fut_dates <= hi)]
    print(f"  calendar vs {cash_name} ({lo} -> {hi}): cash sessions missing in futures {len(cd.difference(fd))} "
          f"{[str(x) for x in cd.difference(fd)[:6]]}; futures dates not cash sessions {len(fd.difference(cd))}")
    # loader output and roll handling
    df = series.futures_daily(sym, cut=False)
    print(f"  loader futures_daily({sym}, cut=False): rows {len(df)}, attrs {df.attrs}, last close_time "
          f"{df.index[-1]} (> fetch time: {df.index[-1] > fetched})")
    fc = df["close"]
    fc_dates = pd.Index(fc.index.tz_convert(NY).date)
    cc = pd.Series(cash["close"].to_numpy(), index=cash_dates)
    basis = np.log(pd.Series(fc.to_numpy(), index=fc_dates) / cc.reindex(fc_dates)).dropna()
    db = basis.diff().dropna() * 1e4
    rolls = pd.Index(fc_dates[series.roll_flags(fc_dates)])
    on = db[db.index.isin(rolls)]
    off = db[~db.index.isin(rolls)]
    print(f"  basis change bp on flagged roll sessions: n {len(on)}, median |.| {on.abs().median():.1f}, "
          f"max |.| {on.abs().max():.1f}; other sessions: n {len(off)}, median |.| {off.abs().median():.1f}, "
          f"p99 |.| {off.abs().quantile(.99):.1f}, count > 100 bp {int((off.abs() > 100).sum())}")
    big = off[off.abs() > 100].sort_values(key=abs, ascending=False)[:8]
    print(f"  largest unflagged basis jumps: {[(str(k), round(v)) for k, v in big.items()]}")
    exp = series.quarterly_expiries(2000, 2026)
    sess = set(fc_dates)
    not_session = [str(e) for e in exp if e not in sess and min(sess) <= e <= max(sess)]
    print(f"  third-Friday expiries that are not a session in the data (roll then NOT flagged at all): {not_session}")
    for e in not_session:
        nxt = [x for x in db.index if x > pd.Timestamp(e).date()][:2]
        prv = [x for x in db.index if x < pd.Timestamp(e).date()][-1:]
        print(f"    {e}: basis change bp on {[(str(x), round(db[x])) for x in prv + nxt]} (unflagged)")
    # outliers with second source
    cash_close = pd.Series(cash["close"].to_numpy(), index=pd.DatetimeIndex(cash_dates))
    fser = pd.Series(fc.to_numpy(), index=pd.DatetimeIndex(fc_dates))
    list_outliers(f"{sym} 1d close (loader)", fser, cash_close, cash_name)
    list_outliers(f"{cash_name} 1d close", cash_close, fser, sym)
    # intraday
    for fname, freq in ((f"{sym}_730d_1h.json", "1h"), (f"{sym}_60d_15m.json", "15min")):
        intraday_block(sym, yahoo_bars(Y1 / fname), freq, "cme")
    b5 = intraday_block(sym, yahoo_bars(Y2 / f"{sym}_60d_5m.json"), "5min", "cme")
    b15 = drop_live_row(yahoo_bars(Y1 / f"{sym}_60d_15m.json"), "15min").dropna(subset=["close"])
    a = b5.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    a = a[b5["close"].resample("15min").count() == 3]
    j = b15.join(a, rsuffix="_5", how="inner")
    j = j[j.index < b15.index[-1]]  # last 15m bar of the older file may have been open
    mis = {c: int((~np.isclose(j[c], j[c + "_5"], rtol=0, atol=1e-6)).sum()) for c in ("open", "high", "low", "close")}
    print(f"  15m (fetched {file_mtime(Y1 / (sym + '_60d_15m.json'))}) vs 5m aggregate (fetched "
          f"{file_mtime(Y2 / (sym + '_60d_5m.json'))}): {len(j)} common complete bars, mismatches {mis}")
    if mis["close"]:
        k = j[~np.isclose(j["close"], j["close_5"], rtol=0, atol=1e-6)]
        print(f"    examples: {[(str(t), r.close, r.close_5) for t, r in k.head(3).iterrows()]}")
    m5 = drop_live_row(yahoo_bars(Y2 / f"{micro}_60d_5m.json"), "5min").dropna(subset=["close"])
    jm = b5[["close"]].join(m5[["close"]], rsuffix="_micro", how="inner")
    dif = (jm["close"] - jm["close_micro"]).abs()
    print(f"  {sym} vs {micro} 5m close: {len(jm)} common bars, equal {int((dif == 0).sum())}, "
          f"max |diff| {dif.max()} at {dif.idxmax()}")


def gold():
    print("GOLD: XAUUSDT perp (Binance), GC=F (Yahoo), GLD (Yahoo), PAXG (Kraken, cross-check)")
    for iv, freq in (("1d", "1D"), ("1h", "1h"), ("15m", "15min"), ("5m", "5min")):
        d = binance_zip(BV2 / "klines" / iv)
        coverage(f"XAUUSDT archive {iv}", d)
        show(f"XAUUSDT {iv}", ohlc_problems(d))
        miss = pd.date_range(d.index[0], d.index[-1], freq=freq).difference(d.index)
        print(f"  XAUUSDT {iv} missing on the 24/7 grid: {len(miss)} {[str(t) for t in miss[:5]]}")
        flat = (d["high"] == d["low"]) & (d["volume"] == 0)
        print(f"  XAUUSDT {iv} zero-volume flat bars: {int(flat.sum())}")
        if iv == "1d":
            d1 = d
        if iv == "15m":
            d15 = d
    mk = binance_zip(BV2 / "markPriceKlines" / "15m")
    coverage("XAUUSDT mark 15m archive", mk)
    show("XAUUSDT mark 15m", ohlc_problems(mk))
    print(f"  XAUUSDT mark 15m missing: {len(pd.date_range(mk.index[0], mk.index[-1], freq='15min').difference(mk.index))}")
    a = d15.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    a = a[d15.resample("1D").size() == 96]
    j = d1.join(a, rsuffix="_15", how="inner")
    print(f"  XAUUSDT 1d vs 15m aggregate ({len(j)} full days): mismatches "
          f"{ {c: int((~np.isclose(j[c], j[c + '_15'], rtol=0, atol=1e-6)).sum()) for c in ('open', 'high', 'low', 'close')} }")
    rest = json.loads((series.BINANCE / "fapi_v1_klines_XAUUSDT_1d_from2019.json").read_bytes())
    rs = pd.DataFrame([[float(x) for x in r[1:5]] for r in rest], columns=["open", "high", "low", "close"],
                      index=pd.to_datetime([r[0] for r in rest], unit="ms", utc=True))
    jr = d1.join(rs, rsuffix="_rest", how="inner")
    print(f"  XAUUSDT archive 1d vs REST 1d (agent1 file): {len(jr)} common days, close differences "
          f"{int((jr['close'] != jr['close_rest']).sum())}, high/low differences "
          f"{int(((jr['high'] != jr['high_rest']) | (jr['low'] != jr['low_rest'])).sum())}")
    print(f"  first day volume {d1['volume'].iloc[0]:.0f} vs median {d1['volume'].median():.0f}")
    loader = series.xauusdt_perp()
    print(f"  loader xauusdt_perp(): rows {len(loader)}, {loader.index[0]} -> {loader.index[-1]}")
    pax = json.loads((CROSS / "kraken_PAXGUSD_1d_2026-12-07.json").read_bytes())["result"]["PAXGUSD"]
    ps = pd.Series({pd.Timestamp(r[0], unit="s", tz="UTC"): float(r[4]) for r in pax})
    list_outliers("XAUUSDT 1d close (archive)", d1["close"], ps, "Kraken PAXG")
    x = pd.concat([np.log(d1["close"]).diff(), np.log(ps).diff()], axis=1).dropna().iloc[1:]  # drop partial listing day
    dd = (x.iloc[:, 0] - x.iloc[:, 1]).abs()
    bp = np.log(d1["close"] / ps.reindex(d1.index)).dropna() * 1e4
    print(f"  XAUUSDT vs Kraken PAXG daily: n {len(x)}, return corr {x.corr().iloc[0, 1]:.4f}, |diff| > 1%: "
          f"{int((dd > 0.01).sum())} {[str(t.date()) for t in dd[dd > 0.01].index]}, level basis bp median {bp.median():.1f} "
          f"(p5 {bp.quantile(.05):.1f}, p95 {bp.quantile(.95):.1f}); outlier test covers only {len(d1) - WINDOW - 1} days")
    # funding
    fr = []
    for p in sorted(series.BINANCE.glob("fapi_v1_fundingRate_XAUUSDT_*.json")):
        fr += json.loads(p.read_bytes())
    fs = pd.Series({pd.Timestamp(r["fundingTime"], unit="ms", tz="UTC"): float(r["fundingRate"]) for r in fr}).sort_index()
    fs = fs[~fs.index.duplicated()]
    sp = fs.index.to_series().diff().dt.round("min").value_counts()
    print(f"  XAUUSDT funding: {len(fs)} events {fs.index[0]} -> {fs.index[-1]}, spacing {dict(sp)}, "
          f"gaps > 5 h end at {[str(t) for t, g in fs.index.to_series().diff().items() if g > pd.Timedelta(hours=5)]}")
    # GC=F and GLD
    g = yahoo_bars(Y1 / "GC=F_since1999_1d.json")
    coverage("GC=F 1d raw", g)
    show("GC=F 1d", ohlc_problems(g))
    gn = g.index.tz_convert(NY)
    print(f"  GC=F stamp (NY) counts: {dict(pd.Series(gn.strftime('%H:%M')).value_counts())}")
    gld = series.gold_etf(cut=False)
    coverage("GLD close_adj (loader)", gld)
    gl = yahoo_bars(Y1 / "GLD_since1999_1d.json")
    show("GLD 1d", ohlc_problems(gl))
    gf = series.futures_daily("GC=F", cut=False)
    print(f"  loader futures_daily(GC=F): rows {len(gf)}, attrs {gf.attrs}, roll handling: none")
    gfd = pd.Series(gf["close"].to_numpy(), index=pd.DatetimeIndex(gf.index.tz_convert(NY).date))
    gld_d = pd.Series(gld["close"].to_numpy(), index=pd.DatetimeIndex(gld.index.tz_convert(NY).date))
    rd = (np.log(gfd).diff() - np.log(gld_d).diff().reindex(gfd.index)).dropna() * 1e4
    print(f"  GC=F minus GLD daily return bp: n {len(rd)}, median |.| {rd.abs().median():.1f}, p99 |.| "
          f"{rd.abs().quantile(.99):.0f}, count > 200 bp {int((rd.abs() > 200).sum())}, since cutoff "
          f"{int((rd[rd.index >= CUT.tz_localize(None)].abs() > 200).sum())}")
    print(f"    largest: {[(str(k.date()), round(v)) for k, v in rd.sort_values(key=abs, ascending=False)[:8].items()]}")
    list_outliers("GLD 1d close_adj", gld_d, gfd, "GC=F")
    list_outliers("GC=F 1d close (loader)", gfd, gld_d, "GLD")
    for fname, freq in (("GC=F_730d_1h.json", "1h"), ("GC=F_60d_15m.json", "15min")):
        intraday_block("GC=F", yahoo_bars(Y1 / fname), freq, "cme")
    intraday_block("GC=F", yahoo_bars(Y2 / "GC=F_60d_5m.json"), "5min", "cme")
    gcz = yahoo_bars(Y2 / "GCZ25.CMX_max_1d.json")
    print(f"  GCZ25.CMX ('Gold Dec 25', expired) served: granularity {gcz.attrs['meta'].get('dataGranularity')}, "
          f"{len(gcz)} rows {gcz.index[0]} -> {gcz.index[-1]}")


def yahoo_revisions():
    """Same Yahoo series fetched at different times: count dates whose close changed."""
    print("Yahoo revisions between fetches (close, common dates)")
    for old, new in (("NDX_chart_2026-12-03.json", "NDX_since1999_1d.json"),
                     ("GLD_chart_2026-12-07.json", "GLD_since1999_1d.json")):
        a = yahoo_bars(RAW / "yahoo" / old)["close"].dropna()
        b = yahoo_bars(Y1 / new)["close"].dropna()
        a.index, b.index = a.index.tz_convert(NY).date, b.index.tz_convert(NY).date
        a = a[~a.index.duplicated(keep="last")]
        b = b[~b.index.duplicated(keep="last")]
        c = a.index.intersection(b.index)[:-1]  # newest common date may have been running in the older file
        rel = (a[c] / b[c] - 1).abs()
        print(f"  {old} vs {new}: {len(c)} dates, changed {int((rel > 1e-9).sum())}, max rel {rel.max():.2e}")


def loader_checks():
    print("Shared loader research/foundation/series.py")
    for k, f in series.LOADERS.items():
        a, b = f(cut=True), f(cut=False)
        print(f"  {k}: cut=True rows {len(a)} last {a.index[-1] if len(a) else None}; cut=False rows {len(b)} "
              f"last {b.index[-1]}; ret NaN {int(b['ret'].isna().sum())}")
    exp = [e for e in series.quarterly_expiries(2026, 2026)]
    print(f"  third-Friday rule 2026 expiries: {[str(e) for e in exp]} (CME June 2026 last trade = 2026-06-18, "
          f"Juneteenth holiday on 2026-06-19)")
    nq = series.futures_daily("NQ=F", cut=False)
    sess = pd.Index(nq.index.tz_convert(NY).date)
    flagged = sess[series.roll_flags(sess)]
    print(f"  NQ=F flagged roll sessions in 2026: {[str(x) for x in flagged if x.year == 2026]}")
    s = pd.Series(nq["ret"].to_numpy(), index=sess)
    print(f"  NQ=F loader ret on 2026-06-17/18/22: "
          f"{[(str(x), round(s.get(x, np.nan), 5)) for x in pd.to_datetime(['2026-06-17', '2026-06-18', '2026-06-22']).date]}")


SECTIONS = {
    "btc": btc,
    "nq": lambda: futures_section("NQ=F", "^NDX", "NDX_1d", "MNQ=F"),
    "es": lambda: futures_section("ES=F", "^GSPC", "SPX_1d", "MES=F"),
    "gold": gold,
    "revisions": yahoo_revisions,
    "loader": loader_checks,
}


def contract_daily_vs_15m(run="20261208_1800"):
    """Dashboard single contracts (Yahoo): daily bar vs the same CME session built from 15m bars
    (session = 18:00 New York of the previous day -> 17:00). Only sessions ended before the 15m file's last bar."""
    print(f"Single-contract daily vs 15m (dashboard raw run {run})")
    base = RAW / "live" / "presession" / run
    for c in ("MNQZ26.CME", "MESZ26.CME"):
        d = drop_live_row(yahoo_bars(base / f"{c}_6mo_1d.json"), "1D").dropna(subset=["close"]) \
            if False else yahoo_bars(base / f"{c}_6mo_1d.json").dropna(subset=["close"])
        m = drop_live_row(yahoo_bars(base / f"{c}_60d_15m.json"), "15min").dropna(subset=["close"])
        sess = (m.index.tz_convert(NY) + pd.Timedelta(hours=6)).date
        g = m.groupby(sess).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"), n=("close", "size"))
        last_full = (m.index[-1].tz_convert(NY) + pd.Timedelta(hours=6)).date()
        g = g[(g.index > g.index[0]) & (g.index < last_full) & (g["n"] >= 80)]  # first session may be cut; 23 h = 92 bars
        dd = pd.DataFrame(d[["high", "low", "close"]].to_numpy(), index=d.index.tz_convert(NY).date, columns=["high", "low", "close"])
        j = g.join(dd, rsuffix="_d", how="inner").tail(30)
        diff = {k: int((j[k] != j[k + "_d"]).sum()) for k in ("high", "low", "close")}
        print(f"  {c}: last {len(j)} complete sessions; daily != 15m: {diff}; median |close diff| "
              f"{(j['close'] - j['close_d']).abs().median()}; examples {[(str(t), r.close, r.close_d) for t, r in j[j.close != j.close_d].head(3).iterrows()]}")
        vol = d["volume"]
        dup = vol[vol.duplicated(keep=False) & (vol > 0)]
        print(f"  {c}: daily volume values repeated on different dates: {len(dup)} rows {[(str(t.date()), v) for t, v in dup.tail(4).items()]}")


SECTIONS["contracts"] = contract_daily_vs_15m


def cash_vs_fred():
    """^NDX / ^GSPC (processed Yahoo) vs FRED NASDAQ100 / SP500 closes on common dates."""
    print("Cash index vs FRED (second source)")
    for name, fred in (("NDX_1d", "FRED_NASDAQ100_2026-12-07.csv"), ("SPX_1d", "FRED_SP500_2026-12-07.csv")):
        y = load(name, include_holdout=True)["close"]
        y.index = pd.DatetimeIndex(y.index.tz_convert(NY).date)
        f = pd.read_csv(CROSS / fred, index_col=0, parse_dates=True, na_values=".").iloc[:, 0].dropna()
        c = y.index.intersection(f.index)
        rel = (y[c] / f[c] - 1).abs()
        print(f"  {name} vs {fred}: {len(c)} common dates {c.min().date()} -> {c.max().date()}, "
              f"|rel diff| > 1e-4: {int((rel > 1e-4).sum())} (since 2010: {int((rel[c >= '2010-01-01'] > 1e-4).sum())}), max {rel.max():.2e} on {rel.idxmax().date()}")

    outer = json.loads(json.loads((RAW / "nasdaq" / "NDX_HistoryData_1999-2012_20261208T020410Z.json").read_bytes())["result"])
    rows = [x for ch in outer["chunks"] for x in json.loads(ch["body"])["aaData"]]
    off = pd.Series({pd.Timestamp(x["TradeDate"]): float(x["Value"]) for x in rows}).sort_index()
    y = load("NDX_1d", include_holdout=True)["close"]
    y.index = pd.DatetimeIndex(y.index.tz_convert(NY).date)
    c = y.index.intersection(off.index)
    rel = (y[c] / off[c] - 1).abs()
    print(f"  NDX_1d vs Nasdaq official HistoryData: {len(c)} common dates {c.min().date()} -> {c.max().date()}, "
          f"|rel diff| > 1e-4: {int((rel > 1e-4).sum())}, max {rel.max():.2e}; official dates missing in Yahoo "
          f"{len(off.index.difference(y.index))}")


SECTIONS["fred"] = cash_vs_fred

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--section", choices=list(SECTIONS))
    args = ap.parse_args()
    pd.set_option("display.width", 200)
    print(f"holdout cutoff {CUT}")
    for name, fn in SECTIONS.items():
        if args.section in (None, name):
            print()
            fn()
