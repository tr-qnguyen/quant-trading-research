"""Research article 2: wide stop + no trend filter (design: research/article2/design.md).
Run: python -m research.article2.run -> research/article2/report.md. Recomputes the logged trials, adds no trial.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import engine
from lab.data.store import load
from lab.signals import ict
from lab.validation import evaluate
from research.article1.run import fmt, reproduce

OUT = Path(__file__).parents[1]                # research/
CONFIG = {
    "pairs": {"L0 first": ("T00069", "T00065"), "L0 fixed": ("T00070", "T00066"),
              "L4 first": ("T00071", "T00067"), "L4 fixed": ("T00072", "T00068")},   # (wide stop, swing stop)
    "oos_cut": "2024-01-01", "block": 10, "n_boot": 10000, "seed": 0, "alpha": 0.05, "t_reference": 3.0,
}


def main():
    trials = pd.read_csv(OUT / "trials.csv").set_index("trial_id", drop=False)
    bars = {k: load(f"BTCUSDT_last_{k}") for k in ict.FREQ}
    mark, funding = load("BTCUSDT_mark_15m"), load("BTCUSDT_funding")
    for wide, _ in CONFIG["pairs"].values():
        reproduce(trials.loc[wide], bars, mark, funding)

    cut = pd.Timestamp(CONFIG["oos_cut"], tz="UTC")
    rows, primary, secondary = {}, {}, {}
    for name, (w_id, s_id) in CONFIG["pairs"].items():
        w, s = (pd.read_parquet(OUT / "trades" / f"{i}.parquet") for i in (w_id, s_id))
        for label, tr, tid in (("wide stop", w, w_id), ("swing stop", s, s_id)):
            oos = evaluate.split_by_time(tr, cut)[1]
            rows[f"{name} {label}"] = {
                "trial": tid, "trades": len(tr), "mean R gross": tr.gross_r.mean(), "mean R net": tr.net_r.mean(),
                "t net (full)": evaluate.t_test_mean(tr.net_r)[0], "cost R/trade": (tr.gross_r - tr.net_r).mean(),
                "median leverage": tr.leverage.median(), "win rate": (tr.net_r > 0).mean(),
                "OOS trades": len(oos), "OOS mean R net": oos.net_r.mean()}
        wo, so = (evaluate.split_by_time(t, cut)[1].net_r.to_numpy() for t in (w, s))
        ci = evaluate.bootstrap_ci(wo, [CONFIG["block"]], CONFIG["n_boot"], CONFIG["seed"]).iloc[0]
        primary[name] = {"OOS mean R net": wo.mean(), "CI low": ci.ci_low, "CI high": ci.ci_high,
                         "p (H0: mean ≤ 0)": ci.p_mean_le_0}
        lo, hi, p = evaluate.bootstrap_diff(wo, so, CONFIG["block"], CONFIG["n_boot"], CONFIG["seed"])
        secondary[name] = {"OOS diff (wide − swing)": wo.mean() - so.mean(), "CI low": lo, "CI high": hi,
                           "p (H0: diff ≤ 0)": p}
    primary = pd.DataFrame(primary).T.rename_axis("config")
    primary["p Holm"] = evaluate.holm(primary["p (H0: mean ≤ 0)"].to_numpy())
    secondary = pd.DataFrame(secondary).T.rename_axis("comparison")
    secondary["p Holm"] = evaluate.holm(secondary["p (H0: diff ≤ 0)"].to_numpy())
    winners = primary[primary["p Holm"] < CONFIG["alpha"]].index.tolist()
    better = secondary[secondary["p Holm"] < CONFIG["alpha"]].index.tolist()
    exp = pd.DataFrame(rows).T.rename_axis("arm")
    best_t = float(exp["t net (full)"].max())

    m = bars["15m"]
    rep = [
        "# Research article 2 — wide stop without the trend filter\n",
        "## Hypothesis\n",
        "Placing the stop beyond both the nearest unswept swing and the zone's far edge cuts costs per R enough for "
        "the unfiltered ICT FVG setup to have a positive out-of-sample EV after costs.\n",
        "## Method\n",
        "Declared before the trials were run: `research/article2/design.md`. "
        f"Data BTCUSDT {m.index[0]:%Y-%m-%d} → {m.index[-1]:%Y-%m-%d} (holdout excluded); out of sample = entries "
        f"from {CONFIG['oos_cut']}. Engine {engine.ENGINE_VERSION}. Block bootstrap (block {CONFIG['block']} trades, "
        f"{CONFIG['n_boot']} draws, seed {CONFIG['seed']}), Holm over 4 configurations. The 4 wide-stop trials were "
        "recomputed from their logged parameters and matched the saved trade logs exactly.\n",
        "## Experiment\n",
        fmt(exp),
        "\n## Result\n",
        "**Primary: is the OOS mean net R of the wide-stop variant above 0?**\n",
        fmt(primary),
        "\n**Secondary: wide stop vs swing stop, OOS**\n",
        fmt(secondary),
        "\n## Conclusion\n",
        (f"Positive OOS EV with Holm p < {CONFIG['alpha']}: {', '.join(winners)}." if winners else
         f"**No configuration shows a positive out-of-sample EV** at Holm p < {CONFIG['alpha']}."),
        (f" The wide stop beats the swing stop out of sample for: {', '.join(better)}." if better else
         " The wide stop is not significantly better than the swing stop out of sample."),
        f" Best full-period t-stat of the 8 arms: {best_t:.2f} (reference t ≈ {CONFIG['t_reference']}).",
        f"\nTrials in the log at the time of this report: {len(trials)}. Negative results are kept (SPEC).\n",
    ]
    (OUT / "article2" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article2" / "report.md")


if __name__ == "__main__":
    main()
