"""Research article 6: footprint, large-trade bubbles, delta divergence (design: research/article6/design.md).
Run after `python -m lab.data.aggtrades --symbol ...` for each coin: python -m research.article6.run
-> research/article6/report.md. Predictive tests only: no backtest, no trial.
"""
from pathlib import Path

import pandas as pd

from lab.data.aggtrades import load_aggflow
from lab.signals import orderflow as of
from lab.validation import evaluate
from research.article1.run import fmt
from research.article5.run import CONFIG as A5_CONFIG, bars, predictive_table

OUT = Path(__file__).parents[1]                # research/
CONFIG = dict(A5_CONFIG, symbols=["BTCUSDT"])   # owner's choice 2026-12-04: BTC only (design amendment)
AGG_COLS = ["big_buy", "big_sell", "stack_buy_low", "stack_buy_high", "stack_sell_low", "stack_sell_high"]


def data_for(sym):
    m = bars(sym)
    agg = load_aggflow(sym)
    # aggTrades volume differs from klines only by trades on a bar boundary (research/article6/design.md)
    return m.join(agg[AGG_COLS], how="left"), (agg.volume.reindex(m.index) - m.volume).abs().gt(1e-6 * m.volume).mean()


def main():
    data, off = {}, {}
    for s in CONFIG["symbols"]:
        data[s], off[s] = data_for(s)
        assert data[s].big_buy.notna().sum() > 0.9 * len(data[s]), f"{s}: aggTrades features incomplete"
    table = predictive_table(data, of.RULES6, CONFIG)
    a5 = predictive_table(data, of.RULES, CONFIG)
    n_joint = int((evaluate.holm(pd.concat([table.p, a5.p]).to_numpy()) < CONFIG["alpha"]).sum())
    signif = table.index[table["p Holm"] < CONFIG["alpha"]].tolist()
    tradable = table.index[table.tradable].tolist()
    m = data["BTCUSDT"]
    rep = [
        "# Research article 6 — footprint, large-trade bubbles and delta divergence\n",
        "## Hypothesis\n",
        "Five pre-declared rules built from every aggressive trade (stacked imbalances, large-trade bubbles, "
        "delta-divergence candles) predict the next 1 h / 4 h move by more than a round-trip cost.\n",
        "## Method\n",
        "Declared before any outcome was computed: `research/article6/design.md`. Data: Binance aggTrades "
        f"{', '.join(CONFIG['symbols'])}, {m.index[0]:%Y-%m-%d} → {m.index[-1]:%Y-%m-%d} (holdout ≥ 2025-12-03 "
        "excluded), aggregated to M15 footprints. Share of bars whose aggTrades volume differs from the kline "
        "volume (trades on a bar boundary): " + ", ".join(f"{s} {v:.1%}" for s, v in off.items()) + ". "
        "Outcome = side × return from the next open to the close h bars later, bps, **GROSS**. BTC only (design amendment); "
        f"block bootstrap (block {CONFIG['block']}, {CONFIG['n_boot']} draws, seed {CONFIG['seed']}); Holm over "
        f"{len(table)} tests. Out of sample from {CONFIG['oos_cut']}. Cost bar ≈ {CONFIG['cost_bps']:.0f} bps.\n",
        "## Result (bps, GROSS)\n",
        fmt(table),
        "\n## Conclusion\n",
        (f"Significant (Holm p < {CONFIG['alpha']}): {', '.join(signif)}. " if signif else
         f"**No rule predicts the move** at Holm p < {CONFIG['alpha']}. "),
        (f"Tradable after costs by the declared bar: {', '.join(tradable)} → next step: a declared strategy "
         "backtest." if tradable else
         f"**None clears the declared bar** (Holm p < {CONFIG['alpha']}, mean ≥ {CONFIG['cost_bps']:.0f} bps, OOS "
         "positive on every coin). No threshold is changed to rescue a rule."),
        f"\nMultiple testing: with article 5 there are {len(table) + len(a5)} order-flow tests; Holm over all of "
        f"them leaves {n_joint} significant.\n",
    ]
    (OUT / "article6" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article6" / "report.md")


if __name__ == "__main__":
    main()
