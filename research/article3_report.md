# Research article 3 — the frozen BTC candidate on ETH and SOL

## Hypothesis

The best BTC candidate (layer 0, no trend filter, wide stop, fixed 2R net take-profit) has a positive EV after costs on coins it was not designed on.

## Method

Declared before any ETH/SOL data was examined: `research/article3_design.md`. Data: ETHUSDT 2021-01-01 → 2025-12-02; SOLUSDT 2021-01-01 → 2025-12-02 (holdout ≥ 2025-12-03 excluded for every symbol). Same signal and engine parameters as the BTC trial T00070; per-coin exchange limits as declared. Block bootstrap (block 10 trades, 10000 draws, seed 0). Both trials were recomputed from their logged parameters and matched the saved trade logs exactly.

## Result

| sample | trades | mean R gross | mean R net | t net | CI low | CI high | p (H0: mean ≤ 0) | win rate | cost R/trade | median leverage | liquidations | p Holm (coins) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ETHUSDT (T00073) | 1.02e+03 | 0.0927 | 0.00585 | 0.123 | -0.0881 | 0.0922 | 0.488 | 0.343 | 0.0869 | 9.18 | 0 | 0.976 |
| SOLUSDT (T00074) | 1.31e+03 | 0.0574 | -0.0129 | -0.313 | -0.0936 | 0.0596 | 0.654 | 0.339 | 0.0703 | 7.35 | 0 | 0.976 |
| ETH + SOL pooled (primary) | 2.34e+03 | 0.0728 | -0.00469 | -0.15 | -0.0672 | 0.0546 | 0.586 | 0.341 | 0.0775 | 8.1 | 0 | nan |
| BTC reference (T00070, design sample) | 863 | 0.176 | 0.0768 | 1.44 | -0.0367 | 0.19 | 0.0936 | 0.366 | 0.0996 | 11.5 | 0 | nan |

### Mean net R by entry year

| coin | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| ETHUSDT | 0.0979 | -0.16 | -0.0394 | 0.0625 | 0.0239 |
| SOLUSDT | 0.0682 | -0.0502 | 0.202 | -0.157 | -0.0986 |
| BTC (T00070) | 0.0307 | 0.1 | 0.111 | 0.209 | -0.039 |

## Conclusion

**Not supported** (pooled p = 0.586, both coins positive: False). By the declared rule the candidate is rejected; no parameter is changed to rescue it.

Trials in the log at the time of this report: 74. Negative results are kept (SPEC).
