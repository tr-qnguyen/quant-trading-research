"""Article 20: Monte Carlo paths scaled to the HAR + DVOL sigma vs the current paths (design.md, declared first).

Run: python -m research.article20.run  -> research/article20/output/result.json, 1 trial logged.
"""
import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import trials
from lab.data import deribit
from lab.data.store import PROCESSED, load
from lab.live import state
from lab.signals.volatility import diebold_mariano
from lab.validation.evaluate import holm
from research.article19 import run as a19

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
STRATEGY, VERSION = "a20_mc_scaled_to_har", "1.0"
LEVELS = state.BANDS


def interval_score(lo, hi, y, level):
    """Gneiting-Raftery interval score of the central `level` band (lower is better)."""
    a = 1 - level
    return (hi - lo) + 2 / a * np.maximum(lo - y, 0) + 2 / a * np.maximum(y - hi, 0)


def sigma_ratio(bars, r, p, v, tables, of, dvol):
    """rho = C2_cal(24h) / B_cal(24h) per origin, computed as in article 19."""
    n = state.H_BARS["24h"]
    hz = n * state.BAR
    x = pd.Series(r.to_numpy() ** 2 / p, index=r.index)
    X = np.column_stack([state.har_inputs(x, of.index), np.log((deribit.known_at(dvol, of.index) / 100) ** 2)])
    _, b = state.horizon_variance(of, tables, n)
    R, RV = state.targets(bars, of.index, n)
    sp = b / of.v.to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        y = np.where(RV > 0, np.log(RV / sp), np.nan)
    h = state.har_forecast(X, y, of.index, hz) * sp
    cb = state.calibration(of.index, R ** 2 / b, hz) * b
    ch = state.calibration(of.index, R ** 2 / h, hz) * h
    return ch / cb


def main(log=True, n_paths=1000, seed=20):
    t0 = time.time()
    bars = load("BTCUSDT_last_15m")[["open", "high", "low", "close"]]
    r, tables, p, v, dvar = state.build_model(bars)
    of = state.origin_frame(v, dvar, bars.index[bars.index.minute == 0])
    rho = pd.Series(sigma_ratio(bars, r, p, v, tables, of, load("BTC_DVOL_1h")), index=of.index)
    a19res = json.loads((a19.OUT / "result.json").read_text(encoding="utf-8"))
    first, last = pd.Timestamp(a19res["sample"]["first_origin"]), pd.Timestamp(a19res["sample"]["last_origin"])
    origins = of.index[(of.index >= first) & (of.index <= last) & of.index.hour.isin([7, 13])]

    e = state.residuals(r, v, p)
    ok = ~np.isnan(e)
    e_ok, t_ok = e[ok], r.index[ok]
    rng = np.random.default_rng(seed)
    ns = list(state.H_BARS.values())
    maxn = max(ns)
    c = np.log(bars.close.to_numpy())
    pos_all = bars.index.get_indexer(origins)
    keys = ("is_B", "is_H", "in_B", "in_H", "tail_B", "tail_H", "tsim_B", "tsim_H", "tobs_B", "tobs_H")
    rec = {n: {k: [] for k in keys} for n in ns}
    for t, pos in zip(origins, pos_all):
        tab, rh = state.table_at(tables, t), rho.get(t, np.nan)
        if tab is None or not np.isfinite(rh) or np.isnan(v.loc[t]) or pos + maxn > len(c):
            continue
        a, b = t_ok.searchsorted(t - pd.Timedelta("365D")), t_ok.searchsorted(t)
        if b - a < 250 * state.PER_DAY:
            continue
        pf = tab[(state.week_slot(pd.DatetimeIndex([t]))[0] + np.arange(maxn)) % state.WEEK]
        paths = state.simulate(v.loc[t], pf, e_ok[a:b], n_paths, rng)
        real = c[pos:pos + maxn] - c[pos - 1]
        k = math.sqrt(rh)
        for n in ns:
            xb, y = paths[:, n - 1], real[n - 1]
            s = math.sqrt(v.loc[t] * pf[:n].sum())
            seg_hi, seg_lo = paths[:, :n].max(1), paths[:, :n].min(1)
            for tag, scale in (("B", 1.0), ("H", k)):
                isc, inside = 0.0, []
                for lv in LEVELS:
                    lo, hi = state.band(xb, lv)
                    lo, hi = lo * scale, hi * scale
                    isc += interval_score(lo, hi, y, lv)
                    inside.append(lo <= y <= hi)
                rec[n][f"is_{tag}"].append(isc)
                rec[n][f"in_{tag}"].append(inside)
                rec[n][f"tail_{tag}"].append(y < np.quantile(xb, 0.01) * scale)
                rec[n][f"tsim_{tag}"].append(((seg_hi >= s) | (seg_lo <= -s)).mean())         # scale-free
                rec[n][f"tobs_{tag}"].append(bool(real[:n].max() >= s * scale or real[:n].min() <= -s * scale))
    print("simulation done", round(time.time() - t0), "s", flush=True)

    res = {"origins_from": str(origins[0]), "origins_to": str(origins[-1]), "design_sha256": trials.data_hash([HERE / "design.md"]),
           "rho_24h_median": float(rho.reindex(origins).median()), "horizons": {}}
    pvals = []
    for name, n in state.H_BARS.items():
        d = {k: np.asarray(x, float) for k, x in rec[n].items()}
        gain, stat, pv = diebold_mariano(d["is_B"], d["is_H"], lags=int(n / 4) + 5)
        pvals.append(pv)
        row = {"origins": int(len(d["is_B"])), "interval_score": {"B": float(d["is_B"].mean()), "H": float(d["is_H"].mean())},
               "p": float(pv)}
        for tag in ("B", "H"):
            cov = d[f"in_{tag}"].mean(0)
            m, x = len(d[f"tail_{tag}"]), int(d[f"tail_{tag}"].sum())
            kp = state.kupiec(x, m)
            ts, to = float(d[f"tsim_{tag}"].mean()), float(d[f"tobs_{tag}"].mean())
            row[tag] = {"coverage": {f"{int(lv * 100)}%": float(cv) for lv, cv in zip(LEVELS, cov)}, "kupiec_p": kp,
                        "touch_sim": ts, "touch_obs": to,
                        "grades": {**{f"{int(lv * 100)}%": state.grade_cover(lv, cv) for lv, cv in zip(LEVELS, cov)},
                                   "kupiec": state.grade_kupiec(kp), "touch": state.grade_touch(ts, to)}}
        res["horizons"][name] = row
    for row, ph in zip(res["horizons"].values(), holm(pvals)):
        row["p_holm"] = float(ph)
    wins = [h for h, row in res["horizons"].items() if row["p_holm"] < 0.05]
    red90 = [h for h, row in res["horizons"].items() if row["H"]["grades"]["90%"] == "RED"]
    res["adopted"] = bool(len(wins) >= 4 and not red90)
    res["wins"], res["red_90"] = wins, red90
    res["seconds"] = round(time.time() - t0)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    if log:
        tid = trials.log_trial({"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                                "data_start": str(origins[0].date()), "data_end": str(bars.index[-1].date()),
                                "data_hash": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet", PROCESSED / "BTC_DVOL_1h.parquet"]),
                                "costs": {}, "params": {"family": "mc_scaled_to_har", "tests": 6, "period": "evaluation",
                                                        "paths": n_paths, "seed": seed},
                                "other": {"p_holm": {h: x["p_holm"] for h, x in res["horizons"].items()}, "adopted": res["adopted"]}})
        print("trial", tid, flush=True)
    return res


if __name__ == "__main__":
    main()
