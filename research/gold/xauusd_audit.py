"""Dukascopy XAUUSD (spot gold CFD quotes, BID/ASK hourly) audit and comparison with Binance XAUUSDT.

XAUUSD here is Dukascopy's OTC spot quote, not the XAUUSDT perpetual: different venue, quote currency (USD vs USDT),
no funding, a daily maintenance break and weekend closure. The two are compared, never concatenated.

Run: python -m research.gold.xauusd_audit
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import holdout_start
from research.foundation import dukascopy, series

RAW = dukascopy.ROOT / "data" / "raw" / "dukascopy" / "xauusd_20261209"
OUT = Path(__file__).parent / "output"
MIN_VOL_DAYS, GJR_MIN_DAYS, MIN_MOM_YEARS = 500, 750, 5
PLACEHOLDER_BELOW = 250.0   # foundation rules (volatility N, GJR first fit, momentum)


def daily_utc(h):
    """UTC-day bars from hourly BID (close = last hourly close of the UTC day), close_time = next 00:00 UTC.
    Comparable to XAUUSDT's UTC-day bars; weekend days without quotes have no row."""
    day = h.index.floor("D")
    g = h.groupby(day)
    d = pd.DataFrame({"close": g["close"].last(), "n_bars": g.size()})
    d.index = (d.index + pd.Timedelta(days=1)).rename("close_time")
    return d


def contiguous_start(months, last):
    """First month of the unbroken run of downloaded months that ends at `last` (YYYY-MM); None if `last` is missing.
    Requirements are judged on this run only: sampled, non-adjacent months are not a usable history."""
    if last not in months:
        return None
    m = pd.Period(last, "M")
    while str(m - 1) in months:
        m -= 1
    return str(m)


def integrity(h):
    r = np.log(h["close"]).diff()
    return {"high_lt_low": int((h["high"] < h["low"]).sum()),
            "close_outside_range": int(((h["close"] > h["high"]) | (h["close"] < h["low"])).sum()),
            "abs_hourly_ret_gt_5pct": int((r.abs() > 0.05).sum()),
            "largest_abs_hourly_ret": float(r.abs().max())}


def gaps(h):
    """Gaps between consecutive bars on Mon-Thu (no weekend inside), longer than the 1-2 h daily break."""
    t = h.index.to_series()
    d = t.diff()
    weekday = t.dt.dayofweek.between(0, 3) & (t.dt.dayofweek == t.shift().dt.dayofweek.fillna(-1))
    long = d[(d > pd.Timedelta(hours=2)) & weekday]
    return {"midweek_gaps_gt_2h": int(len(long)), "largest_midweek_gap_h": float(long.max() / pd.Timedelta(hours=1)) if len(long) else 0.0,
            "worst_examples": [str(x) for x in long.sort_values().index[-5:]]}


def main():
    OUT.mkdir(exist_ok=True)
    bid = dukascopy.load_hourly("XAUUSD", "BID", RAW)
    ask = dukascopy.load_hourly("XAUUSD", "ASK", RAW)
    # 2003 files hold a single placeholder quote (1.25 USD); gold never traded below 250 USD in the feed's era
    placeholder = {"bid": int((bid["close"] < PLACEHOLDER_BELOW).sum()), "ask": int((ask["close"] < PLACEHOLDER_BELOW).sum())}
    bid, ask = bid[bid["close"] >= PLACEHOLDER_BELOW], ask[ask["close"] >= PLACEHOLDER_BELOW]
    m = pd.read_csv(RAW / "manifest.csv", dtype={"http_status": str})
    res = {"manifest": {side: {"files_ok": int(((g["http_status"] == "200") & (g["bytes"] > 0)).sum()),
                               "months_requested": int(g["month"].nunique()),
                               "status_counts": g["http_status"].value_counts().to_dict(),
                               "first_month_ok": g.loc[g["bytes"] > 100, "month"].min(),
                               "last_month_ok": g.loc[g["bytes"] > 100, "month"].max()}
                        for side, g in m.groupby("side")},
           "placeholder_bars_dropped": placeholder,
           "bid": {"bars": len(bid), "first": str(bid.index.min()), "last": str(bid.index.max()), **bid.attrs,
                   **integrity(bid), **gaps(bid)}}
    wk_open = bid.index[bid.index.to_series().diff() > pd.Timedelta(hours=24)]
    res["bid"]["week_open_hour_utc_counts"] = pd.Series(wk_open.hour).value_counts().sort_index().to_dict()
    if len(ask):
        j = bid[["close"]].join(ask[["close"]], lsuffix="_bid", rsuffix="_ask", how="inner")
        spread = j["close_ask"] - j["close_bid"]
        res["ask"] = {"bars": len(ask), **integrity(ask)}
        res["spread_usd"] = {"common_hours": len(j), "median": float(spread.median()), "p99": float(spread.quantile(0.99)),
                             "negative": int((spread < 0).sum()),
                             "median_rel_bp": float((spread / j["close_bid"]).median() * 1e4)}
    d = daily_utc(bid)
    cut = holdout_start()
    ok = m[(m["side"] == "BID") & (m["http_status"] == "200") & (m["bytes"] > 100)]["month"]
    run_start = contiguous_start(set(ok), (cut - pd.Timedelta(days=1)).strftime("%Y-%m"))
    pre = d[(d.index <= cut) & (d.index >= pd.Timestamp(run_start + "-01", tz="UTC"))] if run_start else d.iloc[:0]
    res["daily"] = {"days": len(d), "contiguous_pre_cutoff_run_start": run_start, "pre_cutoff_days": len(pre), "pre_cutoff_years": round(len(pre) / 260, 1),
                    "first": str(d.index.min()), "last": str(d.index.max())}
    x = series.xauusdt_perp()
    both = pd.concat([d["close"].rename("xauusd_bid"), x["close"].rename("xauusdt")], axis=1, join="inner").dropna()
    rr = np.log(both).diff().dropna()
    res["vs_xauusdt"] = {"common_days": len(both), "first": str(both.index.min()) if len(both) else None,
                         "daily_ret_corr": float(rr.corr().iloc[0, 1]) if len(rr) > 2 else None,
                         "ret_diff_std": float((rr["xauusdt"] - rr["xauusd_bid"]).std()) if len(rr) > 2 else None,
                         "level_premium_median": float((both["xauusdt"] / both["xauusd_bid"] - 1).median()) if len(both) else None}
    res["requirements"] = {
        "volatility_N_ge_500_pre_cutoff": len(pre) >= MIN_VOL_DAYS,
        "gjr_750_pre_cutoff": len(pre) >= GJR_MIN_DAYS,
        "momentum_ge_5y_pre_cutoff": len(pre) >= MIN_MOM_YEARS * 260,
        "note": "counted on the unbroken run of downloaded BID months ending at the cutoff month",
    }
    (OUT / "xauusd_audit.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
