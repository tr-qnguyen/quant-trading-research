"""Article 17: horizon evaluation of the Market State Board models (research/article17/design.md, declared first).

Run: python -m research.article17.run            (evaluation sample, then the opened-holdout monitoring sample)
Writes research/article17/output/{eval,monitor}.json and logs trials (rule 6).
"""
import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import trials
from lab.data.store import PROCESSED, holdout_start, load
from lab.live import state
from lab.signals.volatility import diebold_mariano, qlike
from lab.validation.evaluate import block_indices, holm

OUT = Path(__file__).resolve().parent / "output"
STRATEGY, VERSION = "a17_board_horizons", "1.0"
EVAL_FIRST_ORIGIN = pd.Timestamp("2022-01-01", tz="UTC")
COST_BPS = 12.0
SESSIONS = {"Asia 00-07": (0, 7), "London 07-13": (7, 13), "New York 13-20": (13, 20), "late 20-24": (20, 24)}


def hours(n_bars):
    return n_bars / 4


def z2_ci(z2, block, n_boot=1000, seed=17):
    x = z2[~np.isnan(z2)]
    m = []
    for i in range(0, n_boot, 100):
        m.append(x[block_indices(len(x), block, 100, seed + i)].mean(axis=1))
    m = np.concatenate(m)
    return float(x.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def volatility(bars, of, tables, origins_mask, cal_min_days=180):
    out = {}
    pvals = []
    for name, n in state.H_BARS.items():
        a, b = state.horizon_variance(of, tables, n)
        R, RV = state.targets(bars, of.index, n)
        hz = pd.Timedelta(minutes=15 * n)
        ca = state.calibration(of.index, R ** 2 / a, hz, min_days=cal_min_days)
        cb = state.calibration(of.index, R ** 2 / b, hz, min_days=cal_min_days)
        m = origins_mask & ~np.isnan(a) & ~np.isnan(b) & ~np.isnan(R) & ~np.isnan(ca) & ~np.isnan(cb) & (RV > 0)
        la, lb = qlike(RV[m], a[m]), qlike(RV[m], b[m])
        gain, stat, p = diebold_mariano(la, lb, lags=int(hours(n)) + 5)
        pvals.append(p)
        block = max(24, int(2 * hours(n)))
        row = {"origins": int(m.sum()), "first": str(of.index[m][0]), "last": str(of.index[m][-1]),
               "qlike": {"A": float(la.mean()), "B": float(lb.mean()),
                         "A_cal": float(qlike(RV[m], ca[m] * a[m]).mean()), "B_cal": float(qlike(RV[m], cb[m] * b[m]).mean())},
               "dm_B_vs_A": {"gain": float(gain), "stat": float(stat), "p_one_sided": float(p)},
               "mean_z2": {}, "sigma_median_pct": {"A": float(np.median(np.sqrt(a[m])) * 100),
                                                   "B": float(np.median(np.sqrt(b[m])) * 100),
                                                   "B_cal": float(np.median(np.sqrt(cb[m] * b[m])) * 100)},
               "abs_R_q50_q90_pct": [float(np.quantile(np.abs(R[m]), 0.5) * 100), float(np.quantile(np.abs(R[m]), 0.9) * 100)]}
        for k, var in (("A", a), ("B", b), ("A_cal", ca * a), ("B_cal", cb * b)):
            mean, lo, hi = z2_ci(R[m] ** 2 / var[m], block)
            row["mean_z2"][k] = {"mean": mean, "ci": [lo, hi], "grade": state.grade_z2(mean)}
        out[name] = row
    for (name, row), ph in zip(out.items(), holm(pvals)):
        row["dm_B_vs_A"]["p_holm"] = float(ph)
    return out


def sessions(r):
    t = state.profile_table(r)
    by_hour = {"weekday": [float(t[h * 4:(h + 1) * 4].mean()) for h in range(24)],
               "weekend": [float(t[5 * 96 + h * 4:5 * 96 + (h + 1) * 4].mean()) for h in range(24)]}
    wd = t[:96]
    share = {k: float(wd[a * 4:b * 4].sum() / wd.sum()) for k, (a, b) in SESSIONS.items()}
    return {"relative_variance_by_utc_hour": by_hour, "weekday_share_of_daily_variance": share,
            "hours_share_if_flat": {k: (b - a) / 24 for k, (a, b) in SESSIONS.items()}}


def montecarlo(bars, r, v, p, tables, start, end, min_pool_days=250):
    o = bars.index[bars.index.hour.isin([7, 13]) & (bars.index.minute == 0) & (bars.index >= start) & (bars.index <= end)]
    res = state.mc_check(bars, r, v, p, tables, o, list(state.H_BARS.values()), n_paths=1000, seed=17,
                         min_pool_days=min_pool_days)
    out = {}
    for name, n in state.H_BARS.items():
        if n not in res:
            continue
        x = res[n]
        x["grades"] = {**{f"{int(lv * 100)}%": state.grade_cover(lv, x["coverage"][lv]) for lv in state.BANDS},
                       "kupiec": state.grade_kupiec(x["kupiec_p"]), "touch": state.grade_touch(x["touch_sim"], x["touch_obs"])}
        x["coverage"] = {f"{int(k * 100)}%": v_ for k, v_ in x["coverage"].items()}
        out[name] = x
    return out


def momentum(bars, of, tables, origins_mask, n_boot=2000):
    cells, pvals = [], []
    tables_out = {}
    half = pd.Timestamp("2024-01-01", tz="UTC")
    for lb, lbn in state.LOOKBACK_BARS.items():
        st = state.state_of(state.momentum_z(bars, of, tables, lbn))
        for hn in state.MOM_H:
            n = state.H_BARS[hn]
            R, _ = state.targets(bars, of.index, n)
            R = np.where(origins_mask, R, np.nan)
            block = max(24, int(2 * hours(n)))
            test = state.up_down_test(st, R, block, n_boot=n_boot)
            first = state.up_down_test(st, np.where(of.index < half, R, np.nan), block, n_boot=10)["D"]
            second = state.up_down_test(st, np.where(of.index >= half, R, np.nan), block, n_boot=10)["D"]
            cells.append({"lookback": lb, "horizon": hn, **test, "D_2022_2023": first, "D_2024_2025": second,
                          "table": state.state_table(st, R)})
            pvals.append(test["p"])
            tables_out[f"{lb}|{hn}"] = cells[-1]["table"]
    adj = holm(np.nan_to_num(pvals, nan=1.0))
    for c, a in zip(cells, adj):
        c["p_holm"] = float(a)
        same = (not np.isnan(c["D_2022_2023"])) and np.sign(c["D_2022_2023"]) == np.sign(c["D_2024_2025"])
        c["informative"] = bool(a < 0.05 and abs(c["gap_bps"]) > COST_BPS and same)
    return cells, tables_out


def run(bars, start, end, label, log=True, n_boot=2000):
    t0 = time.time()
    r, tables, p, v, dvar = state.build_model(bars)
    origins = bars.index[(bars.index.minute == 0)]
    of = state.origin_frame(v, dvar, origins)
    mask = np.asarray((of.index >= start) & (of.index <= end))
    vol = volatility(bars, of, tables, mask)
    print(label, "volatility done", round(time.time() - t0), "s", flush=True)
    mc = montecarlo(bars, r, v, p, tables, start, end)
    print(label, "monte carlo done", round(time.time() - t0), "s", flush=True)
    cells, mom_tables = momentum(bars, of, tables, mask, n_boot=n_boot)
    print(label, "momentum done", round(time.time() - t0), "s", flush=True)
    res = {"label": label, "data": {"symbol": "BTCUSDT", "bars": "15m last", "first_bar": str(bars.index[0]),
                                    "last_bar": str(bars.index[-1]), "origins_from": str(start), "origins_to": str(end)},
           "design_sha256": trials.data_hash([Path(__file__).with_name("design.md")]),
           "sessions": sessions(r[(r.index >= start - pd.Timedelta("365D")) & (r.index <= end)]),
           "volatility": vol, "montecarlo": mc, "momentum": cells, "seconds": round(time.time() - t0)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{label}.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    if label == "eval":
        (OUT / "momentum_tables_eval.json").write_text(json.dumps(mom_tables, indent=1, default=float), encoding="utf-8")
    if log:
        base = {"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                "data_start": str(start.date()), "data_end": str(end.date()),
                "data_hash": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet"]),
                "costs": {"round_trip_bps_for_informative_rule": COST_BPS}}
        period = {"period": "opened_holdout_monitoring"} if label == "monitor" else {"period": "evaluation"}
        ids = [trials.log_trial({**base, "params": {"family": "volatility_horizons", "tests": 6, **period,
                                                     "models": "A naive sqrt-time EWMA94 daily; B seasonal EWMA 15m"},
                                 "other": {h: {"p_holm": x["dm_B_vs_A"]["p_holm"], "z2_B_cal": x["mean_z2"]["B_cal"]["mean"]}
                                           for h, x in vol.items()}}),
               trials.log_trial({**base, "params": {"family": "fhs_montecarlo", "horizons": 6, **period, "paths": 1000},
                                 "other": {h: {"coverage": x["coverage"], "kupiec_p": x["kupiec_p"]} for h, x in mc.items()}}),
               trials.log_trial({**base, "params": {"family": "momentum_state_frequencies", "tests": len(cells), **period},
                                 "other": {"informative": [f"{c['lookback']}|{c['horizon']}" for c in cells if c["informative"]],
                                           "min_p_holm": min(c["p_holm"] for c in cells)}})]
        print(label, "trials", ids, flush=True)
    return res


def main():
    cut = holdout_start()
    ev = load("BTCUSDT_last_15m")
    run(ev, EVAL_FIRST_ORIGIN, ev.index[-1], "eval")
    full = load("BTCUSDT_last_15m", include_holdout=True)
    run(full, cut, full.index[-1], "monitor")


if __name__ == "__main__":
    main()
