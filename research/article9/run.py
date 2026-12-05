"""Research article 9: daily time-series momentum sized by GARCH (design: research/article9/design.md).
Needs research/vol_forecasts.parquet from `python -m research.article8.run`.
Run once: python -m research.article9.run --run (logs 4 trials, saves daily returns); then without --run for the report.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import daily, trials
from lab.data.store import PROCESSED, load
from lab.signals import momentum
from lab.validation import evaluate
from research.article1.run import fmt

OUT = Path(__file__).parents[1]                # research/
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
STRATEGY, VERSION = "tsmom_vt", "0.1.0"
CONFIG = {"start": "2022-01-01", "oos_cut": "2024-01-01", "block": 20, "n_boot": 10000, "seed": 0, "alpha": 0.05}


def arms(sym):
    """Daily results of momentum, vol-targeted long-only and buy & hold for one coin."""
    d, fund = load(f"{sym}_last_1d"), load(f"{sym}_funding")
    var = pd.read_parquet(OUT / "vol_forecasts.parquet").loc[sym].GARCH
    var.index = pd.DatetimeIndex(var.index)
    var = var.reindex(d.index)
    w_mom = momentum.target_weights(d.close, var, momentum.CFG)
    w_lo = momentum.target_weights(d.close, var, dict(momentum.CFG, long_only=True))
    w_bh = pd.Series(1.0, index=d.index)
    start = max(pd.Timestamp(CONFIG["start"], tz="UTC"), w_mom.first_valid_index() + pd.Timedelta("1D"))
    return {name: daily.run_daily(d, w, fund, start) for name, w in
            (("momentum", w_mom), ("vol-target long", w_lo), ("buy & hold", w_bh))}


def stats(res):
    r = res.net
    s = daily.summary(r)
    s |= {"days": len(r), "turnover / yr": (res.weight.diff().abs().sum()) / len(r) * 365,
          "cost paid": res.cost.sum(), "funding paid": res.funding.sum(), "long share": (res.weight > 0).mean(),
          "short share": (res.weight < 0).mean(), "mean |w|": res.weight.abs().mean(),
          "worst intraday": res.worst_intraday.min(), "liquidations": int(res.liquidated.sum())}
    return s


def tests(mom, bh):
    idx = evaluate.block_indices(len(mom), CONFIG["block"], CONFIG["n_boot"], CONFIG["seed"])
    m, b = mom.to_numpy(), bh.to_numpy()
    p_mean = float((m[idx].mean(axis=1) <= 0).mean())
    diff = evaluate.sharpe(m[idx]) - evaluate.sharpe(b[idx])
    return {"p (mean ≤ 0)": p_mean, "Sharpe diff vs B&H": evaluate.sharpe(m) - evaluate.sharpe(b),
            "diff CI low": np.quantile(diff, 0.025), "diff CI high": np.quantile(diff, 0.975),
            "p (Sharpe ≤ B&H)": float((diff <= 0).mean())}


def run_all():
    res = {s: arms(s) for s in SYMBOLS}
    res["portfolio (equal weight)"] = {k: pd.DataFrame({"net": pd.concat([res[s][k].net for s in SYMBOLS], axis=1)
                                                        .mean(axis=1, skipna=False)}).dropna()
                                       for k in res[SYMBOLS[0]]}
    keep = {}
    for name, r in res.items():
        names = [f"{s}_last_1d" for s in SYMBOLS] + [f"{s}_funding" for s in SYMBOLS] + [f"{s}_last_15m" for s in SYMBOLS]
        s = daily.summary(r["momentum"].net)
        g = daily.summary(r["momentum"].gross) if "gross" in r["momentum"] else {}
        tid = trials.log_trial({
            "strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "1d",
            "data_start": str(r["momentum"].index[0]), "data_end": str(r["momentum"].index[-1]),
            "data_hash": trials.data_hash([PROCESSED / f"{n}.parquet" for n in names]),
            "params": {"symbol": name, "signal": momentum.CFG, "vol_model": "GARCH(1,1) article 8",
                       "backtest": daily.CFG},
            "costs": daily.CFG | {"funding": "real fundingTime and rate"},
            "gross": g, "net": s})
        keep[name] = tid
        pd.concat({k: v for k, v in r.items()}, names=["arm"]).to_parquet(OUT / "trades" / f"{tid}.parquet")
        print(tid, name, {k: round(v, 3) for k, v in s.items()}, flush=True)


def report():
    log = pd.read_csv(OUT / "trials.csv")
    mine = log[log.strategy == STRATEGY]
    ids = {json.loads(p)["symbol"]: t for t, p in zip(mine.trial_id, mine.params)}
    fresh = {s: arms(s) for s in SYMBOLS}
    rows, tst = {}, {}
    cut = pd.Timestamp(CONFIG["oos_cut"], tz="UTC")
    for name, tid in ids.items():
        saved = pd.read_parquet(OUT / "trades" / f"{tid}.parquet")
        arm = {k: saved.xs(k, level="arm") for k in saved.index.get_level_values("arm").unique()}
        if name in fresh:
            for k, v in fresh[name].items():
                pd.testing.assert_frame_equal(v, arm[k], check_freq=False, check_names=False)
        for k, v in arm.items():
            st = stats(v) if "weight" in v else daily.summary(v.net)
            st |= {"IS Sharpe": daily.summary(v.net[v.index < cut])["Sharpe"],
                   "OOS Sharpe": daily.summary(v.net[v.index >= cut])["Sharpe"], "trial": tid}
            rows[f"{name} — {k}"] = st
        tst[name] = tests(arm["momentum"].net, arm["buy & hold"].net)
    table = pd.DataFrame(rows).T.rename_axis("coin — arm")
    tt = pd.DataFrame(tst).T.rename_axis("coin (momentum)")
    btc = tt.loc["BTCUSDT"]
    holm = evaluate.holm([btc["p (mean ≤ 0)"], btc["p (Sharpe ≤ B&H)"]])
    supported = bool((holm < CONFIG["alpha"]).all())
    pct = ["CAGR", "ann vol", "max DD", "worst month", "cost paid", "funding paid", "long share", "short share",
           "worst intraday"]
    show = table.copy()
    for c in pct:
        show[c] = show[c].map(lambda v: f"{v:.1%}" if pd.notna(v) else "")
    first = next(iter(fresh.values()))["momentum"].index
    rep = [
        "# Research article 9 — daily momentum sized by GARCH volatility\n",
        "## Hypothesis\n",
        "Holding each coin long or short by the sign of its 20/60/120-day return, sized to a 40% annual volatility "
        "target with the GARCH forecast, earns a positive return after costs and funding, with a higher Sharpe "
        "than buy & hold.\n",
        "## Method\n",
        "Declared before any momentum return was computed: `research/article9/design.md`. Data "
        f"{', '.join(SYMBOLS)} daily, trading {first[0]:%Y-%m-%d} → {first[-1]:%Y-%m-%d} (holdout ≥ 2025-12-03 "
        "excluded). Costs 0.05% + 0.01% per unit traded, real funding. Paired block bootstrap of days "
        f"(block {CONFIG['block']}, {CONFIG['n_boot']} draws, seed {CONFIG['seed']}). The coin results were "
        "recomputed and matched the saved logs exactly.\n",
        "## Result\n", fmt(show),
        "\n**Tests (momentum)**\n", fmt(tt),
        f"\nBTC primary tests, Holm over 2: p = {holm[0]:.3f} (mean ≤ 0), {holm[1]:.3f} (Sharpe ≤ buy & hold).\n",
        "\n## Conclusion\n",
        ("**Supported on BTC** by the declared rule." if supported else
         "**Not supported on BTC** by the declared rule (both Holm p < 0.05 required). No parameter is changed."),
        "\nFour years of daily data is a short sample for a trend strategy; the result is reported as it is.\n",
    ]
    (OUT / "article9" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article9" / "report.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    run_all() if ap.parse_args().run else report()
