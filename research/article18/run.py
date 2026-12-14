"""Article 18: board models on QQQUSDT and XAUUSDT, BTC volatility around US releases (design.md, declared first).

Run: python -m research.article18.run   -> research/article18/output/{XAUUSDT,QQQUSDT,events}.json, trials logged.
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import trials
from lab.data.store import PROCESSED, load
from lab.live import state
from research.article17 import run as a17

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
EVENTS = HERE.parent / "calendar" / "us_macro_events.csv"
STRATEGY, VERSION = "a18_board_more_assets", "1.0"
MIN_HISTORY, CAL_MIN_DAYS, POOL_MIN_DAYS = "90D", 60, 60
RELEASE_NY = {"CPI": (8, 30), "NFP": (8, 30), "FOMC": (14, 0)}
BTC_EVAL = (pd.Timestamp("2022-01-01", tz="UTC"), pd.Timestamp("2025-12-03", tz="UTC"))


def event_times(path=EVENTS):
    """UTC timestamp of each release (New York local time converted with its daylight-saving rules)."""
    ev = pd.read_csv(path)
    hm = ev.event.map(RELEASE_NY)
    local = pd.to_datetime(ev.date) + pd.to_timedelta([h for h, _ in hm], unit="h") + pd.to_timedelta([m for _, m in hm], unit="m")
    ev["utc"] = local.dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    return ev


def insufficient(row, hours):
    """Fewer than 30 non-overlapping windows between the first and last origin."""
    span = (pd.Timestamp(row["last"]) - pd.Timestamp(row["first"])) / pd.Timedelta(hours=hours)
    return span < 30


def symbol_study(sym, log=True):
    t0 = time.time()
    bars = load(f"{sym}_last_15m", include_holdout=True)[["open", "high", "low", "close"]]
    r, tables, p, v, dvar = state.build_model(bars, min_history=MIN_HISTORY)
    of = state.origin_frame(v, dvar, bars.index[bars.index.minute == 0])
    start = min(tables)                                           # first month with a profile
    mask = np.asarray(of.index >= start)
    vol = a17.volatility(bars, of, tables, mask, cal_min_days=CAL_MIN_DAYS)
    mc = a17.montecarlo(bars, r, v, p, tables, start, bars.index[-1], min_pool_days=POOL_MIN_DAYS)
    for h, row in vol.items():
        row["insufficient"] = bool(insufficient(row, state.H_BARS[h] / 4))
        if h in mc:
            mc[h]["insufficient"] = row["insufficient"]
    res = {"symbol": sym, "first_bar": str(bars.index[0]), "last_bar": str(bars.index[-1]), "profile_from": str(start),
           "sessions": a17.sessions(r[r.index >= bars.index[-1] - pd.Timedelta("365D")]),
           "volatility": vol, "montecarlo": mc, "seconds": round(time.time() - t0)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{sym}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    if log:
        base = {"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                "data_start": str(bars.index[0].date()), "data_end": str(bars.index[-1].date()),
                "data_hash": trials.data_hash([PROCESSED / f"{sym}_last_15m.parquet"]), "costs": {}}
        period = {"symbol": sym, "period": "post_cutoff_exploratory", "min_history": MIN_HISTORY}
        ids = [trials.log_trial({**base, "params": {"family": "volatility_horizons", "tests": 6, **period},
                                 "other": {h: {"p_holm": x["dm_B_vs_A"]["p_holm"], "z2_B_cal": x["mean_z2"]["B_cal"]["mean"],
                                               "insufficient": x["insufficient"]} for h, x in vol.items()}}),
               trials.log_trial({**base, "params": {"family": "fhs_montecarlo", "horizons": len(mc), **period, "paths": 1000},
                                 "other": {h: {"coverage": x["coverage"], "kupiec_p": x["kupiec_p"]} for h, x in mc.items()}})]
        print(sym, "trials", ids, flush=True)
    return res


def ratio_ci(num, den, n_boot=2000, seed=18):
    """mean(num) / mean(den) over matched event rows; percentile CI from resampling events."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(num), (n_boot, len(num)))
    boot = num[idx].mean(1) / den[idx].mean(1)
    return float(num.mean() / den.mean()), float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))


def event_study(log=True):
    bars = load("BTCUSDT_last_15m")
    bars = bars[(bars.index >= BTC_EVAL[0]) & (bars.index < BTC_EVAL[1])]
    r2 = (np.log(bars.close).diff() ** 2)
    rv16 = r2[::-1].rolling(16).sum()[::-1]                      # sum of r^2 of this bar and the next 15
    ev = event_times()
    ev = ev[(ev.utc >= BTC_EVAL[0]) & (ev.utc < BTC_EVAL[1] - pd.Timedelta("1D"))]
    event_days = set(ev.utc.dt.normalize())
    weekday = bars.index.day_of_week < 5
    quiet = weekday & ~bars.index.normalize().isin(list(event_days))
    tod = bars.index.hour * 4 + bars.index.minute // 15
    base_r2 = pd.Series(r2[quiet].to_numpy()).groupby(tod[quiet]).mean()
    base_rv = pd.Series(rv16[quiet].to_numpy()).groupby(tod[quiet]).mean()
    out = {}
    for name, g in ev.groupby("event"):
        g = g[g.utc.isin(bars.index)]
        slot = g.utc.dt.hour * 4 + g.utc.dt.minute // 15
        num1, den1 = r2.reindex(g.utc).to_numpy(), base_r2.reindex(slot).to_numpy()
        num4, den4 = rv16.reindex(g.utc).to_numpy(), base_rv.reindex(slot).to_numpy()
        ok = ~np.isnan(num1) & ~np.isnan(num4)
        m1, l1, h1 = ratio_ci(num1[ok], den1[ok])
        m4, l4, h4 = ratio_ci(num4[ok], den4[ok])
        out[name] = {"events": int(ok.sum()), "first_15m": {"ratio": m1, "ci": [l1, h1]}, "next_4h": {"ratio": m4, "ci": [l4, h4]},
                     "sigma_ratio_15m": float(np.sqrt(m1)), "sigma_ratio_4h": float(np.sqrt(m4))}
    res = {"sample": [str(BTC_EVAL[0]), str(BTC_EVAL[1])], "events": out,
           "note": "variance ratio vs the same UTC slot on weekdays without CPI, NFP or FOMC"}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "events.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    if log:
        tid = trials.log_trial({"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                                "data_start": str(BTC_EVAL[0].date()), "data_end": "2025-12-02",
                                "data_hash": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet", EVENTS]), "costs": {},
                                "params": {"family": "us_event_volatility", "events": ["CPI", "NFP", "FOMC"], "period": "evaluation"},
                                "other": {k: {"r15": x["first_15m"]["ratio"], "r4h": x["next_4h"]["ratio"]} for k, x in out.items()}})
        print("events trial", tid, flush=True)
    return res


def main():
    for sym in ("XAUUSDT", "QQQUSDT"):
        symbol_study(sym)
    event_study()


if __name__ == "__main__":
    main()
