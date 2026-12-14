"""Dukascopy CFD audit on the months present in data/raw/dukascopy/reset_20261209. Run: python -m research.foundation.dukascopy_audit"""
import json
import os

import numpy as np
import pandas as pd


from lab.data.qqq import parse_yahoo  # noqa
from lab.data.store import holdout_start  # noqa
from lab.data import yahoo_collect as yc  # noqa
from research.foundation import dukascopy as dk  # noqa
from research.foundation.series import cash_index  # noqa

NY = "America/New_York"
CUT = holdout_start()
CASH = {"USATECHIDXUSD": "NDX", "USA500IDXUSD": "SPX"}
FUT = {"USATECHIDXUSD": "NQ=F", "USA500IDXUSD": "ES=F"}
pd.set_option("display.width", 200)


def raw_months(symbol, side):
    m = pd.read_csv(dk.RAW / "manifest.csv", dtype={"http_status": str})
    return m[(m.symbol == symbol) & (m.side == side) & (m.http_status == "200")]["month"].tolist()


def run_lengths(x):
    same = np.r_[False, x[1:] == x[:-1]]
    runs, cur = [], 0
    for s in same:
        cur = cur + 1 if s else 0
        if cur == 0 and runs and runs[-1] > 0:
            pass
        runs.append(cur)
    return np.array(runs)


for sym in dk.SYMBOLS:
    H = {}
    for side in ("BID", "ASK"):
        h = dk.load_hourly(sym, side)
        if h.empty:
            continue
        H[side] = h
        raw = pd.concat([dk.decode_candles((dk.RAW / dk.month_path(sym, side, pd.Timestamp(mm, tz="UTC"))).read_bytes(),
                                           pd.Timestamp(mm, tz="UTC")) for mm in raw_months(sym, side)])
        bad = ((h.high < h[["open", "close"]].max(axis=1)) | (h.low > h[["open", "close"]].min(axis=1))
               | (h[["open", "high", "low", "close"]] <= 0).any(axis=1))
        runs = run_lengths(h.close.to_numpy())
        print(f"\n== {sym} {side}: months {raw_months(sym, side)}; raw records {len(raw)}, kept {len(h)}, "
              f"attrs {h.attrs}; first {h.index.min()} last {h.index.max()}; invalid OHLC {int(bad.sum())}; "
              f"zero-volume kept {int((h.volume == 0).sum())}; longest run of equal consecutive closes {runs.max()} bars")
        loc = h.index.tz_convert(NY)
        prof = pd.Series(1, index=loc).groupby([loc.dayofweek, loc.hour]).size().unstack(0).fillna(0).astype(int)
        print("active bars by NY hour (rows) x weekday Mon=0 (cols):")
        print(prof.T.to_string())
    if "BID" in H and "ASK" in H:
        j = H["BID"][["close"]].join(H["ASK"][["close"]], lsuffix="_b", rsuffix="_a", how="inner")
        j["spread_bp"] = (j.close_a - j.close_b) / j.close_b * 1e4
        j["spread_pt"] = j.close_a - j.close_b
        loc = j.index.tz_convert(NY)
        j["cash"] = ((loc.hour > 9) | ((loc.hour == 9))) & (loc.hour < 16) & (loc.dayofweek < 5)
        print(f"spread (ASK-BID close) by year x session, bp quantiles 5/50/95, n; negative spreads "
              f"{int((j.spread_pt < 0).sum())}")
        print(j.groupby([j.index.year, "cash"])["spread_bp"].describe(percentiles=[.05, .5, .95])[
            ["count", "5%", "50%", "95%", "max"]].round(2).to_string())
        print("median spread pt by NY hour:", j.groupby(loc.hour)["spread_pt"].median().round(2).to_dict())
    if "BID" not in H:
        continue
    h = H["BID"]
    # vs cash index daily, pre-cutoff
    d = dk.daily_from_hourly(h)
    c = cash_index(CASH[sym], cut=True)
    jd = d[["close"]].join(c[["close"]].rename(columns={"close": "cash"}), how="inner")
    jd["diff_bp"] = (jd.close / jd.cash - 1) * 1e4
    jd["r_cfd"], jd["r_cash"] = np.log(jd.close).diff(), np.log(jd.cash).diff()
    contiguous = jd.index.to_series().diff() < pd.Timedelta(days=5)
    jr = jd[contiguous]
    print(f"\nvs ^{CASH[sym]} 16:00 NY close (pre-cutoff): days {len(jd)}; CFD BID - cash bp by year:")
    print(jd.groupby(jd.index.year)["diff_bp"].describe(percentiles=[.5])[["count", "mean", "50%", "min", "max"]].round(1).to_string())
    print("daily log-return corr by year:", jr.groupby(jr.index.year).apply(lambda g: round(g.r_cfd.corr(g.r_cash), 4)).to_dict(),
          "sd of return diff bp:", round((jr.r_cfd - jr.r_cash).std() * 1e4, 1))
    # vs Yahoo futures 1h
    path = f"data/raw/yahoo/agent1_20261209/{FUT[sym]}_730d_1h.json"
    fut = yc.closed_only(yc.parse_intraday(json.load(open(path))), "1h",
                         pd.Timestamp(os.path.getmtime(path), unit="s", tz="UTC"))
    store = f"data/processed/yahoo_collect/{FUT[sym]}_1h.parquet"
    fut = pd.concat([fut, pd.read_parquet(store)[fut.columns]]).pipe(lambda x: x[~x.index.duplicated()]).sort_index()
    jf = h[["close"]].join(fut[["close"]].rename(columns={"close": "fut"}), how="inner")
    if jf.empty:
        print("no overlap with Yahoo futures 1h")
        continue
    jf["basis_bp"] = (jf.fut / jf.close - 1) * 1e4
    step = jf.index.to_series().diff() == pd.Timedelta(hours=1)
    jf["r_c"], jf["r_f"] = np.log(jf.close).diff(), np.log(jf.fut).diff()
    jf = jf.assign(ok=step)
    loc = jf.index.tz_convert(NY)
    jf["sess"] = np.where((loc.hour >= 9) & (loc.hour < 16), "NYcash(09-15 open)", "overnight")
    jf["period"] = np.where(jf.index < CUT, "pre-cutoff", "post-cutoff")
    print(f"\nvs {FUT[sym]} Yahoo 1h: overlap bars {len(jf)}")
    for (p, s), g in jf[jf.ok].groupby(["period", "sess"]):
        print(f"  {p:11s} {s:18s} n={len(g):5d} hourly ret corr={g.r_c.corr(g.r_f):.4f} sd(diff)={((g.r_c - g.r_f).std() * 1e4):.1f}bp")
    for p, g in jf.groupby("period"):
        m = g.groupby(g.index.to_period("M").astype(str))["basis_bp"].median().round(1).to_dict()
        print(f"  basis fut/CFD-1 median by month ({p}):", m)
    # basis vs days to the front-contract expiry: a cash-tracking CFD gives basis -> ~0 at expiry
    from research.foundation.series import quarterly_expiries
    exp = pd.DatetimeIndex([pd.Timestamp(e) for e in quarterly_expiries(2024, 2027)]).tz_localize(NY) + pd.Timedelta(hours=9, minutes=30)
    nxt = exp[np.searchsorted(exp, jf.index.tz_convert(NY))]
    jf["days_to_exp"] = (nxt - jf.index.tz_convert(NY)).days
    b = jf.groupby(pd.cut(jf.days_to_exp, [-1, 3, 10, 30, 60, 100]), observed=True)["basis_bp"].median().round(1)
    print("  basis median by days to front expiry:", b.to_dict())
