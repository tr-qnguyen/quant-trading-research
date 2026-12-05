# Research article 4 — enter only after a reaction off the FVG

## Hypothesis

Waiting until price has bounced 1 × ATR(14, M15) off the lowest (highest) point since the zone touch, within 8 M15 bars, gives the frozen article 3 candidate a positive EV after costs.

## Method

Declared before the trials were run: `research/article4_design.md`. Data: BTCUSDT 2021-01-01 → 2025-12-02; ETHUSDT 2021-01-01 → 2025-12-02; SOLUSDT 2021-01-01 → 2025-12-02 (holdout ≥ 2025-12-03 excluded). Same data as articles 1–3 (not fresh; disclosed). Block bootstrap (block 10 trades, 10000 draws, seed 0). The 3 trials were recomputed from their logged parameters and matched the saved trade logs exactly.

## Result

| sample | trades | mean R gross | mean R net | t net | CI low | CI high | p (H0: mean ≤ 0) | win rate | cost R/trade | median leverage | liquidations | p Holm (coins) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT reaction (T00075) | 939 | 0.129 | 0.0161 | 0.315 | -0.0789 | 0.115 | 0.365 | 0.349 | 0.113 | 12.9 | 0 | 1 |
| ETHUSDT reaction (T00076) | 1.12e+03 | 0.0377 | -0.0551 | -1.22 | -0.148 | 0.0358 | 0.886 | 0.325 | 0.0929 | 10.6 | 0 | 1 |
| SOLUSDT reaction (T00077) | 1.17e+03 | 0.0379 | -0.0347 | -0.796 | -0.119 | 0.0453 | 0.801 | 0.331 | 0.0726 | 7.62 | 0 | 1 |
| 3 coins pooled, reaction (primary) | 3.23e+03 | 0.0643 | -0.027 | -1.01 | -0.0786 | 0.0267 | 0.835 | 0.334 | 0.0913 | 9.94 | 0 | nan |
| 3 coins pooled, no reaction (article 3 arm) | 3.2e+03 | 0.101 | 0.0173 | 0.641 | -0.0425 | 0.0734 | 0.296 | 0.348 | 0.0835 | 8.87 | 0 | nan |

**Secondary: does the reaction rule improve on entering at the touch?**

| comparison | mean R net diff | CI low | CI high | p (H0: diff ≤ 0) |
|---|---|---|---|---|
| pooled diff (reaction − none) | -0.0443 | -0.119 | 0.0356 | 0.856 |

## Conclusion

**Not supported** (pooled p = 0.835, all coins positive: False). By the declared rule the ICT FVG line of research is closed; no parameter is changed to rescue it.

Trials in the log at the time of this report: 77. Negative results are kept (SPEC).
