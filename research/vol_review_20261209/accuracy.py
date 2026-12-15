"""Descriptive accuracy of the volatility forecast each dashboard page shows (research/notes/volatility_summary_20261209.md).

Reuses the saved article 15 v2 forecasts (no model is re-estimated). For each asset and period (validation, test =
opened holdout) of the page model:
- |r_t| / sigma_t quantiles, sigma_t = sqrt(h_t), h_t = forecast for day t made at the close of t-1;
- weekly realised vol / forecast: sqrt(sum r^2 over the week) / (sigma of the week's first day * sqrt(k)), k = days in the
  week -- the sigma*sqrt(k) scaling the page uses for multi-day moves;
- coverage of |r| < 1, 1.96, 2.576, 3.291 sigma;
- Mincer-Zarnowitz OLS r^2 = a + b h (slope, R^2); correlation of log weekly realised variance with log weekly forecast;
- mean r^2 in the top / bottom quintile of the forecast (ranking of calm vs stormy days).
Plus XAUUSDT (the page's gold series, session clock, short sample): EWMA94 vs RW30, QLIKE, DM, tail frequencies.
Logs one trial (strategy vol_review_20261209). Run once: python -m research.vol_review_20261209.accuracy
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.signals import volatility as vol
from research.article15 import data
from research.article15.run import ASSETS, TEST, kupiec, loss, qlike

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "research" / "article15" / "output" / "v2"
OUT = Path(__file__).parent / "output"
PAGE_MODEL = {"BTC": "EWMA94", "NQ": "GJR-N", "ES": "GJR-N", "GOLD": "EWMA94"}
LEVELS = (1.0, 1.96, 2.576, 3.291)
NOMINAL = {1.0: 0.6827, 1.96: 0.95, 2.576: 0.99, 3.291: 0.999}


def describe(r, h, week_len_min):
    """r: returns of day t; h: variance forecast for day t (same index, naive dates)."""
    s = np.sqrt(h)
    z = (r / s).abs()
    out = {"days": int(len(r)), "first": str(r.index[0].date()), "last": str(r.index[-1].date())}
    out["|r|/sigma p10 / median / p90"] = [round(float(z.quantile(q)), 3) for q in (0.1, 0.5, 0.9)]
    out["|r|/sigma max"] = round(float(z.max()), 2)
    out["coverage |r| < k sigma"] = {f"{k}": round(float((z < k).mean()), 4) for k in LEVELS}
    out["exceed ratio obs/nominal 2.576 / 3.291"] = [round(float((z > k).mean()) / (1 - NOMINAL[k]), 2) for k in (2.576, 3.291)]
    out["Kupiec p 2.576 / 3.291"] = [kupiec((z > 2.576).to_numpy(), 0.01), kupiec((z > 3.291).to_numpy(), 0.001)]
    x = (r ** 2).to_numpy()
    b, a = np.polyfit(h.to_numpy(), x, 1)
    out["MZ r2 = a + b h: a, b, R2"] = [float(a), round(float(b), 3), round(float(np.corrcoef(h, x)[0, 1] ** 2), 4)]
    out["mean r2 / mean h"] = round(float(x.mean() / h.mean()), 3)
    q = pd.qcut(h, 5, labels=False)
    top, bot = x[q.to_numpy() == 4].mean(), x[q.to_numpy() == 0].mean()
    out["mean r2 top / bottom forecast quintile"] = round(float(top / bot), 2)
    wk = pd.DataFrame({"r2": r ** 2, "h": h}).groupby(r.index.to_period("W-SUN"))
    w = pd.DataFrame({"rv": wk.r2.sum(), "k": wk.r2.size(), "h0": wk.h.first()})
    w = w[w.k >= week_len_min]
    ratio = np.sqrt(w.rv / (w.h0 * w.k))
    out["weeks"] = int(len(w))
    out["weekly vol / forecast p10 / median / p90"] = [round(float(ratio.quantile(q)), 3) for q in (0.1, 0.5, 0.9)]
    out["weekly vol / forecast share > 2"] = round(float((ratio > 2).mean()), 4)
    lw = np.log(w.rv[w.rv > 0])
    out["corr log weekly RV, log forecast"] = round(float(np.corrcoef(lw, np.log((w.h0 * w.k)[w.rv > 0]))[0, 1]), 3)
    return out


def assets_part():
    res = {}
    for asset, model in PAGE_MODEL.items():
        f = pd.read_csv(V2 / f"forecasts_{asset}.csv", index_col=0, parse_dates=True)
        res[asset] = {"model": model, "series": "GLD (proxy)" if asset == "GOLD" else asset}
        for name, period in (("validation", ASSETS[asset]["val"]), ("test (opened holdout)", TEST)):
            e = f.loc[period[0]:period[1], ["r", "x", model, "RW30"]].dropna(subset=["r", model, "RW30"])
            res[asset][name] = describe(e.r, e[model], 7 if asset == "BTC" else 3)
            if asset == "BTC":
                rv = e.x.dropna()
                hh = e.loc[rv.index, model]
                res[asset][name]["BTC: corr log daily 15m-RV, log forecast"] = round(float(np.corrcoef(np.log(rv[rv > 0]), np.log(hh[rv > 0]))[0, 1]), 3)
                res[asset][name]["BTC: mean RV / forecast"] = round(float(rv.mean() / hh.mean()), 3)
    return res


def xau_part():
    """XAUUSDT session clock (method C, as lab/live/presession.gold_sessions): one observation per Mon-Fri session,
    Monday = Sat + Sun + Mon UTC days. EWMA94 on session variance; RW30 = mean of the last 30 session variances."""
    d1, m15 = data.xau("1d"), data.xau("15m")
    cut = pd.Timestamp("2026-12-07", tz="UTC")                       # last closed day 2026-12-06, as article 15
    d1, m15 = d1[d1.index < cut], m15[m15.index < cut]
    r = vol.daily_returns(d1)
    dow = r.index.day_of_week
    session = r.index + pd.to_timedelta(np.select([dow == 5, dow == 6], [2, 1], 0), unit="D")
    v = (r ** 2).groupby(session).sum()
    rs = r.groupby(session).sum()
    days = r.groupby(session).size()
    rv15 = vol.realized_variance(m15).reindex(r.index)
    rv_s = rv15.groupby(session).apply(lambda x: x.sum() if x.notna().all() else np.nan)
    h = {"EWMA94": vol.ewma_variance(v, 0.94), "RW30": v.rolling(30).mean().shift(1)}
    full = days == np.where(days.index.day_of_week == 0, 3, 1)       # complete sessions only
    e = pd.DataFrame({"v": v, "r": rs, "rv": rv_s, **h})[full].dropna(subset=["v", "EWMA94", "RW30"])
    out = {"sessions": int(len(e)), "first": str(e.index[0].date()), "last": str(e.index[-1].date()),
           "label": "SHORT SAMPLE, descriptive only, inside the opened period"}
    for truth in ("v", "rv"):
        s = e.dropna(subset=[truth])
        L = {k: loss(s[truth].to_numpy(), s[k].to_numpy()) for k in h}
        gain, stat, p1 = vol.diebold_mariano(L["RW30"], L["EWMA94"], 5)
        out[f"truth {truth}"] = {"sessions": int(len(s)),
                                 "QLIKE EWMA94 / RW30": [qlike(s[truth].to_numpy(), s[k].to_numpy()) for k in ("EWMA94", "RW30")],
                                 "gain EWMA94 vs RW30": float(gain), "DM p (2-sided)": float(2 * min(p1, 1 - p1)),
                                 "mean truth/h EWMA94 / RW30": [float((s[truth] / s[k]).mean()) for k in ("EWMA94", "RW30")]}
    for k in h:
        z = (e.r / np.sqrt(e[k])).abs()
        out[k] = {"exceed 2.576 count / expected": [int((z > 2.576).sum()), round(0.01 * len(z), 2)],
                  "exceed 3.291 count / expected": [int((z > 3.291).sum()), round(0.001 * len(z), 2)],
                  "ratio 2.576 / 3.291": [round(float((z > 2.576).mean()) / 0.01, 2), round(float((z > 3.291).mean()) / 0.001, 2)],
                  "coverage |r| < k sigma": {f"{c}": round(float((z < c).mean()), 4) for c in LEVELS},
                  "|r|/sigma p10 / median / p90": [round(float(z.quantile(q)), 3) for q in (0.1, 0.5, 0.9)]}
    ew = e.EWMA94
    b, a = np.polyfit(ew.to_numpy(), e.v.to_numpy(), 1)
    out["EWMA94"]["MZ v = a + b h: b, R2"] = [round(float(b), 3), round(float(np.corrcoef(ew, e.v)[0, 1] ** 2), 4)]
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / "accuracy_20261209.json"
    if dest.exists():
        raise SystemExit(f"{dest} exists: not overwritten (this run logs a trial; run once)")
    files = [V2 / f"forecasts_{a}.csv" for a in PAGE_MODEL]
    res = {"assets": assets_part()}
    try:
        res["XAUUSDT"] = xau_part()
    except Exception as exc:                     # recorded, never hidden
        res["XAUUSDT"] = {"error": repr(exc)}
    dest.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    tid = log_trial({"strategy": "vol_review_20261209", "strategy_version": "0.1", "status": "ok" if "error" not in res["XAUUSDT"] else "partial",
                     "timeframe": "1d", "data_start": "2010-01-04", "data_end": "2026-12-06", "data_hash": data_hash(files),
                     "params": {"kind": "descriptive forecast accuracy, no model selection", "models": PAGE_MODEL,
                                "periods": {a: ASSETS[a]["val"] for a in PAGE_MODEL}, "test": TEST,
                                "xau": "EWMA94 vs RW30 session clock, 2025-12-11 -> 2026-12-06"},
                     "costs": {"note": "no trading, no costs"}, "gross": "", "net": "",
                     "other": {"output": str(dest.relative_to(ROOT))}})
    print(tid)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
