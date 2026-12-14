"""Phase 3 Monte Carlo B (design.md section 5): dependence and drawdown risk of the real BTCUSDT trade records
T00101-T00104. No trade is created or modified. Run: python -m research.phase3.mcb
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.validation import montecarlo as mc
from research.phase3 import lib
from research.phase3.run import DESIGN, SEED, clean, sha256

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ["T00101", "T00102", "T00103", "T00104"]
N_PATHS, BLOCK = 10000, 5


def study(tid, rng):
    tr = pd.read_parquet(ROOT / "research" / "trades" / f"{tid}_trades.parquet")
    r = tr["net_r"].to_numpy(float)
    q, p_lb, rho = lib.ljung_box(r, 5)
    runs, mu, p_runs = lib.runs_test(r > 0)
    paths = mc.resample_block(r, N_PATHS, len(r), BLOCK, rng)
    streak = mc.longest_loss_run(paths)
    observed_streak = int(mc.longest_loss_run(r[None, :])[0])
    risk = {}
    for f in (0.005, 0.01):
        dd = mc.max_drawdown(mc.equity_paths(paths, f))
        final = mc.equity_paths(paths, f)[:, -1] - 1
        risk[f"{f:g}"] = {"p_dd_ge_20pct": float((dd >= 0.2).mean()), "p_dd_ge_30pct": float((dd >= 0.3).mean()),
                          "dd_p50": float(np.median(dd)), "dd_p95": float(np.quantile(dd, 0.95)),
                          "p_final_loss": float((final < 0).mean()),
                          "final_p05_p50_p95": [float(x) for x in np.quantile(final, [0.05, 0.5, 0.95])]}
    wins = r[r > 0]
    losses = r[r < 0]
    return {"trial": tid, "n": len(r), "first": str(tr.entry_time.min()), "last": str(tr.exit_time.max()),
            "mean_net_r": float(r.mean()), "win_rate_observed": float((r > 0).mean()),
            "profit_factor_observed": float(wins.sum() / -losses.sum()) if len(losses) else np.nan,
            "mean_r_ci_block5": [float(x) for x in np.quantile(paths.mean(1), [0.025, 0.975])],
            "ljung_box_q5": q, "ljung_box_p": p_lb, "acf_1_5": rho, "runs": runs, "runs_expected": mu,
            "runs_p": p_runs, "observed_longest_loss_streak": observed_streak,
            "loss_streak_block5": {"p50": float(np.median(streak)), "p95": float(np.quantile(streak, 0.95)),
                                   "p99": float(np.quantile(streak, 0.99))},
            "risk": risk}


def main():
    rng = np.random.default_rng(SEED)
    res = [study(t, rng) for t in SOURCE]
    out = Path(__file__).parent / "output" / "BTC"
    out.mkdir(parents=True, exist_ok=True)
    (out / "mcb.json").write_text(json.dumps(clean(res), indent=1), encoding="utf-8")
    files = [ROOT / "research" / "trades" / f"{t}_trades.parquet" for t in SOURCE]
    tid = log_trial({"strategy": "phase3_montecarlo_trades", "strategy_version": "1.0", "status": "ok",
                     "timeframe": "trade-level", "data_start": min(x["first"] for x in res)[:10],
                     "data_end": max(x["last"] for x in res)[:10], "data_hash": data_hash(files),
                     "params": {"source_trials": SOURCE, "n_paths": N_PATHS, "block": BLOCK, "risk": [0.005, 0.01],
                                "seed": SEED, "design": "research/phase3/design.md", "design_sha256": sha256(DESIGN)},
                     "costs": "net_r from the source trials (fees, slippage, funding as modelled there)",
                     "gross": "", "net": {x["trial"]: round(x["mean_net_r"], 4) for x in res},
                     "other": json.dumps(clean([{k: x[k] for k in ("trial", "ljung_box_p", "runs_p", "loss_streak_block5")}
                                                for x in res]))})
    print(tid)
    for x in res:
        print(x["trial"], x["n"], f"meanR {x['mean_net_r']:+.3f} CI {x['mean_r_ci_block5']}",
              f"win {x['win_rate_observed']:.2f} PF {x['profit_factor_observed']:.2f}",
              f"LB p {x['ljung_box_p']:.3f} runs p {x['runs_p']:.3f}", "streak obs", x["observed_longest_loss_streak"],
              x["loss_streak_block5"], x["risk"])


if __name__ == "__main__":
    main()
