# Article 14 step 1 — entry events on BTC without order book data (GROSS event study) — HOLDOUT 2025-12-03 → 2026-12-02, opened once (`research/holdout_opening.md`); train/validation rows are not meaningful here

Design: `research/article14/design.md` (declared before results). BTCUSDT 2021-01-01 → 2025-12-02, Returns are GROSS bps in the trade direction from the open after the event; the cost hurdle is 12 bps. Events: bias-aligned (article 13 primary bias), event bar closing 09:00-12:00 New York, first per day. Limit-order parts of both setups: UNVERIFIED (no L2 history).

Liquidity pool: 16510 levels — prev_day 4326, session_asia 4324, session_london 4324, h4_swing 2670, prev_week 620, equal 246

|  | M5 LB0 | M5 LB1 | M5 LB2 | M5 AR0 | M5 AR1 | M5 AR2 | M15 LB0 | M15 LB1 | M15 LB2 | M15 AR0 | M15 AR1 | M15 AR2 | H1 LB0 | H1 LB1 | H1 LB2 | H1 AR0 | H1 AR1 | H1 AR2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| events | 23 | 23 | 13 | 14 | 13 | 4 | 27 | 24 | 15 | 22 | 14 | 3 | 30 | 27 | 14 | 20 | 4 | 0 |
| mean bps 4h | 26.6 | 26.6 | 7.18 | 1.33 | 29.4 | -28.5 | -3.99 | -12.9 | 1.7 | 30.6 | 50.3 | 130 | -12.4 | -38.5 | 18 | 12.1 | -24 | nan |
| median bps | 51.9 | 51.9 | 62.9 | -14.7 | -9.36 | -38.7 | 35.9 | 7.93 | 8.54 | -6.24 | -1.41 | 64.3 | -12 | -28 | -3.47 | 12.3 | -2.16 | nan |
| hit rate | 0.609 | 0.609 | 0.692 | 0.286 | 0.308 | 0.25 | 0.556 | 0.5 | 0.533 | 0.364 | 0.429 | 0.667 | 0.467 | 0.37 | 0.429 | 0.65 | 0.5 | nan |
| mean train | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan |
| mean validation | 26.6 | 26.6 | 7.18 | 1.33 | 29.4 | -28.5 | -3.99 | -12.9 | 1.7 | 30.6 | 50.3 | 130 | -12.4 | -38.5 | 18 | 12.1 | -24 | nan |
| n train | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| n validation | 23 | 23 | 13 | 14 | 13 | 4 | 27 | 24 | 15 | 22 | 14 | 3 | 30 | 27 | 14 | 20 | 4 | 0 |
| p vs 12 bps (max over blocks) | 0.207 | 0.207 | 1 | 1 | 0.35 | 1 | 0.983 | 1 | 1 | 0.21 | 0.0463 | 0 | 1 | 1 | 0.678 | 0.349 | 1 | 1 |
| mean bps 1h | 31.1 | 31.1 | 8.47 | -9.2 | 12.5 | -35.5 | 7.33 | 5.98 | 27 | 9.46 | 14.8 | 99.8 | 2.72 | -9.9 | 33.6 | 5.86 | 4.11 | nan |
| mean bps 24h | -20.8 | -20.8 | -28.5 | -17.3 | 8.37 | -40.8 | -61.9 | -93.9 | -90.2 | 27.3 | 41.9 | 74.4 | -54.7 | -80.7 | -37.4 | 65.1 | 38.2 | nan |
| unconditional mean | -2.94 | -4.22 | -4.31 | -20.6 | -7.26 | -13.1 | -4.01 | -3.21 | 12.7 | -4.14 | -5.25 | -17.1 | 8.2 | 2.65 | 0.901 | -5.53 | -14.8 | -1.17 |
| unconditional events | 221 | 216 | 139 | 138 | 112 | 44 | 219 | 207 | 153 | 158 | 109 | 33 | 251 | 213 | 127 | 178 | 98 | 29 |
| bias - uncond CI low | 7.36 | 8.14 | -55.9 | -35 | 0.306 | -33.7 | -41.5 | -52 | -26.4 | -6.06 | 40.1 | 131 | -57.2 | -84.1 | -35.1 | 2.07 | -33.4 | nan |
| bias - uncond CI high | 81.9 | 82.8 | 37 | 87.4 | 111 | 38.7 | 33.6 | 41.5 | 35.9 | 92.9 | 133 | 198 | 8.88 | -13.2 | 39 | 64.1 | 29.4 | nan |
| all-hours mean (bias) | 30.9 | 36.7 | 21.9 | -16.8 | 1.52 | 33.4 | 29.7 | 25.8 | 0.179 | -4.14 | -8.37 | -80.3 | 17.2 | -1.41 | 2.32 | 0.159 | -12.6 | -11.2 |
| p Holm (18) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0.787 | 0 | 1 | 1 | 1 | 1 | 1 | 1 |

## Events by level type (bias-aligned, 4h mean bps; descriptive)

- M5 LB0: prev_day 2 / -287.5, session_asia 6 / +54.5, session_london 15 / +57.4
- M5 LB1: prev_day 2 / -287.5, session_asia 6 / +54.5, session_london 15 / +57.4
- M5 LB2: session_asia 4 / +15.5, session_london 9 / +3.5
- M5 AR0: prev_day 1 / -9.4, session_asia 8 / -20.9, session_london 5 / +39.0
- M5 AR1: prev_day 1 / -9.4, session_asia 8 / +16.8, session_london 4 / +64.3
- M5 AR2: prev_day 1 / +44.8, session_asia 2 / -56.5, session_london 1 / -45.9
- M15 LB0: prev_day 3 / -170.0, session_asia 5 / +18.7, session_london 19 / +16.3
- M15 LB1: prev_day 3 / -170.0, session_asia 5 / +18.7, session_london 16 / +6.7
- M15 LB2: prev_day 2 / +3.1, prev_week 1 / +8.5, session_asia 4 / -36.5, session_london 8 / +19.6
- M15 AR0: prev_day 3 / +3.6, session_asia 10 / +9.5, session_london 9 / +63.0
- M15 AR1: prev_day 1 / -9.4, session_asia 7 / +11.4, session_london 6 / +105.6
- M15 AR2: session_asia 2 / +19.3, session_london 1 / +352.8
- H1 LB0: prev_day 6 / -99.8, session_asia 4 / -63.5, session_london 20 / +24.0
- H1 LB1: prev_day 7 / -99.0, session_asia 5 / -8.0, session_london 15 / -20.4
- H1 LB2: prev_day 3 / +50.7, session_asia 3 / +22.0, session_london 8 / +4.2
- H1 AR0: prev_day 1 / +49.3, session_asia 9 / -4.9, session_london 10 / +23.6
- H1 AR1: prev_day 1 / +49.3, session_asia 1 / -53.6, session_london 2 / -45.8
- H1 AR2: 

## Conclusion
- **No variant passes.** Bias-aligned events: 0-30 per test (declared minimum 100). M15 AR2 shows p = 0.0 with 3
  events: degenerate bootstrap (block length >= n), not evidence.
- Without the bias filter (29-251 events per test) the 4h mean is -21 to +13 bps, mostly negative and below the
  12 bps cost: the same null result as in-sample.
