# Research article 6 — footprint, large-trade bubbles and delta divergence

## Hypothesis

Five pre-declared rules built from every aggressive trade (stacked imbalances, large-trade bubbles, delta-divergence candles) predict the next 1 h / 4 h move by more than a round-trip cost.

## Method

Declared before any outcome was computed: `research/article6_design.md`. Data: Binance aggTrades BTCUSDT, 2021-01-01 → 2025-12-02 (holdout ≥ 2025-12-03 excluded), aggregated to M15 footprints. Share of bars whose aggTrades volume differs from the kline volume (trades on a bar boundary): BTCUSDT 17.0%. Outcome = side × return from the next open to the close h bars later, bps, **GROSS**. BTC only (design amendment); block bootstrap (block 10, 10000 draws, seed 0); Holm over 10 tests. Out of sample from 2024-01-01. Cost bar ≈ 12 bps.

## Result (bps, GROSS)

| rule, horizon (M15 bars) | events | mean bps | CI low | CI high | p | win rate | IS mean | OOS mean | OOS BTC | p Holm | tradable |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 delta-divergence candle, h=4 | 4.92e+03 | 0.0981 | -1.74 | 1.97 | 0.432 | 0.547 | 0.261 | -0.0884 | -0.0884 | 1 | False |
| D1 delta-divergence candle, h=16 | 3.63e+03 | 0.998 | -3.16 | 5.51 | 0.283 | 0.532 | 1.02 | 0.968 | 0.968 | 1 | False |
| F1 stacked imbalance, h=4 | 436 | -5.05 | -14.2 | 4.38 | 0.83 | 0.489 | -29.5 | 9.13 | 9.13 | 1 | False |
| F1 stacked imbalance, h=16 | 409 | -12.5 | -31.5 | 3.37 | 0.936 | 0.46 | -47.8 | 8.21 | 8.21 | 1 | False |
| F2 stacked imbalance retest, h=4 | 249 | -3.11 | -11.7 | 7.85 | 0.614 | 0.506 | -20.6 | 5.79 | 5.79 | 1 | False |
| F2 stacked imbalance retest, h=16 | 241 | -3.17 | -17 | 11.1 | 0.681 | 0.527 | -8.62 | -0.298 | -0.298 | 1 | False |
| B1 bubble flow, h=4 | 1.59e+04 | 0.43 | -0.631 | 1.51 | 0.213 | 0.477 | 0.359 | 0.52 | 0.52 | 1 | False |
| B1 bubble flow, h=16 | 6.64e+03 | 1.02 | -2.06 | 4.05 | 0.261 | 0.472 | 3.36 | -1.91 | -1.91 | 1 | False |
| B2 bubble at extreme, h=4 | 2.88e+03 | -1.09 | -4.22 | 2.22 | 0.723 | 0.542 | -1.07 | -1.12 | -1.12 | 1 | False |
| B2 bubble at extreme, h=16 | 2.06e+03 | -0.211 | -6.23 | 6.72 | 0.482 | 0.551 | 1.76 | -2.85 | -2.85 | 1 | False |

## Conclusion

**No rule predicts the move** at Holm p < 0.05. 
**None clears the declared bar** (Holm p < 0.05, mean ≥ 12 bps, OOS positive on every coin). No threshold is changed to rescue a rule.

Multiple testing: with article 5 there are 18 order-flow tests; Holm over all of them leaves 0 significant.
