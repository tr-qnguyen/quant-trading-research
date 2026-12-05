# Research article 5 — does bar-level order flow / volume profile predict price?

## Hypothesis

Four pre-declared rules (delta momentum, CVD divergence, absorption, value-area re-entry) predict the direction of the next 1 h / 4 h move by more than a round-trip cost.

## Method

Declared before computing any feature on real data: `research/article5_design.md`. Data: BTCUSDT, ETHUSDT, SOLUSDT M15, 2021-01-01 → 2025-12-02 (holdout ≥ 2025-12-03 excluded). Taker buy volume from the raw Binance kline files (volume checked equal to the backtest bars). Outcome = side × return from the next open to the close h bars later, in bps, **GROSS** (no costs). Events of a rule do not overlap. 3 coins pooled; block bootstrap (block 10 events, 10000 draws, seed 0); Holm over 8 tests. Out of sample = from 2024-01-01. Cost bar ≈ 12 bps per round trip.

## Result (bps, GROSS)

| rule, horizon (M15 bars) | events | mean bps | CI low | CI high | p | win rate | IS mean | OOS mean | OOS BTC | OOS ETH | OOS SOL | p Holm | tradable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 delta momentum, h=4 | 4.59e+04 | -0.522 | -1.41 | 0.368 | 0.876 | 0.468 | -0.521 | -0.523 | -0.735 | 0.215 | -1.06 | 1 | False |
| H1 delta momentum, h=16 | 2.1e+04 | -0.217 | -3.06 | 2.51 | 0.569 | 0.479 | 0.432 | -1.23 | 0.299 | -0.761 | -3.23 | 1 | False |
| H2 CVD divergence, h=4 | 1.3e+04 | -1.56 | -3.69 | 0.648 | 0.914 | 0.545 | -2.91 | 0.139 | -0.109 | -1.94 | 2.13 | 1 | False |
| H2 CVD divergence, h=16 | 8.08e+03 | -0.68 | -5.74 | 4.57 | 0.582 | 0.548 | -2.68 | 1.99 | 2.6 | -4.61 | 7.33 | 1 | False |
| H3 absorption, h=4 | 1.33e+04 | 1.28 | 0.166 | 2.32 | 0.0118 | 0.517 | 0.82 | 1.92 | 1.6 | 0.0806 | 4.11 | 0.0944 | False |
| H3 absorption, h=16 | 8.42e+03 | -2.96 | -5.93 | 0.15 | 0.969 | 0.494 | -5.62 | 0.791 | 2.17 | -4.76 | 4.9 | 1 | False |
| H4 value-area re-entry, h=4 | 1.65e+03 | -8.07 | -13.2 | -2.33 | 0.997 | 0.462 | -9.55 | -5.72 | 0.476 | -7.08 | -10.8 | 1 | False |
| H4 value-area re-entry, h=16 | 1.65e+03 | -11.3 | -20.3 | -1.49 | 0.988 | 0.503 | -12.4 | -9.64 | 4.05 | -1.1 | -30.5 | 1 | False |

## Conclusion

**No rule predicts the move** at Holm p < 0.05. 
**None clears the declared bar** (Holm p < 0.05, mean ≥ 12 bps, OOS positive on every coin). No threshold is changed to rescue a rule.

No backtest trial was added (predictive test); these tests are counted in the multiple-testing record.
