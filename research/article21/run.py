"""Article 21 runner (design.md v2): walk-forward forecasts of M0-M3 with monthly checkpoints, then evaluation.

Run: python -m research.article21.run            -> forecasts (resumable), research/article21/output/
Stage 1 (this file, `forecast`): per origin and horizon the quantiles q01/q10/q90/q99 of R_h, the 1% quantile of
MAE_h, and touch probabilities of -1/-2/-3 sigma stops and of +/-1 sigma; plus the realised values.
Only data before holdout_start is loaded; every input at origin t uses data before t (design section 3).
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
from research.article21 import tails as tl

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
CKPT = OUT / "checkpoints"
SEED, N_PATHS = 21, 2000
H = {"4h": 16, "24h": 96, "72h": 288, "120h": 480}            # horizons in 15m bars
MAXN = max(H.values())
PATH_MODELS = {"M0": ("iid", {}), "M1_L3": ("block", {"mean_len": 3 * 96}), "M1_L1": ("block", {"mean_len": 96}),
               "M1_L5": ("block", {"mean_len": 5 * 96}), "M2": ("t", {})}
STOPS = (1, 2, 3)
EVAL = ("2023-02-02", None)
SUB2022 = ("2022-02-01", "2023-02-01")
STRESS = {"may2021": ("2021-05-12", "2021-05-26"), "luna": ("2022-05-07", "2022-05-20"),
          "ftx": ("2022-11-06", "2022-11-15"), "yen_carry": ("2024-08-01", "2024-08-09"),
          "oct2025": ("2025-10-09", "2025-10-17")}
POOL_DAYS, MIN_POOL_DAYS = 365, 250


def model_inputs():
    """Bars before the holdout and the board model, with the calibrated board sigma per hourly origin and horizon."""
    bars = load("BTCUSDT_last_15m")[["open", "high", "low", "close"]]
    assert bars.index[-1] < holdout_start(), "holdout data loaded"
    return inputs_from_bars(bars)


def inputs_from_bars(bars):
    r, tables, p, v, dvar = state.build_model(bars)
    of = state.origin_frame(v, dvar, bars.index[bars.index.minute == 0])
    sig = {}
    for name, n in H.items():
        _, b = state.horizon_variance(of, tables, n)
        R, _ = state.targets(bars, of.index, n)
        c = state.calibration(of.index, R ** 2 / b, n * state.BAR)      # trailing, windows ended before the origin
        sig[name] = pd.Series(np.sqrt(c * b), index=of.index)
    return bars, r, tables, p, v, pd.DataFrame(sig)


def origin_sets(index, last_bar):
    """Evaluation (07/13 UTC), 2022 sub-sample (07/13 UTC) and stress (hourly) origins, each window fully observed."""
    end_ok = index + MAXN * state.BAR <= last_bar + state.BAR
    twice = index.hour.isin([7, 13]) & end_ok
    sets = {"eval": index[twice & (index >= EVAL[0])],
            "sub2022": index[twice & (index >= SUB2022[0]) & (index < SUB2022[1])]}
    for k, (a, b) in STRESS.items():
        sets[f"stress_{k}"] = index[end_ok & (index >= a) & (index < pd.Timestamp(b, tz="UTC") + pd.Timedelta("1D"))]
    return sets


def realised(c, pos, sigma_row):
    """R_h, MAE_h and stop/±1σ touches at each horizon from log closes c, origin bar position pos (close-path basis)."""
    path = c[pos:pos + MAXN] - c[pos - 1]
    out = {}
    for name, n in H.items():
        seg, s = path[:n], sigma_row[name]
        mae = min(0.0, seg.min())
        out[name] = {"R": float(seg[-1]), "MAE": mae,
                     **{f"touch_m{k}": bool(mae <= -k * s) for k in STOPS},
                     "touch_pm1": bool(seg.max() >= s or mae <= -s)}
    return out


def path_forecast(paths, sigma_row):
    out = {}
    for name, n in H.items():
        x, s = paths[:, n - 1], sigma_row[name]
        mins = np.minimum(paths[:, :n].min(1), 0.0)
        maxs = paths[:, :n].max(1)
        q = np.quantile(x, [0.01, 0.10, 0.90, 0.99])
        out[name] = {"q01": q[0], "q10": q[1], "q90": q[2], "q99": q[3], "mae_q01": float(np.quantile(mins, 0.01)),
                     **{f"p_m{k}": float((mins <= -k * s).mean()) for k in STOPS},
                     "p_pm1": float(((maxs >= s) | (mins <= -s)).mean())}
    return out


def _ckpt_ok(path, stamp):
    return path.exists() and json.loads(path.read_text(encoding="utf-8")).get("stamp") == stamp


def forecast_paths(model, origins, bars, r, tables, p, v, sig, stamp, tag, ckpt=CKPT, seed=SEED):
    """Monthly checkpointed forecasts of one path model; returns {origin iso: {"f": forecast, "y": realised}}."""
    kind, kw = PATH_MODELS[model]
    e = state.residuals(r, v, p)
    ok = ~np.isnan(e)
    e_ok, t_ok = e[ok], r.index[ok]
    c = np.log(bars.close.to_numpy())
    res = {}
    for month, grp in pd.Series(origins, index=origins).groupby(origins.to_period("M")):
        f = ckpt / tag / model / f"{month}.json"
        if _ckpt_ok(f, stamp):
            res.update(json.loads(f.read_text(encoding="utf-8"))["rows"])
            continue
        m0 = month.start_time.tz_localize("UTC")
        nu = None
        if kind == "t":                                    # monthly refit on the 365 days before the month
            a, b = t_ok.searchsorted(m0 - pd.Timedelta(f"{POOL_DAYS}D")), t_ok.searchsorted(m0)
            nu = tl.fit_nu(e_ok[a:b]) if b - a >= MIN_POOL_DAYS * state.PER_DAY else None
        rng = np.random.default_rng([seed, month.year, month.month])
        rows = {}
        for t in grp.index:
            tab, pos = state.table_at(tables, t), bars.index.get_loc(t)
            a, b = t_ok.searchsorted(t - pd.Timedelta(f"{POOL_DAYS}D")), t_ok.searchsorted(t)
            if tab is None or np.isnan(v.loc[t]) or b - a < MIN_POOL_DAYS * state.PER_DAY or sig.loc[t].isna().any() \
                    or (kind == "t" and nu is None):
                continue
            pf = tab[(state.week_slot(pd.DatetimeIndex([t]))[0] + np.arange(MAXN)) % state.WEEK]
            shocks = tl.innovations(kind, e_ok[a:b], N_PATHS, MAXN, rng, nu=nu, **kw)
            rows[t.isoformat()] = {"f": path_forecast(tl.paths(v.loc[t], pf, shocks), sig.loc[t]),
                                   "y": realised(c, pos, sig.loc[t]), "nu": nu}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"stamp": stamp, "rows": rows}), encoding="utf-8")
        res.update(rows)
        print(tag, model, month, len(rows), flush=True)
    return res


def past_outcomes(bars, sig):
    """Per hourly origin and horizon: z_R = R_h / sigma_h and z_MAE = MAE_h / sigma_h, with the time the window ends
    (an outcome may enter a fit only after that time)."""
    c = pd.Series(np.log(bars.close.to_numpy()), index=bars.index)
    prev = c.shift(1)                                        # log close just before the origin bar
    out = {}
    for name, n in H.items():
        R, _ = state.targets(bars, sig.index, n)
        fwd_min = c[::-1].rolling(n, min_periods=n).min()[::-1]   # min of closes over bars t .. t+n-1
        mae = np.minimum((fwd_min - prev).reindex(sig.index).to_numpy(), 0.0)
        mae[np.isnan(R)] = np.nan
        s = sig[name].to_numpy()
        out[name] = pd.DataFrame({"zR": R / s, "zMAE": mae / s, "ends": sig.index + n * state.BAR}, index=sig.index)
    return out


def m3_fit(z, cutoff, h_hours, quantile=tl.evt_quantile):
    """EVT fits at a monthly refit `cutoff`, from outcomes whose windows ended at or before it. None if undefined."""
    past = z[(z.ends <= cutoff)].dropna()
    if past.empty:
        return None
    hours = ((past.index - past.index[0]) / pd.Timedelta("1h")).to_numpy()
    lo = quantile(-past.zR.to_numpy(), hours, h_hours, 0.01)
    hi = quantile(past.zR.to_numpy(), hours, h_hours, 0.01)
    mae = quantile(-past.zMAE.to_numpy(), hours, h_hours, 0.01)
    if lo is None or hi is None or mae is None:
        return None
    return {"q01": -lo["q"], "q99": hi["q"], "mae_q01": min(0.0, -mae["q"]), "q10": float(past.zR.quantile(0.10)),
            "q90": float(past.zR.quantile(0.90)), "n_past": int(len(past)),
            "fit": {k: {x: f[x] for x in ("u", "clusters", "exceedances", "theta", "xi", "beta", "xi_ci90")}
                    for k, f in (("lower", lo), ("upper", hi), ("mae", mae))}}


def forecast_m3(origins, bars, sig, outcomes, stamp, tag, ckpt=CKPT, fit=m3_fit, model="M3"):
    """Monthly-refit conditional EVT quantiles (in sigma units) times the board sigma at each origin."""
    res = {}
    for month, grp in pd.Series(origins, index=origins).groupby(origins.to_period("M")):
        f = ckpt / tag / model / f"{month}.json"
        if _ckpt_ok(f, stamp):
            res.update(json.loads(f.read_text(encoding="utf-8"))["rows"])
            continue
        m0 = month.start_time.tz_localize("UTC")
        fits = {name: fit(outcomes[name], m0, n / 4) for name, n in H.items()}
        rows = {}
        for t in grp.index:
            if sig.loc[t].isna().any():
                continue
            # each horizon is fitted on its own: a horizon without enough clusters is undefined, the others are not
            fc = {name: {k: sig.loc[t, name] * ft[k] for k in ("q01", "q10", "q90", "q99", "mae_q01")}
                  for name, ft in fits.items() if ft is not None}
            if fc:
                rows[t.isoformat()] = {"f": fc}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"stamp": stamp, "rows": rows, "fits": fits}, default=float), encoding="utf-8")
        res.update(rows)
        print(tag, model, month, len(rows), flush=True)
    return res


def main():
    t0 = time.time()
    bars, r, tables, p, v, sig = model_inputs()
    stamp = {"design": trials.data_hash([HERE / "design.md"]),
             "data": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet"]), "seed": SEED, "paths": N_PATHS}
    sets = origin_sets(sig.index, bars.index[-1])
    for tag, origins in sets.items():
        for model in PATH_MODELS:
            forecast_paths(model, origins, bars, r, tables, p, v, sig, stamp, tag)
    print("path forecasts done", round(time.time() - t0), "s", flush=True)
    outcomes = past_outcomes(bars, sig)
    for tag, origins in sets.items():
        forecast_m3(origins, bars, sig, outcomes, stamp, tag)
    print("M3 forecasts done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
