"""Research article 5: does bar-level order flow / volume profile predict price? (design: research/article5/design.md)
Run: python -m research.article5.run -> research/article5/report.md. Predictive tests only: no backtest, no trial.
"""
from pathlib import Path

import pandas as pd

from lab.data.store import load
from lab.signals import orderflow as of
from lab.validation import evaluate
from research.article1.run import fmt

OUT = Path(__file__).parents[1]                # research/
CONFIG = {"symbols": ["BTCUSDT", "ETHUSDT", "SOLUSDT"], "horizons": [4, 16], "oos_cut": "2024-01-01",
          "block": 10, "n_boot": 10000, "seed": 0, "alpha": 0.05, "cost_bps": 12.0}


def bars(sym):
    m = load(f"{sym}_last_15m")
    return m.join(load(f"{sym}_flow_15m")[["taker_buy_volume"]], how="inner")


def predictive_table(data, rules, config=CONFIG):
    """Per rule × horizon: pooled outcome statistics over all symbols (one row per test)."""
    cut = pd.Timestamp(config["oos_cut"], tz="UTC")
    rows = {}
    for name, rule in rules.items():
        sides = {s: rule(m) for s, m in data.items()}
        for h in config["horizons"]:
            per = {s: of.outcomes(data[s], of.events(sides[s], h), h).assign(symbol=s) for s in data}
            pooled = pd.concat(per.values()).sort_values("signal_time")
            ci = evaluate.bootstrap_ci(pooled.bps.to_numpy(), [config["block"]], config["n_boot"],
                                       config["seed"]).iloc[0]
            oos = pooled[pooled.signal_time >= cut]
            row = {"events": len(pooled), "mean bps": pooled.bps.mean(), "CI low": ci.ci_low, "CI high": ci.ci_high,
                   "p": ci.p_mean_le_0, "win rate": (pooled.bps > 0).mean(),
                   "IS mean": pooled[pooled.signal_time < cut].bps.mean(), "OOS mean": oos.bps.mean()}
            row |= {f"OOS {s[:3]}": oos[oos.symbol == s].bps.mean() for s in data}
            rows[f"{name}, h={h}"] = row
    table = pd.DataFrame(rows).T.rename_axis("rule, horizon (M15 bars)")
    table["p Holm"] = evaluate.holm(table.p.to_numpy())
    oos_all = table[[f"OOS {s[:3]}" for s in data]].gt(0).all(axis=1)
    table["tradable"] = (table["p Holm"] < config["alpha"]) & (table["mean bps"] >= config["cost_bps"]) & oos_all
    return table


def main():
    data = {s: bars(s) for s in CONFIG["symbols"]}
    table = predictive_table(data, of.RULES)
    signif = table.index[table["p Holm"] < CONFIG["alpha"]].tolist()
    tradable = table.index[table.tradable].tolist()

    m = data["BTCUSDT"]
    rep = [
        "# Research article 5 — does bar-level order flow / volume profile predict price?\n",
        "## Hypothesis\n",
        "Four pre-declared rules (delta momentum, CVD divergence, absorption, value-area re-entry) predict the "
        "direction of the next 1 h / 4 h move by more than a round-trip cost.\n",
        "## Method\n",
        f"Declared before computing any feature on real data: `research/article5/design.md`. Data: "
        f"{', '.join(CONFIG['symbols'])} M15, {m.index[0]:%Y-%m-%d} → {m.index[-1]:%Y-%m-%d} (holdout ≥ 2025-12-03 "
        "excluded). Taker buy volume from the raw Binance kline files (volume checked equal to the backtest bars). "
        "Outcome = side × return from the next open to the close h bars later, in bps, **GROSS** (no costs). "
        f"Events of a rule do not overlap. 3 coins pooled; block bootstrap (block {CONFIG['block']} events, "
        f"{CONFIG['n_boot']} draws, seed {CONFIG['seed']}); Holm over {len(table)} tests. Out of sample = from "
        f"{CONFIG['oos_cut']}. Cost bar ≈ {CONFIG['cost_bps']:.0f} bps per round trip.\n",
        "## Result (bps, GROSS)\n",
        fmt(table),
        "\n## Conclusion\n",
        (f"Statistically significant (Holm p < {CONFIG['alpha']}): {', '.join(signif)}. " if signif else
         f"**No rule predicts the move** at Holm p < {CONFIG['alpha']}. "),
        (f"Tradable after costs by the declared bar: {', '.join(tradable)} → next step: a declared strategy "
         "backtest." if tradable else
         f"**None clears the declared bar** (Holm p < {CONFIG['alpha']}, mean ≥ {CONFIG['cost_bps']:.0f} bps, "
         "OOS positive on every coin). No threshold is changed to rescue a rule."),
        "\nNo backtest trial was added (predictive test); these tests are counted in the multiple-testing record.\n",
    ]
    (OUT / "article5" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article5" / "report.md")


if __name__ == "__main__":
    main()
