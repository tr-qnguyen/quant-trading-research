"""Research article 12: daily momentum traded with a fixed 2% risk per trade (design: research/article12/design.md).
Run: python -m research.article12.run --run NQ ES BTC   (logs one trial per market); without --run: report only.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import stops, trials
from lab.data.store import PROCESSED, load
from lab.signals import momentum, volatility
from lab.validation import evaluate
from research.article1.run import fmt

ROOT = Path(__file__).parents[1]
HERE = Path(__file__).parent
STRATEGY, VERSION = "mom_risk2", "0.1.0"
MARKETS = {"NQ": "NDX", "ES": "SPX", "BTC": "BTCUSDT"}
CONFIG = {"lookbacks": [20, 60, 120], "risk": stops.CFG, "oos_cut": "2018-01-01", "block": 20, "n_boot": 10000,
          "seed": 0, "index_cost": 0.0002, "index_markup": 0.025, "btc_cost": 0.0006}


def inputs(market):
    name = MARKETS[market]
    if market == "BTC":
        b, mark, f = load(f"{name}_last_1d"), load(f"{name}_mark_1d"), load(f"{name}_funding")
        night, day = stops.split_funding(f, b.index)    # 00:00 event: overnight position; 08/16: after the open
        files = [f"{name}_last_1d", f"{name}_mark_1d", f"{name}_funding"]
        return b, mark, CONFIG["btc_cost"], (night, day), (-night, -day), files, 365
    b = load(f"{name}_1d")
    day = b.index.tz_convert("America/New_York").normalize()
    nights = pd.Series(day, index=b.index).diff().dt.days.fillna(1.0)
    r, m = b.rate.ffill().fillna(0.0), CONFIG["index_markup"]
    cl = nights * (r + m) / 360 - b.div_yield
    cs = -nights * (r - m) / 360 + b.div_yield
    return b, None, CONFIG["index_cost"], (cl, 0.0), (cs, 0.0), [f"{name}_1d"], 252


def simulate(market):
    b, mark, cost, cl, cs, files, per_year = inputs(market)
    var, _ = volatility.garch_forecast(volatility.daily_returns(b))
    sigma_next = np.sqrt(var.reindex(b.index).shift(-1))
    direction = np.sign(momentum.tsmom_signal(b.close, CONFIG["lookbacks"]))
    first = sigma_next.first_valid_index()
    b = b[b.index >= first]
    res, tr = stops.run_risk_stops(b, direction, sigma_next, cost, cl[0], cs[0], trigger=mark,
                                   carry_long_intraday=cl[1], carry_short_intraday=cs[1],
                                   stop_slip=stops.NO_SLIP)    # frozen convention of T00098-T00100
    return res, tr, files, per_year


def run(market):
    res, tr, files, per_year = simulate(market)
    s = summary(res, tr, per_year)
    tid = trials.log_trial({
        "strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "1d",
        "data_start": str(res.index[0]), "data_end": str(res.index[-1]),
        "data_hash": trials.data_hash([PROCESSED / f"{f}.parquet" for f in files]),
        "params": {"market": market, "signal": {"lookbacks": CONFIG["lookbacks"]}, "risk": stops.CFG,
                   "vol_model": "GARCH(1,1) article 8"},
        "costs": {k: v for k, v in CONFIG.items() if "cost" in k or "markup" in k} | {"financing": "see design"},
        "gross": {"Sharpe": s["GROSS Sharpe"]}, "net": {k: s[k] for k in ("CAGR", "Sharpe", "max DD", "trades")}})
    res.to_parquet(ROOT / "trades" / f"{tid}.parquet")
    tr.to_parquet(ROOT / "trades" / f"{tid}_trades.parquet")
    print(tid, market, {k: round(float(v), 3) for k, v in s.items()}, flush=True)


def summary(res, tr, per_year):
    r, g = res.net, res.gross
    eq = res.equity
    years = len(r) / per_year
    done = tr[tr.reason != "open"]
    oos = r.index >= pd.Timestamp(CONFIG["oos_cut"], tz="UTC")
    monthly = (1 + r).groupby(r.index.strftime("%Y-%m")).prod() - 1
    return {"CAGR": eq.iloc[-1] ** (1 / years) - 1, "Sharpe": r.mean() / r.std() * np.sqrt(per_year),
            "GROSS Sharpe": g.mean() / g.std() * np.sqrt(per_year), "max DD": (eq / eq.cummax() - 1).min(),
            "worst month": monthly.min(), "trades": len(done), "trades / yr": len(done) / years,
            "win rate": (done.R > 0).mean(), "mean R": done.R.mean(), "median R": done.R.median(),
            "stop exits": (done.reason == "stop").mean(), "long mean R": done.R[done.side == 1].mean(),
            "short mean R": done.R[done.side == -1].mean(), "mean leverage in market": res.leverage[res.leverage > 0].mean(),
            "cost paid": res.cost.sum(), "financing paid": res.carry.sum(),
            "in-sample bps/day": r[~oos].mean() * 1e4, "OOS bps/day": r[oos].mean() * 1e4}


def report():
    log = pd.read_csv(ROOT / "trials.csv")
    log = log[log.strategy == STRATEGY]
    ids = {json.loads(p)["market"]: t for t, p in zip(log.trial_id, log.params)}
    lines = ["# Research article 12 — daily momentum with a fixed 2% risk per trade\n",
             "Design: `research/article12/design.md`. Data to 2025-12-02, holdout excluded. NET of costs and "
             "financing unless marked GROSS; index and FX costs are ESTIMATED.\n"]
    rows, pvals = {}, {}
    for m, tid in ids.items():
        res = pd.read_parquet(ROOT / "trades" / f"{tid}.parquet")
        tr = pd.read_parquet(ROOT / "trades" / f"{tid}_trades.parquet")
        per_year = 365 if m == "BTC" else 252
        s = summary(res, tr, per_year)
        x = res.net.to_numpy()
        idx = evaluate.block_indices(len(x), CONFIG["block"], CONFIG["n_boot"], CONFIG["seed"])
        s["p (mean ≤ 0)"] = float((x[idx].mean(axis=1) <= 0).mean())
        pvals[m] = s["p (mean ≤ 0)"]
        px = load(f"{MARKETS[m]}_last_1d" if m == "BTC" else f"{MARKETS[m]}_1d").close
        px = px[px.index >= res.index[0]]
        yrs = (px.index[-1] - px.index[0]).days / 365.25
        s["B&H CAGR (price)"] = (px.iloc[-1] / px.iloc[0]) ** (1 / yrs) - 1
        s["B&H max DD"] = (px / px.cummax() - 1).min()
        s["days"] = f"{res.index[0].date()} → {res.index[-1].date()}"
        rows[f"{m} ({tid})"] = s
    lines += [fmt(pd.DataFrame(rows)), "\nPrimary family (Holm over NQ, ES, EUR/USD, portfolio): "
              + ("EUR/USD and the portfolio are pending a data decision, so Holm is not computed yet. Raw p: "
                 + ", ".join(f"{m} {p:.3f}" for m, p in pvals.items() if m != "BTC"))]
    (HERE / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", nargs="+", choices=list(MARKETS))
    a = ap.parse_args()
    for m in a.run or []:
        run(m)
    report()
