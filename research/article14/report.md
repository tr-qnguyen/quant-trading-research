# Article 14 step 1 — entry events on BTC without order book data (GROSS event study)

Design: `research/article14/design.md` (declared before results). BTCUSDT 2021-01-01 → 2025-12-02, holdout excluded. Returns are GROSS bps in the trade direction from the open after the event; the cost hurdle is 12 bps. Events: bias-aligned (article 13 primary bias), event bar closing 09:00-12:00 New York, first per day. Limit-order parts of both setups: UNVERIFIED (no L2 history).

Liquidity pool: 13747 levels — session_asia 3594, session_london 3594, prev_day 3594, h4_swing 2230, prev_week 516, equal 219

|  | M5 LB0 | M5 LB1 | M5 LB2 | M5 AR0 | M5 AR1 | M5 AR2 | M15 LB0 | M15 LB1 | M15 LB2 | M15 AR0 | M15 AR1 | M15 AR2 | H1 LB0 | H1 LB1 | H1 LB2 | H1 AR0 | H1 AR1 | H1 AR2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| events | 104 | 100 | 59 | 50 | 40 | 12 | 110 | 103 | 67 | 59 | 45 | 17 | 111 | 93 | 47 | 73 | 37 | 9 |
| mean bps 4h | -9.5 | -8.85 | 3.78 | 1.57 | 1.4 | 0.766 | 2.94 | 8.15 | 4.5 | -0.121 | -17.2 | 39.4 | 10.2 | 13.5 | 1.97 | 12 | -8.06 | 0.926 |
| median bps | -4.68 | -4.68 | -0.2 | -16.4 | -20.3 | -5.52 | 4.57 | 9.34 | 0.203 | -16.2 | -17.4 | 10.9 | -2.52 | -3.85 | 3.55 | 6.23 | -19.5 | -5.82 |
| hit rate | 0.462 | 0.46 | 0.492 | 0.44 | 0.425 | 0.5 | 0.518 | 0.534 | 0.507 | 0.441 | 0.4 | 0.529 | 0.477 | 0.473 | 0.511 | 0.534 | 0.459 | 0.444 |
| mean train | -27 | -26.6 | -2.4 | 38.3 | 27.9 | 3.85 | -3.16 | 0.51 | -5.37 | 35.1 | 24 | 83.2 | 10.3 | 9.58 | -15.7 | 25.3 | -0.339 | -16.5 |
| mean validation | 7.31 | 7.5 | 9.37 | -49.2 | -47.8 | -3.56 | 9.27 | 15.9 | 16 | -44.9 | -73.7 | -9.75 | 10.1 | 18.5 | 30.5 | -7.13 | -20.7 | 61.9 |
| n train | 51 | 48 | 28 | 29 | 26 | 7 | 56 | 52 | 36 | 33 | 26 | 9 | 59 | 52 | 29 | 43 | 23 | 7 |
| n validation | 53 | 52 | 31 | 21 | 14 | 5 | 54 | 51 | 31 | 26 | 19 | 8 | 52 | 41 | 18 | 30 | 14 | 2 |
| p vs 12 bps (max over blocks) | 0.981 | 0.98 | 0.761 | 0.722 | 0.806 | 1 | 0.934 | 0.815 | 0.973 | 0.741 | 0.921 | 0.579 | 0.844 | 0.633 | 0.95 | 0.544 | 0.961 | 1 |
| mean bps 1h | -14 | -15.9 | -11.5 | 1.91 | 1.89 | -0.62 | -13.7 | -8.93 | 0.907 | -6.49 | -11.1 | 5.06 | -0.15 | 3.24 | -13.3 | 6.02 | -4.25 | -28.6 |
| mean bps 24h | 30.2 | 37 | -6.71 | 17.9 | 36.7 | 5.92 | 30.3 | 42.8 | 16.1 | 2.69 | -11.5 | -60.2 | 9.91 | 15.5 | 4.25 | -14.7 | -46.6 | -125 |
| unconditional mean | 0.574 | 0.0706 | 3.29 | -4.83 | -3.46 | -4.58 | -1.42 | 0.068 | -4.02 | -2.1 | -7.98 | 9.15 | -1.93 | -6.26 | 7.17 | 6.25 | 2.45 | -0.959 |
| unconditional events | 897 | 869 | 577 | 561 | 455 | 186 | 951 | 896 | 599 | 624 | 406 | 150 | 1.08e+03 | 940 | 527 | 785 | 368 | 123 |
| bias - uncond CI low | -42.5 | -39.8 | -20.9 | -47.2 | -45.2 | -53.1 | -26.8 | -24.6 | -27.5 | -46.8 | -70.8 | -45.2 | -12.1 | -8.73 | -31.6 | -23.6 | -29.8 | -18.4 |
| bias - uncond CI high | 12.1 | 12.6 | 25.4 | 55.9 | 54.8 | 52 | 20.6 | 24.9 | 23.9 | 48.4 | 44 | 72.8 | 26.4 | 40.6 | 25.3 | 35 | 25.3 | 34.4 |
| all-hours mean (bias) | -7.45 | -2.45 | 9.34 | 3.74 | 8.32 | 7.19 | 2.02 | 10.9 | 9.79 | 2.45 | -0.481 | 24.3 | 12.3 | 9.35 | -1.21 | -1.81 | -1.96 | -1.64 |
| p Holm (18) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

## Events by level type (bias-aligned, 4h mean bps; descriptive)

- M5 LB0: prev_day 9 / -41.8, prev_week 2 / -187.0, session_asia 32 / -2.1, session_london 61 / -2.8
- M5 LB1: prev_day 11 / -33.8, prev_week 2 / -187.0, session_asia 30 / -9.2, session_london 57 / +2.4
- M5 LB2: prev_day 10 / +16.0, session_asia 20 / +2.8, session_london 29 / +0.2
- M5 AR0: h4_swing 2 / -6.0, prev_day 9 / -57.2, session_asia 14 / +34.8, session_london 25 / +4.7
- M5 AR1: h4_swing 1 / +14.6, prev_day 9 / -57.2, session_asia 10 / +52.8, session_london 20 / +1.4
- M5 AR2: prev_day 4 / +26.9, session_asia 3 / +60.9, session_london 5 / -56.2
- M15 LB0: prev_day 11 / -23.7, prev_week 2 / -299.8, session_asia 32 / +34.7, session_london 65 / +1.1
- M15 LB1: prev_day 11 / +7.6, prev_week 2 / -299.8, session_asia 31 / +27.8, session_london 59 / +8.4
- M15 LB2: prev_day 9 / -54.4, session_asia 22 / +22.1, session_london 36 / +8.4
- M15 AR0: h4_swing 1 / -65.0, prev_day 9 / -31.7, session_asia 16 / +23.9, session_london 33 / -1.2
- M15 AR1: prev_day 10 / -74.2, session_asia 14 / +16.7, session_london 21 / -12.7
- M15 AR2: prev_day 3 / +45.1, session_asia 7 / +0.1, session_london 7 / +76.3
- H1 LB0: equal 1 / -4.4, prev_day 9 / -47.2, prev_week 1 / -188.1, session_asia 31 / +30.4, session_london 69 / +11.7
- H1 LB1: equal 1 / -4.4, prev_day 12 / -40.4, prev_week 1 / -188.1, session_asia 26 / +31.1, session_london 53 / +21.2
- H1 LB2: prev_day 4 / +44.4, prev_week 1 / -4.4, session_asia 14 / +45.1, session_london 28 / -25.5
- H1 AR0: h4_swing 2 / +4.2, prev_day 11 / -23.1, session_asia 20 / +48.6, session_london 40 / +3.7
- H1 AR1: prev_day 9 / -9.8, session_asia 12 / +10.9, session_london 16 / -21.3
- H1 AR2: prev_day 1 / +68.3, session_asia 4 / +29.1, session_london 4 / -44.1

## Conclusion (step 1, declared rule in design.md)

- **No variant passes: Holm p = 1.0 for all 18** (smallest raw p 0.54). Bias-aligned events in the 09:00-12:00 New
  York window are few (9-111 per test) because the article 13 bias is non-zero on ~18% of days; their 4h means
  (-17 to +39 bps) change sign between train and validation.
- **Without the bias filter** (same window, 123-1,080 events per test) the 4h mean is between -8 and +9 bps for every
  setup, variant and timeframe: below the 12 bps cost hurdle, close to zero. The price and executed-volume parts of
  Liquidity Breakout and Absorption Rejection carry no gross edge on BTC at M5, M15 or H1.
- The bias filter does not change the mean in a detectable way (every bias − unconditional 95% CI contains 0).
- Per design: no step 2 backtest; the holdout stays closed. Untested: limit-order persistence, replenishment and
  pulled-vs-filled liquidity (needs L2: own recording started 2026-12-07, `lab/data/l2_recorder.py`).
