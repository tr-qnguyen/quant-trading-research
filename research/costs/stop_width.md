# Cost drag by stop width (BTCUSDT perp, board cost model)

`python -m research.costs.stop_width`. Arithmetic only (no backtest, no trial). Costs: taker entry 0.05 % + entry
slippage 0.01 %, stop exit taker 0.05 % + slippage max(0.02 %, 0.1 × ATR15), target exit maker 0.02 %, funding paid by
a LONG at the 2024–25 median rate 0.0076 % per 8 h. Without costs the win rate needed is
40 % for R:R 1.5 and 33 % for R:R 2.

## Normal market (ATR15 = 2024–25 median, 0.31 % of price), LONG held up to 24 h

| stop width | extra loss on a stop-out | net R:R (gross 1.5) | win rate needed | net R:R (gross 2) | win rate needed |
|---|---|---|---|---|---|
| 0.25 % | 0.65 R | 0.66 | 60% | 0.96 | 51% |
| 0.5 % | 0.33 R | 0.98 | 51% | 1.35 | 43% |
| 0.75 % | 0.22 R | 1.12 | 47% | 1.53 | 40% |
| 1 % | 0.16 R | 1.20 | 45% | 1.63 | 38% |
| 1.5 % | 0.11 R | 1.29 | 44% | 1.74 | 36% |
| 2 % | 0.08 R | 1.34 | 43% | 1.80 | 36% |
| 3 % | 0.05 R | 1.39 | 42% | 1.86 | 35% |
| 5 % | 0.03 R | 1.43 | 41% | 1.92 | 34% |

## Fast market (ATR15 = 2024–25 90th percentile, 0.57 %), LONG held up to 24 h

| stop width | extra loss on a stop-out | net R:R (gross 1.5) | win rate needed | net R:R (gross 2) | win rate needed |
|---|---|---|---|---|---|
| 0.25 % | 0.79 R | 0.59 | 63% | 0.87 | 54% |
| 0.5 % | 0.40 R | 0.92 | 52% | 1.27 | 44% |
| 0.75 % | 0.26 R | 1.07 | 48% | 1.47 | 41% |
| 1 % | 0.20 R | 1.16 | 46% | 1.58 | 39% |
| 1.5 % | 0.13 R | 1.26 | 44% | 1.70 | 37% |
| 2 % | 0.10 R | 1.31 | 43% | 1.77 | 36% |
| 3 % | 0.07 R | 1.37 | 42% | 1.84 | 35% |
| 5 % | 0.04 R | 1.42 | 41% | 1.90 | 34% |

## How to read it

- "Extra loss on a stop-out": a stop that should cost 1 R costs 1 R plus this, from fees and slippage.
- Below about 0.5 % the costs eat a large part of every trade: the win rate needed rises far above the 40 % / 33 %
  that the chart picture suggests. Article 25 measured the same thing: plans with a half-σ 4-hour stop lost 0.21 R
  each on average.
- Practical rule for the paper journal: use a stop of at least about 0.75–1 % on BTC unless the setup has a
  measured edge large enough to pay the higher cost. The board's trade calculator shows the exact net R:R for a plan.
