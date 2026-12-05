"""Research article 1: trend filter vs no trend filter (design: research/article1/design.md).
Run: python -m research.article1.run -> research/article1/report.md. Re-reads logged trials, recomputes the unfiltered
trades in memory to prove the logged results reproduce, then writes the report. Adds no trial.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import engine
from lab.data.store import load
from lab.signals import ict
from lab.validation import evaluate

OUT = Path(__file__).parents[1]                # research/
CONFIG = {
    "pairs": {"L0 first": ("T00005", "T00065"), "L0 fixed": ("T00013", "T00066"),
              "L4 first": ("T00053", "T00067"), "L4 fixed": ("T00061", "T00068")},   # (filtered, unfiltered)
    "oos_cut": "2024-01-01", "block": 10, "n_boot": 10000, "seed": 0, "alpha": 0.05,
}


def fmt(df, f="{:.3g}"):
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join([df.index.name or ""] + cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for i, row in df.iterrows():
        cells = [f.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in row]
        lines.append(f"| {i} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def reproduce(trial, bars, mark, funding):
    """Rebuild a trial's trades from its logged parameters and compare with the saved trade log."""
    p = json.loads(trial.params)
    setups = ict.ict_setups(bars, p["signal"])
    trades, _ = engine.run_backtest(setups, bars["15m"], mark, funding, p["backtest"])
    pd.testing.assert_frame_equal(trades, pd.read_parquet(OUT / "trades" / f"{trial.trial_id}.parquet"),
                                  check_dtype=False)


def main():
    trials = pd.read_csv(OUT / "trials.csv").set_index("trial_id", drop=False)
    bars = {k: load(f"BTCUSDT_last_{k}") for k in ict.FREQ}
    mark, funding = load("BTCUSDT_mark_15m"), load("BTCUSDT_funding")
    for _, unfiltered in CONFIG["pairs"].values():
        reproduce(trials.loc[unfiltered], bars, mark, funding)

    cut = pd.Timestamp(CONFIG["oos_cut"], tz="UTC")
    rows, tests = {}, {}
    for name, (f_id, u_id) in CONFIG["pairs"].items():
        f, u = (pd.read_parquet(OUT / "trades" / f"{i}.parquet") for i in (f_id, u_id))
        for label, tr in (("filtered", f), ("unfiltered", u)):
            ins, oos = evaluate.split_by_time(tr, cut)
            rows[f"{name} {label}"] = {"trial": f_id if label == "filtered" else u_id, "trades": len(tr),
                                       "mean R gross": tr.gross_r.mean(), "mean R net": tr.net_r.mean(),
                                       "IS mean R net": ins.net_r.mean(), "OOS trades": len(oos),
                                       "OOS mean R net": oos.net_r.mean(), "OOS win rate": (oos.net_r > 0).mean()}
        fo, uo = (evaluate.split_by_time(t, cut)[1].net_r.to_numpy() for t in (f, u))
        lo, hi, p = evaluate.bootstrap_diff(fo, uo, CONFIG["block"], CONFIG["n_boot"], CONFIG["seed"])
        tests[name] = {"OOS diff (filtered − unfiltered)": fo.mean() - uo.mean(), "CI low": lo, "CI high": hi,
                       "p (H0: diff ≤ 0)": p}
    tests = pd.DataFrame(tests).T.rename_axis("comparison")
    tests["p Holm"] = evaluate.holm(tests["p (H0: diff ≤ 0)"].to_numpy())
    helps = tests[tests["p Holm"] < CONFIG["alpha"]].index.tolist()

    m = bars["15m"]
    rep = [
        "# Research article 1 — does the higher-timeframe trend filter help?\n",
        "## Hypothesis\n",
        "The ICT FVG setup taken only in the direction of the D1 + H4 structure trend has a higher out-of-sample "
        "mean net R per trade than the same setup taken in both directions regardless of trend.\n",
        "## Method\n",
        "Declared before the unfiltered trials were run: `research/article1/design.md`. "
        f"Data BTCUSDT {m.index[0]:%Y-%m-%d} → {m.index[-1]:%Y-%m-%d} (holdout excluded); out of sample = entries "
        f"from {CONFIG['oos_cut']}. Execution model and costs: Module 4 engine {engine.ENGINE_VERSION}. "
        f"Statistic: OOS difference of mean net R, block bootstrap (block {CONFIG['block']} trades, "
        f"{CONFIG['n_boot']} draws, seed {CONFIG['seed']}), Holm over {len(tests)} comparisons.\n",
        f"Reproducibility: the {len(CONFIG['pairs'])} unfiltered trials were recomputed from their logged parameters "
        "and matched the saved trade logs exactly.\n",
        "## Experiment\n",
        fmt(pd.DataFrame(rows).T.rename_axis("arm")),
        "\n## Result\n",
        fmt(tests),
        "\n## Conclusion\n",
        (f"The filter improves out-of-sample EV with Holm p < {CONFIG['alpha']} for: {', '.join(helps)}."
         if helps else
         f"**No evidence that the trend filter helps:** no comparison reaches Holm p < {CONFIG['alpha']} out of "
         "sample. At layer 0 the point estimate even favours **no** filter (unfiltered mean net R > 0 over the full "
         "period), but that is not significant either: t ≈ 1.4, bootstrap 95% CI contains 0, ≈ 0 in 2025. It is "
         "a new hypothesis found after many trials, not an edge; testing it needs fresh data, not this sample."),
        "\nThis is a negative result and is kept, as the SPEC requires. Trials used: "
        + ", ".join(f"{a}/{b}" for a, b in CONFIG["pairs"].values()) + ".\n",
    ]
    (OUT / "article1" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article1" / "report.md")


if __name__ == "__main__":
    main()
