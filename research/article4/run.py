"""Research article 4: enter only after a reaction off the FVG (design: research/article4/design.md).
Run: python -m research.article4.run -> research/article4/report.md. Recomputes the logged trials, adds no trial.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from lab.validation import evaluate
from research.article1.run import fmt
from research.article3.run import describe, reproduce

OUT = Path(__file__).parents[1]                # research/
CONFIG = {
    "trials": {"BTCUSDT": ("T00075", "T00070"), "ETHUSDT": ("T00076", "T00073"),
               "SOLUSDT": ("T00077", "T00074")},   # (reaction, no reaction)
    "block": 10, "n_boot": 10000, "seed": 0, "alpha": 0.05,
}


def main():
    trials = pd.read_csv(OUT / "trials.csv").set_index("trial_id", drop=False)
    spans = {s: reproduce(trials.loc[r]) for s, (r, _) in CONFIG["trials"].items()}
    read = lambda tid: pd.read_parquet(OUT / "trades" / f"{tid}.parquet")
    react = {s: read(r) for s, (r, _) in CONFIG["trials"].items()}
    base = {s: read(b) for s, (_, b) in CONFIG["trials"].items()}
    pooled_r = pd.concat(react.values()).sort_values("entry_time")
    pooled_b = pd.concat(base.values()).sort_values("entry_time")

    table = {f"{s} reaction ({CONFIG['trials'][s][0]})": describe(tr) for s, tr in react.items()}
    table["3 coins pooled, reaction (primary)"] = describe(pooled_r)
    table["3 coins pooled, no reaction (article 3 arm)"] = describe(pooled_b)
    table = pd.DataFrame(table).T.rename_axis("sample")
    table["p Holm (coins)"] = list(evaluate.holm(table["p (H0: mean ≤ 0)"].to_numpy()[:3])) + [np.nan, np.nan]
    lo, hi, p_diff = evaluate.bootstrap_diff(pooled_r.net_r.to_numpy(), pooled_b.net_r.to_numpy(),
                                             CONFIG["block"], CONFIG["n_boot"], CONFIG["seed"])
    diff = pd.DataFrame({"pooled diff (reaction − none)": {
        "mean R net diff": pooled_r.net_r.mean() - pooled_b.net_r.mean(), "CI low": lo, "CI high": hi,
        "p (H0: diff ≤ 0)": p_diff}}).T.rename_axis("comparison")

    p_pooled = table.iloc[3]["p (H0: mean ≤ 0)"]
    all_positive = bool((table.iloc[:3]["mean R net"] > 0).all())
    supported = p_pooled < CONFIG["alpha"] and all_positive
    rep = [
        "# Research article 4 — enter only after a reaction off the FVG\n",
        "## Hypothesis\n",
        "Waiting until price has bounced 1 × ATR(14, M15) off the lowest (highest) point since the zone touch, "
        "within 8 M15 bars, gives the frozen article 3 candidate a positive EV after costs.\n",
        "## Method\n",
        "Declared before the trials were run: `research/article4/design.md`. Data: "
        + "; ".join(f"{s} {a:%Y-%m-%d} → {b:%Y-%m-%d}" for s, (a, b) in spans.items())
        + " (holdout ≥ 2025-12-03 excluded). Same data as articles 1–3 (not fresh; disclosed). Block bootstrap "
        f"(block {CONFIG['block']} trades, {CONFIG['n_boot']} draws, seed {CONFIG['seed']}). The 3 trials were "
        "recomputed from their logged parameters and matched the saved trade logs exactly.\n",
        "## Result\n",
        fmt(table),
        "\n**Secondary: does the reaction rule improve on entering at the touch?**\n",
        fmt(diff),
        "\n## Conclusion\n",
        ("**Supported:** pooled p < 0.05 and all coins positive." if supported else
         f"**Not supported** (pooled p = {p_pooled:.3f}, all coins positive: {all_positive}). By the declared "
         "rule the ICT FVG line of research is closed; no parameter is changed to rescue it."),
        f"\nTrials in the log at the time of this report: {len(trials)}. Negative results are kept (SPEC).\n",
    ]
    (OUT / "article4" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article4" / "report.md")


if __name__ == "__main__":
    main()
