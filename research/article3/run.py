"""Research article 3: the frozen BTC candidate on ETH and SOL (design: research/article3/design.md).
Run: python -m research.article3.run -> research/article3/report.md. Recomputes the logged trials, adds no trial.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import engine
from lab.data.store import load
from lab.signals import ict
from lab.validation import evaluate
from research.article1.run import fmt

OUT = Path(__file__).parents[1]                # research/
CONFIG = {
    "trials": {"ETHUSDT": "T00073", "SOLUSDT": "T00074"},
    "btc_reference": "T00070",
    "block": 10, "n_boot": 10000, "seed": 0, "alpha": 0.05,
}


def reproduce(trial):
    p = json.loads(trial.params)
    sym = p["symbol"]
    bars = {k: load(f"{sym}_last_{k}") for k in ict.FREQ}
    trades, _ = engine.run_backtest(ict.ict_setups(bars, p["signal"]), bars["15m"], load(f"{sym}_mark_15m"),
                                    load(f"{sym}_funding"), p["backtest"])
    pd.testing.assert_frame_equal(trades, pd.read_parquet(OUT / "trades" / f"{trial.trial_id}.parquet"),
                                  check_dtype=False)
    return bars["15m"].index[0], bars["15m"].index[-1]


def describe(tr):
    r = tr.net_r.to_numpy()
    ci = evaluate.bootstrap_ci(r, [CONFIG["block"]], CONFIG["n_boot"], CONFIG["seed"]).iloc[0]
    return {"trades": len(r), "mean R gross": tr.gross_r.mean(), "mean R net": r.mean(),
            "t net": evaluate.t_test_mean(r)[0], "CI low": ci.ci_low, "CI high": ci.ci_high,
            "p (H0: mean ≤ 0)": ci.p_mean_le_0, "win rate": (r > 0).mean(), "cost R/trade": (tr.gross_r - r).mean(),
            "median leverage": tr.leverage.median(), "liquidations": int((tr.exit_reason == "liquidation").sum())}


def main():
    trials = pd.read_csv(OUT / "trials.csv").set_index("trial_id", drop=False)
    spans = {s: reproduce(trials.loc[t]) for s, t in CONFIG["trials"].items()}
    trades = {s: pd.read_parquet(OUT / "trades" / f"{t}.parquet") for s, t in CONFIG["trials"].items()}
    pooled = pd.concat(trades.values()).sort_values("entry_time")
    btc = pd.read_parquet(OUT / "trades" / f"{CONFIG['btc_reference']}.parquet")

    table = {f"{s} ({CONFIG['trials'][s]})": describe(tr) for s, tr in trades.items()}
    table["ETH + SOL pooled (primary)"] = describe(pooled)
    table[f"BTC reference ({CONFIG['btc_reference']}, design sample)"] = describe(btc)
    table = pd.DataFrame(table).T.rename_axis("sample")
    holm = evaluate.holm([table.iloc[0]["p (H0: mean ≤ 0)"], table.iloc[1]["p (H0: mean ≤ 0)"]])
    table["p Holm (coins)"] = list(holm) + [np.nan, np.nan]
    yearly = pd.DataFrame({s: tr.groupby(tr.entry_time.dt.year).net_r.mean() for s, tr in
                           {**trades, "BTC (T00070)": btc}.items()}).T.rename_axis("coin")

    p_pooled = table.loc["ETH + SOL pooled (primary)", "p (H0: mean ≤ 0)"]
    both_positive = all(table.iloc[i]["mean R net"] > 0 for i in (0, 1))
    supported = p_pooled < CONFIG["alpha"] and both_positive
    rep = [
        "# Research article 3 — the frozen BTC candidate on ETH and SOL\n",
        "## Hypothesis\n",
        "The best BTC candidate (layer 0, no trend filter, wide stop, fixed 2R net take-profit) has a positive EV "
        "after costs on coins it was not designed on.\n",
        "## Method\n",
        "Declared before any ETH/SOL data was examined: `research/article3/design.md`. Data: "
        + "; ".join(f"{s} {a:%Y-%m-%d} → {b:%Y-%m-%d}" for s, (a, b) in spans.items())
        + " (holdout ≥ 2025-12-03 excluded for every symbol). Same signal and engine parameters as the BTC trial "
        f"{CONFIG['btc_reference']}; per-coin exchange limits as declared. Block bootstrap (block {CONFIG['block']} "
        f"trades, {CONFIG['n_boot']} draws, seed {CONFIG['seed']}). Both trials were recomputed from their logged "
        "parameters and matched the saved trade logs exactly.\n",
        "## Result\n",
        fmt(table),
        "\n### Mean net R by entry year\n",
        fmt(yearly),
        "\n## Conclusion\n",
        ("**Supported:** pooled p < 0.05 and both coins positive. Proposed next step: the single BTC holdout test "
         "of this exact candidate." if supported else
         f"**Not supported** (pooled p = {p_pooled:.3f}, both coins positive: {both_positive}). By the declared "
         "rule the candidate is rejected; no parameter is changed to rescue it."),
        f"\nTrials in the log at the time of this report: {len(trials)}. Negative results are kept (SPEC).\n",
    ]
    (OUT / "article3" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article3" / "report.md")


if __name__ == "__main__":
    main()
