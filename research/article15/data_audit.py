"""Data audit per asset for research/asset_data_model_review.md (sections B, C, G). Read-only: reports, never fixes.

Run: python -m research.article15.data_audit  -> research/article15/output/data_audit.json (+ printed summary)
Cross-checks use a DIFFERENT provider for each asset (same-provider endpoints are not independent):
BTC Binance perp vs Coinbase BTC-USD spot; NQ Yahoo ^NDX vs FRED NASDAQ100; ES Yahoo ^GSPC vs FRED SP500;
GOLD Binance XAUUSDT vs Kraken PAXGUSD (both 24/7, UTC days) and vs GLD (NYSE sessions, different instrument).
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.quality import check_candles
from lab.data.store import PROCESSED, load
from lab.data.us_calendar import NYSE_HOLIDAYS
from research.article15 import data
from research.article15.run import LAST_DAY, OUT

NY = "America/New_York"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def issues(df, freq=None):
    i = check_candles(df, freq)
    return {k: int(v) for k, v in i.check.value_counts().items()} if len(i) else {}


def compare(a, b, names):
    """Same-day closes from two providers: coverage, level ratio and daily log-return difference."""
    j = pd.DataFrame({names[0]: a, names[1]: b})
    both = j.dropna()
    ra, rb = np.log(both).diff().dropna().T.to_numpy()
    rel = (both.iloc[:, 0] / both.iloc[:, 1] - 1).abs()
    d = np.abs(ra - rb)
    return {"common_days": len(both), f"only_{names[0]}": int(j[names[1]].isna().sum()), f"only_{names[1]}": int(j[names[0]].isna().sum()),
            "first": str(both.index[0]), "last": str(both.index[-1]),
            "median_abs_level_diff_pct": float(rel.median() * 100), "max_abs_level_diff_pct": float(rel.max() * 100),
            "return_corr": float(np.corrcoef(ra, rb)[0, 1]), "median_abs_return_diff_bp": float(np.median(d) * 1e4),
            "days_return_diff_gt_50bp": int((d > 0.005).sum()),
            "worst_days": {str(k): round(float(v) * 1e4, 1) for k, v in
                           pd.Series(d, index=both.index[1:]).sort_values().tail(3).items()}}


def ny_dates(idx):
    return pd.Index(idx.tz_convert(NY).date)


def weekday_gaps(dates):
    """Weekdays without a bar between first and last date; split into known NYSE holidays (2026-27 list) and others."""
    days = pd.DatetimeIndex(sorted(set(dates)))
    missing = pd.bdate_range(days.min(), days.max()).difference(days)
    known = [d.date() for d in missing if d.date() in NYSE_HOLIDAYS]
    unexplained_2026 = [str(d.date()) for d in missing if d.year >= 2026 and d.date() not in NYSE_HOLIDAYS]
    per_year = pd.Series(1, index=missing.year).groupby(level=0).sum()
    return {"weekdays_without_bar": len(missing), "per_year_min_max": [int(per_year.min()), int(per_year.max())],
            "known_holidays_2026_27": len(known), "unexplained_2026": unexplained_2026}


def main():
    out = {}
    # ---- BTC
    d1, m15 = load("BTCUSDT_last_1d", include_holdout=True), load("BTCUSDT_last_15m", include_holdout=True)
    cb = data.coinbase_btc()
    cut = pd.Timestamp(LAST_DAY, tz="UTC")
    out["BTC"] = {"processed_1d": {"rows": len(d1), "first": str(d1.index[0]), "last": str(d1.index[-1]), "issues": issues(d1, "1D")},
                  "processed_15m": {"rows": len(m15), "first": str(m15.index[0]), "last": str(m15.index[-1]),
                                    "expected_rows": len(pd.date_range(m15.index[0], m15.index[-1], freq="15min")),
                                    "issues": issues(m15, "15min"),
                                    "days_with_<96_bars": int((m15.groupby(m15.index.floor("D")).size() < 96).sum())},
                  "vs_coinbase_spot": compare(d1.close[d1.index <= cut], cb.close[cb.index <= cut], ("binance_perp", "coinbase_spot"))}
    # ---- NQ / ES cash indices
    for asset, name, fred_id in (("NQ", "NDX_1d", "NASDAQ100"), ("ES", "SPX_1d", "SP500")):
        px = load(name, include_holdout=True)
        c = px.close
        zero = c[np.log(c).diff() == 0]
        fr = data.fred(fred_id)
        y = pd.Series(c.to_numpy(), index=ny_dates(c.index))
        y = y[y.index <= pd.Timestamp(LAST_DAY).date()]
        fr = fr[fr.index <= pd.Timestamp(LAST_DAY).date()]
        out[asset] = {"processed_1d": {"rows": len(px), "first": str(px.index[0]), "last": str(px.index[-1]),
                                       "close_time_of_day_NY": px.index.tz_convert(NY).strftime("%H:%M").value_counts().to_dict(),
                                       "issues": issues(px), **weekday_gaps(ny_dates(px.index))},
                      "zero_return_days": [str(t.date()) for t in zero.index],
                      "vs_fred": compare(y, fr, ("yahoo", "fred"))}
    # ---- GOLD
    xau = data.xau("1d")
    xau = xau[xau.index < pd.Timestamp("2026-12-07", tz="UTC")]
    x15 = data.xau("15m")
    x15 = x15[x15.index < pd.Timestamp("2026-12-07", tz="UTC")]
    kp = data.kraken_paxg()
    kp = kp[kp.index < pd.Timestamp("2026-12-07", tz="UTC")]
    gld = data.gld()[0]
    gld = gld[gld.index.tz_convert(NY).normalize().tz_localize(None) <= LAST_DAY]
    g = pd.Series(gld.close.to_numpy(), index=ny_dates(gld.index))
    xu = pd.Series(xau.close.to_numpy(), index=pd.Index(xau.index.date))
    out["GOLD"] = {"xauusdt_1d": {"rows": len(xau), "first": str(xau.index[0]), "last": str(xau.index[-1]), "issues": issues(xau, "1D")},
                   "xauusdt_15m": {"rows": len(x15), "first": str(x15.index[0]), "last": str(x15.index[-1]),
                                   "expected_rows": len(pd.date_range(x15.index[0], x15.index[-1], freq="15min")),
                                   "issues": issues(x15, "15min"),
                                   "days_with_<96_bars": int((x15.groupby(x15.index.floor("D")).size() < 96).sum())},
                   "gld_1d": {"rows": len(gld), "first": str(gld.index[0]), "last": str(gld.index[-1]), "issues": issues(gld),
                              **weekday_gaps(ny_dates(gld.index))},
                   "xauusdt_vs_kraken_paxg": compare(xau.close, kp.close, ("xauusdt", "paxgusd")),
                   "xauusdt_vs_gld_weekdays": compare(xu, g, ("xauusdt_utc", "gld_ny_close"))}
    # ---- raw file hashes
    files = {"BTCUSDT_last_1d": PROCESSED / "BTCUSDT_last_1d.parquet", "BTCUSDT_last_15m": PROCESSED / "BTCUSDT_last_15m.parquet",
             "NDX_1d": PROCESSED / "NDX_1d.parquet", "SPX_1d": PROCESSED / "SPX_1d.parquet"}
    raw = data.RAW
    for p in sorted((raw / "yahoo").glob("GLD_chart_*.json")) + sorted((raw / "crosscheck").glob("*")) \
            + sorted((raw / "binance_api" / "article15").glob("*XAUUSDT*")) + sorted((raw / "yahoo").glob("*_chart_2026-12-05.json")):
        files[str(p.relative_to(data.ROOT))] = p
    out["sha256"] = {k: sha(v) for k, v in files.items()}
    (OUT / "data_audit.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "sha256"}, indent=1, default=str))
    print("hashed files:", len(out["sha256"]))


if __name__ == "__main__":
    main()
