"""Article 19: HAR, HAR + DVOL, event-adjusted sigma and empirical touch vs the board models (design.md, declared first).

Run: python -m research.article19.run  -> research/article19/output/result.json, 4 trials logged.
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
from lab.signals.volatility import diebold_mariano, qlike
from lab.validation.evaluate import holm
from research.article17 import run as a17
from research.article18 import run as a18

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
STRATEGY, VERSION = "a19_board_model_alternatives", "1.0"
FIRST_ORIGIN = pd.Timestamp("2022-01-01", tz="UTC")
MIN_EVENTS = 8
REST_BARS = 15


har_inputs, har_forecast = state.har_inputs, state.har_forecast   # shared with the board (rule 5)


# ---------------------------------------------------------------- C3 event-adjusted
def event_ratios(r, events):
    """Per release (inside the data): release-bar r^2 and the sum of r^2 of the next 15 bars, each with its baseline:
    the mean of the same UTC slot on weekdays without a release in the 365 days before the release day."""
    r2 = r ** 2
    rest = r2[::-1].rolling(REST_BARS, min_periods=REST_BARS).sum()[::-1].shift(-1)     # bars t+1 .. t+15
    days = set(events.utc.dt.normalize())
    quiet = np.asarray(r.index.day_of_week < 5) & ~np.asarray(r.index.normalize().isin(list(days)))
    tod = np.asarray(r.index.hour * 4 + r.index.minute // 15)
    rows = []
    for name, e in zip(events.event, events.utc):
        if e not in r2.index or np.isnan(rest.get(e, np.nan)):
            continue
        slot = e.hour * 4 + e.minute // 15
        base = quiet & (tod == slot) & np.asarray((r.index >= e.normalize() - pd.Timedelta("365D")) & (r.index < e.normalize()))
        if base.sum() < 100:
            continue
        rows.append({"event": name, "utc": e, "done": e + (REST_BARS + 1) * state.BAR,
                     "n1": r2[e], "d1": r2.to_numpy()[base].mean(), "nr": rest[e], "dr": rest.to_numpy()[base].mean()})
    return pd.DataFrame(rows)


def factors_at(ratios, name, times, min_events=MIN_EVENTS):
    """(k1, k_rest) of release type `name` from the events finished by each time (ratio of means); NaN below min_events."""
    g = ratios[ratios.event == name].sort_values("done")
    cs = g[["n1", "d1", "nr", "dr"]].cumsum().to_numpy()
    j = np.searchsorted(g.done.to_numpy(), np.asarray(times), side="right")             # events done at or before t
    k1, kr = np.full(len(j), np.nan), np.full(len(j), np.nan)
    use = j >= min_events
    c = cs[j[use] - 1]
    k1[use], kr[use] = c[:, 0] / c[:, 1], c[:, 2] / c[:, 3]
    return k1, kr


def event_extra(of, tables, ratios, events, n_bars):
    """Extra variance of the window [t, t + n bars) from releases inside it, in model B units (v x profile)."""
    extra = np.zeros(len(of))
    pos_of = pd.Series(np.arange(len(of)), index=of.index)
    for name, e in zip(events.event, events.utc):
        lo = e - (n_bars - 1) * state.BAR
        hit = of.index[(of.index > lo - state.BAR) & (of.index <= e)]
        if not len(hit):
            continue
        k1, kr = factors_at(ratios, name, hit)
        for t, a, b in zip(hit, k1, kr):
            tab = state.table_at(tables, t)
            if tab is None or np.isnan(a):
                continue
            i = pos_of[t]
            off = int((e - t) / state.BAR)                                  # release bar position in the window
            slot0 = state.week_slot(pd.DatetimeIndex([t]))[0]
            p = tab[(slot0 + np.arange(n_bars)) % state.WEEK]
            rest = p[off + 1:off + 1 + REST_BARS].sum()
            extra[i] += of.v.iloc[i] * ((a - 1) * p[off] + (b - 1) * rest)
    return extra


# ---------------------------------------------------------------- C4 touch
def touch_outcomes(bars, origins, n_bars, sigma):
    """Did the close path from the origin reach +sigma / -sigma (log return vs the close before the origin) within n bars?"""
    c = pd.Series(np.log(bars.close.to_numpy()), index=bars.index)
    fmax = c[::-1].rolling(n_bars, min_periods=n_bars).max()[::-1]
    fmin = c[::-1].rolling(n_bars, min_periods=n_bars).min()[::-1]
    prev = c.shift(1).reindex(origins).to_numpy()
    up = fmax.reindex(origins).to_numpy() - prev
    dn = fmin.reindex(origins).to_numpy() - prev
    ok = np.isfinite(up) & np.isfinite(dn) & np.isfinite(sigma)
    ou = np.where(ok, up >= sigma, np.nan)
    od = np.where(ok, dn <= -sigma, np.nan)
    return ou, od


def mc_touch(bars, r, v, p, tables, origins, sigmas, n_bars_list, n_paths=1000, seed=19, pool_days=250):
    """FHS touch frequencies of +/- the board sigma per origin and horizon (the figure the board shows)."""
    e = state.residuals(r, v, p)
    ok = ~np.isnan(e)
    e_ok, t_ok = e[ok], r.index[ok]
    rng = np.random.default_rng(seed)
    maxn = max(n_bars_list)
    up = {n: np.full(len(origins), np.nan) for n in n_bars_list}
    dn = {n: np.full(len(origins), np.nan) for n in n_bars_list}
    for i, t in enumerate(origins):
        tab = state.table_at(tables, t)
        if tab is None or t not in v.index or np.isnan(v.loc[t]):
            continue
        a, b = t_ok.searchsorted(t - pd.Timedelta("365D")), t_ok.searchsorted(t)
        if b - a < pool_days * state.PER_DAY:
            continue
        pf = tab[(state.week_slot(pd.DatetimeIndex([t]))[0] + np.arange(maxn)) % state.WEEK]
        paths = state.simulate(v.loc[t], pf, e_ok[a:b], n_paths, rng)
        hi, lo = np.maximum.accumulate(paths, axis=1), np.minimum.accumulate(paths, axis=1)
        for n in n_bars_list:
            s = sigmas[n][i]
            if np.isfinite(s):
                up[n][i], dn[n][i] = (hi[:, n - 1] >= s).mean(), (lo[:, n - 1] <= -s).mean()
    return up, dn


# ---------------------------------------------------------------- evaluation helpers
def compare(rv, R, base, model, mask, hours_h, block):
    lb, lm = qlike(rv[mask], base[mask]), qlike(rv[mask], model[mask])
    gain, stat, p = diebold_mariano(lb, lm, lags=int(hours_h) + 5)
    _, _, p_rev = diebold_mariano(lm, lb, lags=int(hours_h) + 5)
    zb, zm = a17.z2_ci(R[mask] ** 2 / base[mask], block), a17.z2_ci(R[mask] ** 2 / model[mask], block)
    return {"n": int(mask.sum()), "qlike_base": float(lb.mean()), "qlike_model": float(lm.mean()), "gain": float(gain),
            "p": float(p), "p_base_better": float(p_rev),
            "z2_base": {"mean": zb[0], "ci": [zb[1], zb[2]], "grade": state.grade_z2(zb[0])},
            "z2_model": {"mean": zm[0], "ci": [zm[1], zm[2]], "grade": state.grade_z2(zm[0])}}


def add_holm(rows, key="p", out="p_holm"):
    for row, ph in zip(rows.values(), holm([row[key] for row in rows.values()])):
        row[out] = float(ph)


def main(log=True):
    t0 = time.time()
    bars = load("BTCUSDT_last_15m")[["open", "high", "low", "close"]]
    end = bars.index[-1]
    r, tables, p, v, dvar = state.build_model(bars)
    origins = bars.index[bars.index.minute == 0]
    of = state.origin_frame(v, dvar, origins)
    x = pd.Series(r.to_numpy() ** 2 / p, index=r.index)
    X1 = har_inputs(x, of.index)
    dv = deribit.known_at(load("BTC_DVOL_1h"), of.index)
    X2 = np.column_stack([X1, np.log((dv / 100) ** 2)])
    events = a18.event_times()
    events = events[(events.utc >= bars.index[0]) & (events.utc < end)]
    ratios = event_ratios(r, events)
    print("inputs ready", round(time.time() - t0), "s", flush=True)

    fc = {}
    for name, n in state.H_BARS.items():
        hz = n * state.BAR
        _, b = state.horizon_variance(of, tables, n)
        R, RV = state.targets(bars, of.index, n)
        sp = b / of.v.to_numpy()
        y = np.where(RV > 0, np.log(RV / sp), np.nan)
        h1 = har_forecast(X1, y, of.index, hz) * sp
        h2 = har_forecast(X2, y, of.index, hz) * sp
        b3 = b + event_extra(of, tables, ratios, events, n)
        cal = {k: state.calibration(of.index, R ** 2 / f, hz) * f for k, f in (("B", b), ("C1", h1), ("C2", h2), ("C3", b3))}
        fc[name] = {"n": n, "R": R, "RV": RV, "b": b, **cal}
        print(name, "forecasts", round(time.time() - t0), "s", flush=True)

    within = np.asarray(of.index >= FIRST_ORIGIN)
    common = within.copy()
    for f in fc.values():
        common &= np.isfinite(f["R"]) & (f["RV"] > 0) & np.isfinite(f["B"]) & np.isfinite(f["C1"]) & np.isfinite(f["C2"])
    first, last = of.index[common][0], of.index[common][-1]

    res = {"sample": {"first_origin": str(first), "last_origin": str(last), "hourly_origins": int(common.sum()),
                      "last_bar": str(end)},
           "design_sha256": trials.data_hash([HERE / "design.md"]), "C1_vs_B": {}, "C2_vs_C1": {}, "C2_vs_B": {},
           "C3_vs_B_event_windows": {}, "C3_vs_B_all": {}, "C4_vs_MC": {},
           "event_factors_final": {k: dict(zip(("k1", "k_rest"), [float(z[0]) for z in factors_at(ratios, k, [end])]))
                                   for k in ("CPI", "NFP", "FOMC")}}
    for name, f in fc.items():
        hh = f["n"] / 4
        block = max(24, int(2 * hh))
        res["C1_vs_B"][name] = compare(f["RV"], f["R"], f["B"], f["C1"], common, hh, block)
        res["C2_vs_C1"][name] = compare(f["RV"], f["R"], f["C1"], f["C2"], common, hh, block)
        res["C2_vs_B"][name] = compare(f["RV"], f["R"], f["B"], f["C2"], common, hh, block)
        has_event = np.zeros(len(of), bool)
        for e in events.utc:
            has_event |= np.asarray((of.index <= e) & (of.index + f["n"] * state.BAR > e))
        m3 = common & np.isfinite(f["C3"]) & has_event
        res["C3_vs_B_event_windows"][name] = compare(f["RV"], f["R"], f["B"], f["C3"], m3, hh, block)
        res["C3_vs_B_all"][name] = compare(f["RV"], f["R"], f["B"], f["C3"], common & np.isfinite(f["C3"]), hh, block)
    for k in ("C1_vs_B", "C2_vs_C1", "C2_vs_B", "C3_vs_B_event_windows", "C3_vs_B_all"):
        add_holm(res[k])
    print("variance comparisons done", round(time.time() - t0), "s", flush=True)

    # C4: touch of +/- board sigma (calibrated B), 07:00 and 13:00 UTC origins in the common sample
    pick = common & np.asarray(of.index.hour.isin([7, 13]))
    o = of.index[pick]
    sig_all = {f["n"]: np.sqrt(f["B"]) for f in fc.values()}
    mu, md = mc_touch(bars, r, v, p, tables, o, {n: s[pick] for n, s in sig_all.items()}, list(sig_all))
    print("monte carlo touch done", round(time.time() - t0), "s", flush=True)
    for name, f in fc.items():
        n, hh = f["n"], f["n"] / 4
        ou_all, od_all = touch_outcomes(bars, of.index, n, sig_all[n])
        eu = state.calibration(of.index, ou_all, n * state.BAR)          # trailing 365d frequency, windows ended by t
        ed = state.calibration(of.index, od_all, n * state.BAR)
        ou, od, eu, ed = ou_all[pick], od_all[pick], eu[pick], ed[pick]
        m = np.isfinite(ou) & np.isfinite(mu[n]) & np.isfinite(eu) & np.isfinite(ed)
        l_mc = (mu[n] - ou) ** 2 + (md[n] - od) ** 2
        l_em = (eu - ou) ** 2 + (ed - od) ** 2
        gain, stat, pv = diebold_mariano(l_mc[m], l_em[m], lags=int(hh) + 5)
        res["C4_vs_MC"][name] = {"n": int(m.sum()), "brier_mc": float(l_mc[m].mean()), "brier_empirical": float(l_em[m].mean()),
                                 "p": float(pv), "observed": {"up": float(ou[m].mean()), "down": float(od[m].mean())},
                                 "mc": {"up": float(mu[n][m].mean()), "down": float(md[n][m].mean())},
                                 "empirical": {"up": float(eu[m].mean()), "down": float(ed[m].mean())}}
    add_holm(res["C4_vs_MC"])
    res["seconds"] = round(time.time() - t0)
    res["adoption"] = adoption(res)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    if log:
        base = {"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "15m",
                "data_start": str(first.date()), "data_end": str(end.date()),
                "data_hash": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet", PROCESSED / "BTC_DVOL_1h.parquet", a18.EVENTS]),
                "costs": {}}
        ids = [trials.log_trial({**base, "params": {"family": fam, "tests": 6, "period": "evaluation"},
                                 "other": {h: {"p_holm": x["p_holm"]} for h, x in res[key].items()} | {"adopted": res["adoption"][fam]}})
               for fam, key in (("C1_har", "C1_vs_B"), ("C2_har_dvol", "C2_vs_C1"), ("C3_event_adjusted", "C3_vs_B_event_windows"),
                                ("C4_empirical_touch", "C4_vs_MC"))]
        print("trials", ids, flush=True)
    return res


def adoption(res):
    """Adoption decisions by the rules of design.md."""
    ok = lambda row: row["p_holm"] < 0.05 and row["z2_model"]["grade"] in ("GREEN", "AMBER")
    c1 = [h for h, row in res["C1_vs_B"].items() if ok(row)]
    c1_all = len(c1) >= 4
    c2_vs_c1 = [h for h, row in res["C2_vs_C1"].items() if ok(row)]
    c2_vs_b = [h for h, row in res["C2_vs_B"].items() if ok(row)]
    c1_set = list(res["C1_vs_B"]) if c1_all else c1
    c2 = [h for h in c2_vs_c1 if h in c1_set or h in c2_vs_b]
    c3_wins = [h for h, row in res["C3_vs_B_event_windows"].items() if row["p_holm"] < 0.05]
    c3_not_worse = all(row["p_base_better"] > 0.05 for row in res["C3_vs_B_all"].values())
    c4 = [h for h, row in res["C4_vs_MC"].items() if row["p_holm"] < 0.05
          and all(abs(row["empirical"][s] - row["observed"][s]) <= 0.05 for s in ("up", "down"))]
    return {"C1_har": list(res["C1_vs_B"]) if c1_all else c1, "C2_har_dvol": list(res["C2_vs_C1"]) if len(c2) >= 4 else c2,
            "C3_event_adjusted": bool(len(c3_wins) >= 4 and c3_not_worse), "C4_empirical_touch": c4}


if __name__ == "__main__":
    main()
