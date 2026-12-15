"""Article 25 runner (design.md): plans every 4 h, features, M0 / M1 Monte Carlo probabilities, labels by paper.settle.

Run:  python -m research.article25.data      (once: 1m klines and open interest)
      python -m research.article25.run       -> output/plans.parquet (resumable: Monte Carlo and labels by month)
      python -m research.article25.evaluate  -> output/result.json, report.md, trials (first time)
"""
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import load
from lab.live import paper, state
from lab.live.board import COSTS
from lab.signals.structure import atr
from research.article21 import run as rn
from research.article21 import tails as tl

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
SEED, N_PATHS, MEAN_BLOCK = 25, 2000, 288
HOURS = (0, 4, 8, 12, 16, 20)
BRACKETS = {"B1": {"sigma": "24h", "stop": 1.0, "target": 1.5, "hold_h": 24},
            "B2": {"sigma": "4h", "stop": 0.5, "target": 1.0, "hold_h": 4}}
MC_BARS = max(rn.H[b["sigma"]] for b in BRACKETS.values())          # 96 bars = 24 h covers both brackets
LAST_A = pd.Timestamp("2025-12-01 20:00", tz="UTC")                   # last origin of period A
FIRST_B = pd.Timestamp("2025-12-03 00:00", tz="UTC")
LAST_B = pd.Timestamp("2026-11-29 20:00", tz="UTC")
DATA_END = pd.Timestamp("2026-12-01 00:00", tz="UTC")                 # exclusive: nothing after 2026-11-30 is read
FEATURES = ["vol_ratio", "mom_24h", "mom_14d", "mom_65d", "taker_imb", "funding_bp", "oi_chg_24h", "room_prev_day",
            "us_hours", "dir"]


def bars_15m():
    bars = load("BTCUSDT_last_15m", include_holdout=True)[["open", "high", "low", "close"]]
    return bars[bars.index < DATA_END]


def period_of(t):
    return np.where(t <= LAST_A, "A", np.where((t >= FIRST_B) & (t <= LAST_B), "B", ""))


def origins(sig, v, tables, e_times):
    """4-hourly times where the board model is defined (design: Plans) and the period is A or B."""
    t = sig.index[sig.index.hour.isin(HOURS) & (sig.index.minute == 0)]
    t = t[(period_of(t) != "") & sig.loc[t, ["4h", "24h"]].notna().all(axis=1).to_numpy()]
    vv = v.reindex(t)
    pool = e_times.searchsorted(t) - e_times.searchsorted(t - pd.Timedelta(f"{rn.POOL_DAYS}D"))
    ok = vv.notna().to_numpy() & (pool >= rn.MIN_POOL_DAYS * state.PER_DAY)
    ok &= np.array([state.table_at(tables, x) is not None for x in t])
    return t[ok]


def target_first(paths, sigma, bracket):
    """P(target first) for LONG and SHORT from close paths (board basis, lab.live.state.first_passage)."""
    b = BRACKETS[bracket]
    seg = paths[:, :rn.H[b["sigma"]]]
    s, g = b["stop"] * sigma, b["target"] * sigma
    pdn, pup, _ = state.first_passage(seg, [s, g], [s, g])
    return float(pup[0, 1]), float(pdn[1, 0])          # LONG: stop below, target above; SHORT: target below, stop above


def mc_month(model, times, r, v, p, tables, sig):
    """M0 (i.i.d. FHS) or M1 (stationary block bootstrap) probabilities for every origin and bracket."""
    kind, kw = ("iid", {}) if model == "M0" else ("block", {"mean_len": MEAN_BLOCK})
    e = state.residuals(r, v, p)
    ok = ~np.isnan(e)
    e_ok, t_ok = e[ok], r.index[ok]
    rows = []
    for t in times:
        tab = state.table_at(tables, t)
        a, b = t_ok.searchsorted(t - pd.Timedelta(f"{rn.POOL_DAYS}D")), t_ok.searchsorted(t)
        pf = tab[(state.week_slot(pd.DatetimeIndex([t]))[0] + np.arange(MC_BARS)) % state.WEEK]
        rng = np.random.default_rng([SEED, int(t.timestamp()), 0 if model == "M0" else 1])
        paths = tl.paths(v.loc[t], pf, tl.innovations(kind, e_ok[a:b], N_PATHS, MC_BARS, rng, **kw))
        row = {"t": t}
        for name, br in BRACKETS.items():
            row[f"{model}_{name}_LONG"], row[f"{model}_{name}_SHORT"] = target_first(paths, sig.loc[t, br["sigma"]], name)
        rows.append(row)
    return pd.DataFrame(rows).set_index("t")


def monte_carlo(times, r, v, p, tables, sig):
    out = []
    for month, grp in pd.Series(times, index=times).groupby(times.to_period("M")):
        f = OUT / "mc" / f"{month}.parquet"
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            pd.concat([mc_month(m, grp.index, r, v, p, tables, sig) for m in ("M0", "M1")], axis=1).to_parquet(f)
            print("mc", month, len(grp), flush=True)
        out.append(pd.read_parquet(f))
    return pd.concat(out)


# ---------------------------------------------------------------- features (all known at t)
def asof_pos(index, t):
    """Position of the last row with index <= t (-1 when none)."""
    return index.searchsorted(t, side="right") - 1


def taker_imbalance(flow, times):
    """Sum(2 taker_buy - volume) / Sum(volume) over the 4 15m bars that closed by t (open times t-60m .. t-15m)."""
    num = (2 * flow.taker_buy_volume - flow.volume).rolling(4).sum()
    den = flow.volume.rolling(4).sum()
    full = flow.index.to_series().diff().dt.total_seconds().rolling(3).max() == state.BAR.total_seconds()   # 4 consecutive bars
    x = (num / den).where(full)
    return x.reindex(times - state.BAR).to_numpy()


def last_funding(funding, times):
    pos = asof_pos(funding.index, times)
    rate = np.where(pos >= 0, funding.rate.to_numpy()[pos], np.nan)
    interval = np.where(pos >= 0, funding.interval_hours.to_numpy()[pos], np.nan)
    return rate, interval


def oi_change(oi, times):
    """log(OI_t / OI_{t-24h}), each the latest metrics row with create_time <= time - 5 min. Binance writes 0 in some
    rows (e.g. 2024-07-10..15): an open interest <= 0 is invalid, so that input is missing."""
    x = oi.open_interest.to_numpy()
    x = np.where(x > 0, x, np.nan)

    def at(ts):
        k = asof_pos(oi.index, ts - pd.Timedelta("5min"))
        return np.where(k >= 0, x[k], np.nan)
    return np.log(at(times) / at(times - pd.Timedelta("24h")))


def prev_day_extremes(bars, times):
    day = bars.groupby(bars.index.floor("D")).agg(high=("high", "max"), low=("low", "min"), n=("close", "size"))
    day = day[day.n == state.PER_DAY]                                       # only complete UTC days
    prev = day.reindex(times.floor("D") - pd.Timedelta("1D"))
    return prev.high.to_numpy(), prev.low.to_numpy()


def momentum_states(bars, v, dvar, tables, times):
    of = state.origin_frame(v, dvar, times)
    out = {}
    for lb in ("24h", "14d", "65d"):
        s = state.state_of(state.momentum_z(bars, of, tables, state.LOOKBACK_BARS[lb]))
        out[lb] = np.select([s == "UP", s == "DOWN", s == "FLAT"], [1.0, -1.0, 0.0], np.nan)
    return out


def risk_and_rr(side, c, stop, target, atr15, rate, interval_h, hold_h, cost=COSTS):
    """Loss and gain per unit as the board calculator (lab/live/board_calc.js lossUnit / gainUnit), taker entry."""
    s = 1 if side == "LONG" else -1
    fill = c * (1 + s * cost["slip_entry"])
    stop_fill = stop - s * max(cost["slip_stop_frac"] * stop, cost["slip_stop_atr"] * atr15)
    funding = max(0.0, s * rate) * fill * math.ceil(hold_h / interval_h)
    loss = s * (fill - stop_fill) + cost["taker"] * fill + cost["taker"] * stop_fill + funding
    gain = s * (target - fill) - cost["taker"] * fill - cost["maker"] * target - funding
    return loss, gain / loss


def build_plans(bars, sig, v, dvar, tables, times):
    """One row per origin x side x bracket with prices, risk, features (NaN = dropped later, counted)."""
    flow = load("BTCUSDT_flow_15m", include_holdout=True)
    flow = flow[flow.index < DATA_END]
    funding = load("BTCUSDT_funding", include_holdout=True)
    oi = load("BTCUSDT_oi_5m", include_holdout=True)
    pos = bars.index.get_indexer(times)
    assert (pos > 0).all(), "origin without its bar"
    c = bars.close.to_numpy()[pos - 1]
    a15 = atr(bars).to_numpy()[pos - 1]
    imb = taker_imbalance(flow, times)
    rate, interval = last_funding(funding, times)
    doi = oi_change(oi, times)
    hi, lo = prev_day_extremes(bars, times)
    mom = momentum_states(bars, v, dvar, tables, times)
    s4, s24 = sig.loc[times, "4h"].to_numpy(), sig.loc[times, "24h"].to_numpy()
    rows = []
    for i, t in enumerate(times):
        for side, d in (("LONG", 1), ("SHORT", -1)):
            room = np.log(hi[i] / c[i]) if d == 1 else np.log(c[i] / lo[i])
            feats = {"vol_ratio": np.log(s4[i] / s24[i]), "mom_24h": d * mom["24h"][i], "mom_14d": d * mom["14d"][i],
                     "mom_65d": d * mom["65d"][i], "taker_imb": d * imb[i], "funding_bp": d * rate[i] * 1e4,
                     "oi_chg_24h": doi[i], "room_prev_day": float(np.clip(room / s24[i], -5, 5)) if np.isfinite(room) else np.nan,
                     "us_hours": float(t.hour in (12, 16)), "dir": float(d)}
            for name, br in BRACKETS.items():
                sg = s4[i] if br["sigma"] == "4h" else s24[i]
                stop, target = c[i] * np.exp(-d * br["stop"] * sg), c[i] * np.exp(d * br["target"] * sg)
                risk, rr = (risk_and_rr(side, c[i], stop, target, a15[i], rate[i], interval[i], br["hold_h"])
                            if np.isfinite(rate[i]) and np.isfinite(a15[i]) else (np.nan, np.nan))
                rows.append({"t": t, "period": period_of(pd.DatetimeIndex([t]))[0], "side": side, "bracket": name,
                             "c": c[i], "sigma": sg, "sigma_24h": s24[i], "stop": stop, "target": target, "atr15": a15[i],
                             "risk_usd": risk, "rr": rr, **feats})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- labels (paper.settle, unchanged)
_M1 = {}


def _load_1m():
    last = load("BTCUSDT_last_1m", include_holdout=True)
    mark = load("BTCUSDT_mark_1m", include_holdout=True)
    assert last.index[-1] < DATA_END and mark.index[-1] < DATA_END, "1m data after 2026-11-30 loaded"
    _M1.update(last=last, mark=mark, funding=load("BTCUSDT_funding", include_holdout=True))


def label(plan):
    """paper.settle on the plan's 1m window. Returns the outcome fields, or {'drop': reason}."""
    last, mark, funding = _M1["last"], _M1["mark"], _M1["funding"]
    t, end = plan["t"], plan["t"] + pd.Timedelta(hours=plan["hold_h"]) + pd.Timedelta("5min")
    a, b = last.index.searchsorted(t), last.index.searchsorted(end)
    ma, mb = mark.index.searchsorted(t), mark.index.searchsorted(end)
    p = {"id": f"{t:%Y%m%d%H}{plan['side']}{plan['bracket']}", "side": plan["side"], "qty": 1.0,
         "risk_usd": plan["risk_usd"], "entry": plan["c"], "stop": plan["stop"], "target": plan["target"],
         "plan_utc": str(t), "hold_hours": plan["hold_h"], "entry_type": "taker", "atr15": plan["atr15"], **COSTS}
    try:
        out = paper.settle(p, last.iloc[a:b], mark.iloc[ma:mb], funding, DATA_END + pd.Timedelta("30D"))
    except ValueError as e:
        return {"drop": f"settle: {e}"[:120]}
    if out.get("status") != "CLOSED":
        return {"drop": f"1m bars missing ({out.get('status')})"}
    return {k: out[k] for k in ("exit_reason", "exit_utc", "net_pnl_usd", "net_r", "fees_usd", "funding_usd")}


def _label_chunk(plans):
    if not _M1:
        _load_1m()
    return [label(p) for p in plans]


def labels(plans, workers=3):
    """Labels by month (checkpointed); 3 worker processes keep the L2 recorder's share of the CPU."""
    out = []
    months = plans.t.dt.tz_localize(None).dt.to_period("M")
    todo = []
    for month, grp in plans.groupby(months):
        f = OUT / "labels" / f"{month}.parquet"
        if f.exists():
            out.append(pd.read_parquet(f))
        else:
            todo.append((month, grp))
    if todo:
        with ProcessPoolExecutor(workers) as ex:
            for (month, grp), res in zip(todo, ex.map(_label_chunk, [g.assign(hold_h=g.bracket.map(
                    lambda b: BRACKETS[b]["hold_h"])).to_dict("records") for _, g in todo])):
                df = pd.DataFrame(res, index=grp.index)
                f = OUT / "labels" / f"{month}.parquet"
                f.parent.mkdir(parents=True, exist_ok=True)
                df.to_parquet(f)
                out.append(df)
                print("labels", month, len(df), flush=True)
    return pd.concat(out).sort_index()


def main():
    t0 = time.time()
    bars = bars_15m()
    _, r, tables, p, v, sig = rn.inputs_from_bars(bars)
    _, _, _, _, dvar = state.build_model(bars)
    e = state.residuals(r, v, p)
    times = origins(sig, v, tables, r.index[~np.isnan(e)])
    print("origins", len(times), times[0], times[-1], flush=True)
    plans = build_plans(bars, sig, v, dvar, tables, times)
    mc = monte_carlo(times, r, v, p, tables, sig)
    for m in ("M0", "M1"):
        plans[f"p_{m}"] = [mc.at[t, f"{m}_{b}_{s}"] for t, b, s in zip(plans.t, plans.bracket, plans.side)]
    lab = labels(plans)
    plans = plans.join(lab)
    plans.to_parquet(OUT / "plans.parquet")
    print("plans", len(plans), "dropped", int(plans["drop"].notna().sum()), round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
