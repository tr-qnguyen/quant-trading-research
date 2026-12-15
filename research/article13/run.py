"""Research article 13, layer 1: multi-horizon momentum + structure stops (design: research/article13/design.md).
Run: python -m research.article13.run --run   (logs 12 trials: 4 variants x BTC, NQ, ES); without --run: report only.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import engine, futures_d1, trials
from lab.data.store import PROCESSED, load
from lab.data.us_calendar import next_ny_open
from lab.signals import momentum
from lab.validation import evaluate
from research.article1.run import fmt

ROOT = Path(__file__).parents[1]
HERE = Path(__file__).parent
STRATEGY, VERSION = "mtf_momentum", "0.1.0"
VARIANTS = {"B+L": ("B", True), "B": ("B", False), "A+L": ("A", True), "A": ("A", False)}   # B+L = primary
MARKETS = ["BTC", "NQ", "ES"]
INDEX = {"NQ": ("NDX", 2.0), "ES": ("SPX", 5.0)}      # proxy index, USD per point of the micro contract
SPLIT = {"BTC": "2024-01-01", "NQ": "2018-01-01", "ES": "2018-01-01"}
INDEX_START = "2000-06-01"
BLOCKS, N_BOOT, SEED = (5, 10, 20), 10000, 0


SENSITIVITY = [{"long": 104}, {"long": 156}, {"mid": 52}, {"mid": 78}, {"short": 11}, {"short": 17},
               {"very_short": 1}, {"very_short": 3}, {"buffer_atr": 0.25}, {"buffer_atr": 1.0}, {"swing_n": 2},
               {"swing_n": 5}]     # design.md section 8, one change at a time around the primary variant


def simulate(market, variant, overrides=None, holdout=False):
    ld = lambda n: load(n, include_holdout=holdout)
    method, long_filter = VARIANTS[variant]
    cfg = dict(momentum.MTF_CFG, method=method, long_filter=long_filter) | (overrides or {})
    if market == "BTC":
        d1, h4 = ld("BTCUSDT_last_1d"), ld("BTCUSDT_last_4h")
        last, mark, funding = ld("BTCUSDT_last_15m"), ld("BTCUSDT_mark_15m"), ld("BTCUSDT_funding")
        dec = momentum.mtf_setups(d1, pd.Timedelta("1D"), h4, pd.Timedelta("4h"), cfg)
        entry = next_ny_open(dec.time)
        setups = dec.assign(signal_time=entry - pd.Timedelta("15min"), tp=np.nan)
        tr, sk = engine.run_backtest(setups, last, mark, funding, engine.BASE_CFG)
        files = ["BTCUSDT_last_1d", "BTCUSDT_last_4h", "BTCUSDT_last_15m", "BTCUSDT_mark_15m", "BTCUSDT_funding"]
        costs = {k: engine.BASE_CFG[k] for k in ("fee_taker", "fee_maker", "slip_entry", "slip_stop_frac",
                                                 "slip_stop_atr", "stop_trigger")} | {"funding": "real"}
    else:
        name, pv = INDEX[market]
        d1 = ld(f"{name}_1d")[["open", "high", "low", "close"]]
        d1 = d1[d1.index >= pd.Timestamp(INDEX_START, tz="UTC")]
        dec = momentum.mtf_setups(d1, pd.Timedelta(0), d1, pd.Timedelta(0), cfg)
        fcfg = dict(futures_d1.CFG, point_value=pv)
        tr, sk = futures_d1.run_futures_d1(dec.rename(columns={"time": "signal_time"}), d1, fcfg)
        files = [f"{name}_1d"]
        costs = {k: fcfg[k] for k in ("tick", "point_value", "commission", "slip_ticks", "slip_stop_atr",
                                      "tp_through_ticks")} | {"note": "ESTIMATED, cash-index proxy for the micro"}
    return tr, sk, cfg, files, costs


def stats(tr, market):
    r, g = tr.net_r.to_numpy(), tr.gross_r.to_numpy()
    cut = pd.Timestamp(SPLIT[market], tz="UTC")
    train, val = evaluate.split_by_time(tr, cut)
    curve = np.cumsum(r)
    losing = (r <= 0).astype(int)
    streak = max((len(x) for x in "".join(map(str, losing)).split("0")), default=0)
    pos, neg = r[r > 0].sum(), -r[r <= 0].sum()
    ps = {b: float((evaluate.block_bootstrap_means(r, b, N_BOOT, SEED) <= 0).mean()) for b in BLOCKS}
    years = (tr.entry_time.iloc[-1] - tr.entry_time.iloc[0]).days / 365.25
    return {"trades": len(r), "trades/yr": len(r) / years, "EV NET R": r.mean(), "EV GROSS R": g.mean(),
            "win rate": (r > 0).mean(), "profit factor": pos / neg if neg else np.inf,
            "max DD R": float((curve - np.maximum.accumulate(np.r_[0, curve])[1:]).min()),
            "longest losing streak": streak, "net R total": r.sum(), "costs R total": (g - r).sum(),
            "EV train": train.net_r.mean(), "EV validation": val.net_r.mean(),
            "n train": len(train), "n validation": len(val), "t": evaluate.t_test_mean(r)[0],
            "p (max over blocks)": max(ps.values()), "ambiguous %": 100 * tr.ambiguous.mean(),
            "tp exits %": 100 * (tr.exit_reason == "tp").mean(), "long EV": tr.net_r[tr.side == 1].mean(),
            "short EV": tr.net_r[tr.side == -1].mean(),
            "first entry": str(tr.entry_time.iloc[0].date()), "last entry": str(tr.entry_time.iloc[-1].date())}


def run(layer=1):
    jobs = ([(m, v, None) for m in MARKETS for v in VARIANTS] if layer == 1 else
            [(m, "B+L", o) for m in MARKETS for o in SENSITIVITY])
    for market, variant, overrides in jobs:
            try:
                tr, sk, cfg, files, costs = simulate(market, variant, overrides)
            except Exception as e:      # a failed run is still a trial (CLAUDE.md traceability)
                trials.log_trial({"strategy": STRATEGY, "strategy_version": VERSION, "status": "failed",
                                  "params": {"market": market, "variant": variant, "layer": layer,
                                             "overrides": overrides}, "error": repr(e)})
                raise
            s = stats(tr, market)
            tid = trials.log_trial({
                "strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "1d+4h/15m exec",
                "data_start": s["first entry"], "data_end": s["last entry"],
                "data_hash": trials.data_hash([PROCESSED / f"{f}.parquet" for f in files]),
                "params": {"market": market, "variant": variant, "layer": layer, "overrides": overrides,
                           "signal": cfg,
                           "entry": "09:30 New York after the D1 close", "engine": engine.ENGINE_VERSION
                           if market == "BTC" else "futures_d1"},
                "costs": costs, "gross": {"EV R": s["EV GROSS R"]},
                "net": {k: s[k] for k in ("trades", "EV NET R", "win rate", "profit factor", "max DD R")},
                "other": {"skipped": sk.reason.value_counts().to_dict()}})
            tr.to_parquet(ROOT / "trades" / f"{tid}_trades.parquet")
            print(tid, market, variant, overrides, "trades", s["trades"], "EV NET R", round(float(s["EV NET R"]), 3),
                  "p", round(s["p (max over blocks)"], 3), flush=True)


CONCLUSION = """## Conclusion (layer 1, declared rule in design.md section 7)

- **No variant passes.** Holm p = 1.0 for all 12; the smallest raw p is 0.22 (ES A+L), t <= 1.17 everywhere
  (reference t ~ 3 after 112 trials).
- BTC has only 59-77 trades (below the declared minimum of 100): inconclusive by design, and the point estimates
  (+0.10R for B / B+L) have t of only 0.5-0.55.
- Primary variant B+L: BTC +0.11R (p 0.38), NQ +0.04R (p 0.46), ES +0.04R (p 0.46).
- Costs take 0.04-0.09R per trade; GROSS EV is at most +0.19R.
- Post-hoc observations (NOT tests, cannot be used to pick a variant): shorts lose on NQ and ES in all 4 variants
  (long EV +0.07 to +0.27R, short -0.10 to -0.35R), and validation (2018-2025) beats train on the indices, which is
  consistent with the long bias of a rising index (beta), not with an edge of the rule.
- Per design: layers 4-6 are not declared, and the holdout stays closed.
"""


SENS_NOTE = """36 runs (T00113-T00148): EV NET between -0.15R and +0.15R, smallest raw p 0.126, no neighbourhood of
parameters with a consistent positive EV across markets. The layer-1 null result does not depend on the chosen
horizons, buffer or swing width. Independent audit (`python -m research.article13.audit`): signals re-derived with
plain loops match on every day (12 combinations), 1,525 trade exits re-checked bar by bar with 0 mismatches, all BTC
entries at 09:30 New York, look-ahead check on real BTC data passes.
"""


HOLDOUT = (pd.Timestamp("2025-12-03", tz="UTC"), pd.Timestamp("2026-12-03", tz="UTC"))   # research/holdout_opening.md


def run_holdout():
    """One-time holdout evaluation of the frozen layer-1 rules (research/holdout_opening.md)."""
    rows = {}
    for market in MARKETS:
        for variant in VARIANTS:
            tr, sk, cfg, files, costs = simulate(market, variant, holdout=True)
            tr = tr[(tr.entry_time >= HOLDOUT[0]) & (tr.entry_time < HOLDOUT[1])].reset_index(drop=True)
            r = tr.net_r.to_numpy()
            p = max(float((evaluate.block_bootstrap_means(r, b, N_BOOT, SEED) <= 0).mean()) for b in BLOCKS) \
                if len(r) > 1 else 1.0
            s = {"trades": len(r), "EV NET R": r.mean() if len(r) else np.nan, "EV GROSS R":
                 tr.gross_r.mean() if len(r) else np.nan, "win rate": (r > 0).mean() if len(r) else np.nan,
                 "net R total": r.sum(), "p": p}
            rows[f"{market} {variant}"] = (s, tr, cfg, files, costs)
    holm = evaluate.holm([v[0]["p"] for v in rows.values()])
    out = {}
    for (key, (s, tr, cfg, files, costs)), ph in zip(rows.items(), holm):
        s["p Holm (12)"] = ph
        market, variant = key.split()
        tid = trials.log_trial({
            "strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "1d+4h/15m exec",
            "data_start": str(HOLDOUT[0].date()), "data_end": "2026-12-02",
            "data_hash": trials.data_hash([PROCESSED / f"{f}.parquet" for f in files]),
            "params": {"market": market, "variant": variant, "layer": 1, "period": "holdout", "signal": cfg},
            "costs": costs, "gross": {"EV R": s["EV GROSS R"]},
            "net": {k: s[k] for k in ("trades", "EV NET R", "win rate", "net R total")},
            "other": {"p": s["p"], "p_holm": ph}})
        tr.to_parquet(ROOT / "trades" / f"{tid}_trades.parquet")
        out[f"{key} ({tid})"] = s
        print(tid, key, {k: round(float(v), 3) for k, v in s.items()}, flush=True)
    return out


def in_sample_layer1(log):
    """Layer-1 trials of the in-sample report; the 2026-12-07 holdout trials have their own report."""
    return log[log.params.str.contains('"layer": 1') & ~log.params.str.contains('"period": "holdout"')]


def report():
    log_all = pd.read_csv(ROOT / "trials.csv")
    log_all = log_all[log_all.strategy == STRATEGY]
    log = in_sample_layer1(log_all)
    rows = {}
    for tid, p in zip(log.trial_id, log.params):
        p = json.loads(p)
        tr = pd.read_parquet(ROOT / "trades" / f"{tid}_trades.parquet")
        rows[f"{p['market']} {p['variant']} ({tid})"] = stats(tr, p["market"])
    t = pd.DataFrame(rows)
    t.loc["p Holm (12)"] = evaluate.holm(t.loc["p (max over blocks)"].astype(float).to_numpy())
    lines = ["# Article 13 — layer 1: multi-horizon momentum + structure stop, TP 2R\n",
             "Design: `research/article13/design.md` (declared before results). Data to 2025-12-02, holdout excluded. "
             "R = planned risk |entry fill − stop|. NET of all modelled costs unless marked GROSS. NQ/ES = cash index "
             "D1 proxies with ESTIMATED micro-futures costs. B+L = primary variant (pullback + long filter).\n",
             fmt(t), "", CONCLUSION]
    sens = log_all[log_all.params.str.contains('"layer": "sens"')]
    srows = {}
    for tid, pr in zip(sens.trial_id, sens.params):
        pr = json.loads(pr)
        st = stats(pd.read_parquet(ROOT / "trades" / f"{tid}_trades.parquet"), pr["market"])
        srows[f"{pr['market']} {pr['overrides']} ({tid})"] = {k: st[k] for k in
                                                              ("trades", "EV NET R", "t", "p (max over blocks)")}
    if srows:
        lines += ["## Sensitivity around B+L (design section 8, one change at a time; NOT used to pick a variant)\n",
                  fmt(pd.DataFrame(srows).T), "", SENS_NOTE]
    (HERE / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", HERE / "report.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--sensitivity", action="store_true")
    ap.add_argument("--holdout", action="store_true")
    a = ap.parse_args()
    if a.holdout:
        res = run_holdout()
        (HERE / "holdout_report.md").write_text(
            "# Article 13 layer 1 on the HOLDOUT (2025-12-03 → 2026-12-02), opened once\n\n"
            "Protocol: `research/holdout_opening.md`. NET R per trade; p = block bootstrap, H0 EV <= 0.\n\n"
            + fmt(pd.DataFrame(res)) + "\n", encoding="utf-8")
        raise SystemExit
    if a.run:
        run(1)
    if a.sensitivity:
        run("sens")
    report()
