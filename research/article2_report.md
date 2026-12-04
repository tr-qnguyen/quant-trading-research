# Research article 2 — wide stop without the trend filter

## Hypothesis

Placing the stop beyond both the nearest unswept swing and the zone's far edge cuts costs per R enough for the unfiltered ICT FVG setup to have a positive out-of-sample EV after costs.

## Method

Declared before the trials were run: `research/article2_design.md`. Data BTCUSDT 2021-01-01 → 2025-12-02 (holdout excluded); out of sample = entries from 2024-01-01. Engine 0.2.0. Block bootstrap (block 10 trades, 10000 draws, seed 0), Holm over 4 configurations. The 4 wide-stop trials were recomputed from their logged parameters and matched the saved trade logs exactly.

## Experiment

| arm | trial | trades | mean R gross | mean R net | t net (full) | cost R/trade | median leverage | win rate | OOS trades | OOS mean R net |
|---|---|---|---|---|---|---|---|---|---|---|
| L0 first wide stop | T00069 | 630 | 0.198 | 0.103 | 1.28 | 0.0957 | 11.7 | 0.286 | 307 | 0.109 |
| L0 first swing stop | T00065 | 673 | 0.215 | 0.108 | 1.37 | 0.108 | 12.3 | 0.287 | 330 | 0.0507 |
| L0 fixed wide stop | T00070 | 863 | 0.176 | 0.0768 | 1.44 | 0.0996 | 11.5 | 0.366 | 412 | 0.0797 |
| L0 fixed swing stop | T00066 | 894 | 0.184 | 0.0777 | 1.47 | 0.106 | 12 | 0.367 | 435 | 0.0233 |
| L4 first wide stop | T00071 | 471 | 0.158 | 0.0385 | 0.422 | 0.12 | 15.8 | 0.276 | 204 | 0.0839 |
| L4 first swing stop | T00067 | 606 | 0.0953 | -0.0725 | -0.912 | 0.168 | 20 | 0.256 | 248 | -0.0931 |
| L4 fixed wide stop | T00072 | 537 | 0.0622 | -0.0534 | -0.798 | 0.116 | 15.4 | 0.324 | 230 | -0.0383 |
| L4 fixed swing stop | T00068 | 677 | 0.0308 | -0.133 | -2.19 | 0.164 | 19.8 | 0.307 | 272 | -0.146 |

## Result

**Primary: is the OOS mean net R of the wide-stop variant above 0?**

| config | OOS mean R net | CI low | CI high | p (H0: mean ≤ 0) | p Holm |
|---|---|---|---|---|---|
| L0 first | 0.109 | -0.131 | 0.348 | 0.189 | 0.66 |
| L0 fixed | 0.0797 | -0.0778 | 0.249 | 0.165 | 0.66 |
| L4 first | 0.0839 | -0.249 | 0.282 | 0.48 | 0.96 |
| L4 fixed | -0.0383 | -0.276 | 0.139 | 0.744 | 0.96 |

**Secondary: wide stop vs swing stop, OOS**

| comparison | OOS diff (wide − swing) | CI low | CI high | p (H0: diff ≤ 0) | p Holm |
|---|---|---|---|---|---|
| L0 first | 0.0587 | -0.262 | 0.385 | 0.363 | 0.872 |
| L0 fixed | 0.0564 | -0.174 | 0.282 | 0.312 | 0.872 |
| L4 first | 0.177 | -0.209 | 0.512 | 0.218 | 0.872 |
| L4 fixed | 0.107 | -0.181 | 0.379 | 0.236 | 0.872 |

## Conclusion

**No configuration shows a positive out-of-sample EV** at Holm p < 0.05.
 The wide stop is not significantly better than the swing stop out of sample.
 Best full-period t-stat of the 8 arms: 1.47 (reference t ≈ 3.0).

Trials in the log at the time of this report: 72. Negative results are kept (SPEC).
