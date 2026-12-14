"""Monte Carlo G1 (trade-level) and G2 (regime-conditional) on the real mtf_momentum layer-1 trade records
T00101-T00112 (BTC, NQ=F, ES=F; all trades before the 2025-12-03 holdout cutoff).

Run: python -m research.montecarlo.run
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.validation import montecarlo as mc
from research.foundation.series import LOADERS

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "output"
SOURCE_TRIALS = [f"T{i:05d}" for i in range(101, 113)]
PRICE_SERIES = {"BTC": "BTC", "NQ": "NQ_FUT", "ES": "ES_FUT"}
CONFIG = {"n_paths": 10000, "risk_per_trade": 0.01, "block": 5, "cost_mult": [1.0, 2.0], "ruin_dd": 0.5,
          "seed": 20261209, "regime": {"vol_window": 20, "mom_window": 130, "vol_median": "expanding, >=250 days"}}


def holm(pvals):
    order = np.argsort(pvals)
    adj, running = np.empty(len(pvals)), 0.0
    for k, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - k) * pvals[i]))
        adj[i] = running
    return adj


def one_sided_p_mean_gt0(r):
    from lab.validation.evaluate import norm_sf
    t = r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))
    return float(norm_sf(t)), float(t)


def study(tid, trials, rng):
    params = json.loads(trials.loc[tid, "params"])
    market = params["market"]
    tr = pd.read_parquet(ROOT / "research" / "trades" / f"{tid}_trades.parquet")
    r = tr["net_r"].to_numpy(float)
    close = LOADERS[PRICE_SERIES[market]](cut=True)["close"].dropna()
    reg = mc.entry_regimes(tr["signal_time"], close, CONFIG["regime"]["vol_window"], CONFIG["regime"]["mom_window"])
    p, t = one_sided_p_mean_gt0(r)
    half = len(r) // 2
    res = {"trial": tid, "market": market, "method": params["signal"]["method"],
           "long_filter": params["signal"]["long_filter"], "n_trades": len(r),
           "first_trade": str(tr["entry_time"].min()), "last_trade": str(tr["exit_time"].max()),
           "mean_net_r": float(r.mean()), "mean_gross_r": float(tr["gross_r"].mean()), "t": t, "p_one_sided": p,
           "mean_net_r_first_half": float(r[:half].mean()), "mean_net_r_second_half": float(r[half:].mean()),
           "overlapping_trades": int((tr["entry_time"].iloc[1:].to_numpy() < tr["exit_time"].iloc[:-1].to_numpy()).sum()),
           "g1": {}, "g2": {}}
    n, risk = len(r), CONFIG["risk_per_trade"]
    for cm in CONFIG["cost_mult"]:
        rs = mc.stressed_r(tr["gross_r"], r, cm)
        res["g1"][f"iid_cost_x{cm:g}"] = mc.summarize(mc.resample_iid(rs, CONFIG["n_paths"], n, rng), risk, CONFIG["ruin_dd"])
        res["g1"][f"block{CONFIG['block']}_cost_x{cm:g}"] = mc.summarize(
            mc.resample_block(rs, CONFIG["n_paths"], n, CONFIG["block"], rng), risk, CONFIG["ruin_dd"])
    known = reg.notna().to_numpy()
    rk, gk = r[known], reg.to_numpy()[known]
    by = pd.DataFrame({"r": rk, "g": gk}).groupby("g")["r"].agg(["count", "mean", "std"])
    res["g2"]["unlabelled_trades"] = int((~known).sum())
    res["g2"]["by_regime"] = by.reset_index().to_dict("records")
    res["g2"]["historical_mix"] = mc.summarize(mc.resample_conditional(rk, gk, gk, CONFIG["n_paths"], rng), risk, CONFIG["ruin_dd"])
    pools = by[by["count"] >= 10]
    if len(pools):
        worst = pools["mean"].idxmin()
        res["g2"]["stress_all_" + worst] = mc.summarize(
            mc.resample_conditional(rk, gk, [worst] * n, CONFIG["n_paths"], rng), risk, CONFIG["ruin_dd"])
    return res, close


def main():
    trials = pd.read_csv(ROOT / "research" / "trials.csv").set_index("trial_id")
    rng = np.random.default_rng(CONFIG["seed"])
    results, files = [], []
    for tid in SOURCE_TRIALS:
        res, _ = study(tid, trials, rng)
        results.append(res)
        files.append(ROOT / "research" / "trades" / f"{tid}_trades.parquet")
    adj = holm(np.array([x["p_one_sided"] for x in results]))
    for x, a in zip(results, adj):
        x["p_holm_12"] = float(a)
    OUT.mkdir(exist_ok=True)
    (OUT / "results.json").write_text(json.dumps({"config": CONFIG, "results": results}, indent=1, default=str))
    tid = log_trial({
        "strategy": "montecarlo_g1_g2", "strategy_version": "1.0", "status": "ok", "timeframe": "trade-level",
        "data_start": min(x["first_trade"] for x in results)[:10], "data_end": max(x["last_trade"] for x in results)[:10],
        "data_hash": data_hash(files), "params": {"source_trials": SOURCE_TRIALS, **CONFIG},
        "costs": "net_r from source trials (their fee/slippage/funding); stress = cost x2 in R",
        "gross": {x["trial"]: round(x["mean_gross_r"], 4) for x in results},
        "net": {x["trial"]: round(x["mean_net_r"], 4) for x in results},
        "other": {x["trial"]: {"p_holm": round(x["p_holm_12"], 4),
                               "p_final_loss_x2": round(x["g1"]["block5_cost_x2"]["p_final_loss"], 3)} for x in results}})
    print(tid)
    for x in results:
        g, s = x["g1"]["block5_cost_x1"], x["g1"]["block5_cost_x2"]
        print(x["trial"], x["market"], x["method"], x["long_filter"], x["n_trades"], f"meanR {x['mean_net_r']:.3f}",
              f"pHolm {x['p_holm_12']:.3f}", f"halves {x['mean_net_r_first_half']:.2f}/{x['mean_net_r_second_half']:.2f}",
              f"P(loss) x1 {g['p_final_loss']:.2f} x2 {s['p_final_loss']:.2f}", f"DD95 {g['max_dd_p95']:.2f}",
              "regimes", {d['g']: (d['count'], round(d['mean'], 2)) for d in x["g2"]["by_regime"]},
              "stress", {k: round(v["p_final_loss"], 2) for k, v in x["g2"].items() if k.startswith("stress")})


if __name__ == "__main__":
    main()
