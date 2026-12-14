"""Exploratory stage of the momentum lookback study (research/momentum_lookback/design.md). Logs one trial per asset.
Run: python -m research.momentum_lookback.explore
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import log_trial
from lab.data.store import load
from research.momentum_lookback import lib

OUT = Path(__file__).parent / "output"
LOOKBACKS = [2, 5, 10, 14, 20, 40, 65, 90, 130, 180, 250]
HORIZONS = [5, 10, 20, 40]
ASSETS = {"BTC": ("BTCUSDT_last_1d", 0.0006, 365), "ETH": ("ETHUSDT_last_1d", 0.0006, 365),
          "SOL": ("SOLUSDT_last_1d", 0.0006, 365), "NDX": ("NDX_1d", 0.0002, 252), "SPX": ("SPX_1d", 0.0002, 252)}
PERIODS = {"crypto": [("2021-01-01", "2022-12-31"), ("2023-01-01", "2025-12-02")],
           "index": [("1999-01-01", "2007-12-31"), ("2008-01-01", "2015-12-31"), ("2016-01-01", "2025-12-02")]}


def spreads(close, start=None, end=None):
    rows = []
    for n in LOOKBACKS:
        m = lib.mom(close, n)
        for h in HORIZONS:
            y = lib.fwd(close, h)
            sel = slice(start, end)
            r = lib.sign_slope(m.loc[sel], y.loc[sel], lag=h)
            rows.append({"lookback": n, "h": h, **r})
    return pd.DataFrame(rows)


def long_flat(close, cost, periods_per_year):
    """Long when m_n > 0 at close t, held over close t+1 -> t+2 (one day skipped); NET of trading costs only."""
    r = np.log(close).diff()
    out = {}
    bh = r.shift(-2).dropna()
    out["buy&hold"] = {"sharpe": float(bh.mean() / bh.std() * np.sqrt(periods_per_year)), "exposure": 1.0}
    for n in LOOKBACKS:
        pos = (lib.mom(close, n) > 0).astype(float).where(lib.mom(close, n).notna())
        ret = (pos * r.shift(-2) - cost * pos.diff().abs()).dropna()
        out[n] = {"sharpe": float(ret.mean() / ret.std() * np.sqrt(periods_per_year)), "exposure": float(pos.mean()),
                  "trades_per_year": float(pos.diff().abs().sum() / len(pos) * periods_per_year / 2)}
    return out


def events_table(close, short=14, long=130, back=20):
    sig = lib.sigma_next(close)
    ms, ml = lib.mom(close, short), lib.mom(close, long)
    groups = {"rally in downtrend (event)": lib.cross_up_events(ms, ml),
              "pullback end in uptrend (event)": lib.cross_up_events(ms, -ml),
              "all days m130<0": close.index[ml < 0], "all days": close.index[ml.notna()]}
    low = lib.new_low_within(close, 40, back=back)
    rows = []
    for g, idx in groups.items():
        for h in HORIZONS:
            y = lib.fwd(close, h).reindex(idx)
            cls = lib.classify(y, sig.reindex(idx), h).dropna()
            dd, ru = lib.path_extremes(close, h)
            ok = y.dropna()
            n = len(ok)
            k_up = int((ok > 0).sum())
            rows.append({"group": g, "h": h, "n": n, "mean fwd": ok.mean(), "median fwd": ok.median(),
                         "P(up)": k_up / n if n else np.nan, "P(up) CI": lib.wilson(k_up, n),
                         "P(DOWN)": (cls == "DOWN").mean(), "P(FLAT)": (cls == "FLAT").mean(),
                         "P(UP)": (cls == "UP").mean(), "median maxDD": dd.reindex(ok.index).median(),
                         "median runup": ru.reindex(ok.index).median()})
        nl = low.reindex(idx).dropna()
        rows[-1]["P(new low within 40d)"] = nl.mean() if len(nl) else np.nan
        rows[-1]["new low CI"] = lib.wilson(int(nl.sum()), len(nl))
    return pd.DataFrame(rows), groups["rally in downtrend (event)"]


def event_split(close, events, short=14, mid=65):
    """Within rally-in-downtrend events: does the state at t (m65 sign, z of m14) separate outcomes at 40d?"""
    sig = lib.sigma_next(close)
    z14 = lib.mom(close, short) / (sig * np.sqrt(short))
    m65 = lib.mom(close, mid)
    y = lib.fwd(close, 40)
    low = lib.new_low_within(close, 40)
    df = pd.DataFrame({"m65>0": m65 > 0, "z14": z14, "fwd40": y, "new_low": low}).reindex(events).dropna()
    out = {}
    for name, g in df.groupby("m65>0"):
        out[f"m65>0={name}"] = {"n": len(g), "mean fwd40": g.fwd40.mean(), "P(up40)": (g.fwd40 > 0).mean(),
                                "P(new low)": g.new_low.astype(float).mean()}
    if len(df) >= 8:
        hi = df.z14 >= df.z14.median()
        for name, g in df.groupby(hi):
            out[f"z14 {'high' if name else 'low'} half"] = {"n": len(g), "mean fwd40": g.fwd40.mean(),
                                                           "P(up40)": (g.fwd40 > 0).mean(),
                                                           "P(new low)": g.new_low.astype(float).mean()}
    return out


def sideways(close, n=65, h=20):
    sig = lib.sigma_next(close)
    z = lib.mom(close, n) / (sig * np.sqrt(n))
    y = lib.fwd(close, h).abs()
    r = np.log(close).diff()
    rv = np.sqrt((r ** 2).rolling(h).sum().shift(-(h + 1)))
    side = z.abs() < 0.5
    return {k: {"share of days": float(m.mean()), "mean |fwd20|": float(y[m].mean()), "mean fwd RV20": float(rv[m].mean()),
                "mean sigma*sqrt(20)": float((sig * np.sqrt(h))[m].mean())}
            for k, m in (("sideways |z65|<0.5", side & z.notna()), ("trending", ~side & z.notna()))}


def run_asset(name):
    file, cost, ppy = ASSETS[name]
    d = load(file)
    close = d.close
    kind = "crypto" if ppy == 365 else "index"
    full = spreads(close)
    sub = {f"{a}..{b}": spreads(close, a, b) for a, b in PERIODS[kind]}
    ev, events = events_table(close)
    res = {"asset": name, "data": [str(close.index[0]), str(close.index[-1])], "days": len(close),
           "spreads": full.to_dict("records"), "spreads by period": {k: v.to_dict("records") for k, v in sub.items()},
           "long/flat NET of trading costs": long_flat(close, cost, ppy), "events": ev.to_dict("records"),
           "event split": event_split(close, events), "event dates": [str(t.date()) for t in events],
           "sideways": sideways(close)}
    tid = log_trial({"utc_time": pd.Timestamp.now(tz="UTC").isoformat(), "strategy": "mom_lookback_explore",
                     "strategy_version": "0.1", "status": "ok", "timeframe": "1d",
                     "data_start": str(close.index[0].date()), "data_end": str(close.index[-1].date()),
                     "params": {"asset": name, "lookbacks": LOOKBACKS, "horizons": HORIZONS,
                                "grid cells": len(LOOKBACKS) * len(HORIZONS), "stage": "exploratory"},
                     "costs": {"per side": cost, "note": "long/flat check only; spreads are GROSS"},
                     "gross": {"note": "predictive spreads, see output json"},
                     "other": {"output": f"research/momentum_lookback/output/explore_{name}.json"}})
    res["trial"] = tid
    (OUT / f"explore_{name}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return res


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for a in ASSETS:
        r = run_asset(a)
        print(a, r["trial"], r["data"])


if __name__ == "__main__":
    main()
