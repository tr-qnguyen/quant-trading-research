# Research article 1 — does the higher-timeframe trend filter help?

## Hypothesis

The ICT FVG setup taken only in the direction of the D1 + H4 structure trend has a higher out-of-sample mean net R per trade than the same setup taken in both directions regardless of trend.

## Method

Declared before the unfiltered trials were run: `research/article1_design.md`. Data BTCUSDT 2021-01-01 → 2025-12-02 (holdout excluded); out of sample = entries from 2024-01-01. Execution model and costs: Module 4 engine 0.2.0. Statistic: OOS difference of mean net R, block bootstrap (block 10 trades, 10000 draws, seed 0), Holm over 4 comparisons.

Reproducibility: the 4 unfiltered trials were recomputed from their logged parameters and matched the saved trade logs exactly.

## Experiment

| arm | trial | trades | mean R gross | mean R net | IS mean R net | OOS trades | OOS mean R net | OOS win rate |
|---|---|---|---|---|---|---|---|---|
| L0 first filtered | T00005 | 333 | -0.0997 | -0.314 | -0.407 | 118 | -0.145 | 0.237 |
| L0 first unfiltered | T00065 | 673 | 0.215 | 0.108 | 0.162 | 330 | 0.0507 | 0.276 |
| L0 fixed filtered | T00013 | 408 | -0.016 | -0.204 | -0.242 | 157 | -0.142 | 0.312 |
| L0 fixed unfiltered | T00066 | 894 | 0.184 | 0.0777 | 0.129 | 435 | 0.0233 | 0.349 |
| L4 first filtered | T00053 | 104 | 0.0733 | -0.0985 | -0.303 | 49 | 0.131 | 0.286 |
| L4 first unfiltered | T00067 | 606 | 0.0953 | -0.0725 | -0.0582 | 248 | -0.0931 | 0.254 |
| L4 fixed filtered | T00061 | 118 | 0.132 | -0.023 | -0.0339 | 58 | -0.0118 | 0.345 |
| L4 fixed unfiltered | T00068 | 677 | 0.0308 | -0.133 | -0.124 | 272 | -0.146 | 0.309 |

## Result

| comparison | OOS diff (filtered − unfiltered) | CI low | CI high | p (H0: diff ≤ 0) | p Holm |
|---|---|---|---|---|---|
| L0 first | -0.196 | -0.6 | 0.25 | 0.787 | 1 |
| L0 fixed | -0.165 | -0.465 | 0.156 | 0.848 | 1 |
| L4 first | 0.224 | -0.256 | 0.689 | 0.163 | 0.652 |
| L4 fixed | 0.134 | -0.321 | 0.7 | 0.246 | 0.738 |

## Conclusion

**No evidence that the trend filter helps:** no comparison reaches Holm p < 0.05 out of sample. At layer 0 the point estimate even favours **no** filter (unfiltered mean net R > 0 over the full period), but that is not significant either: t ≈ 1.4, bootstrap 95% CI contains 0, ≈ 0 in 2025. It is a new hypothesis found after many trials, not an edge; testing it needs fresh data, not this sample.

This is a negative result and is kept, as the SPEC requires. Trials used: T00005/T00065, T00013/T00066, T00053/T00067, T00061/T00068.
