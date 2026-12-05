# Research article 6 — footprint, large-trade bubbles and delta divergence (declared 2026-12-04, before any
outcome was computed)

Owner's request 2026-12-04: test delta divergence, footprint and the "bubbles" (large trades), with full trade data.
Predictive test, same method as article 5. Not an ICT filter.

## Data
- Binance USDⓈ-M **aggTrades** (every aggressive order, price, size, side), BTCUSDT / ETHUSDT / SOLUSDT,
  2021-01-01 → holdout cutoff 2025-12-03 (excluded on load). Raw zips checksum-verified, kept in `data/raw/`.
- Check done on BTC 2021-01 before the design: aggTrades volume vs kline volume per M15 bar — totals equal, 343 of
  2,976 bars differ only by trades on a bar boundary (+x one bar, −x the next), 4 bars by > 0.1%. Accepted.
- Seen before declaring (frequency only, no outcome): with the definition below, 0.4% (buy) / 0.7% (sell) of BTC
  2021-01 bars have a stacked imbalance.

## Definitions (M15 bars, `lab/data/aggtrades.py`)
- Footprint rows: 2 bps of price (log-spaced). Diagonal imbalance: buy volume at row i ≥ 3 × sell volume at row
  i − 1, and ≥ the bar's average row volume (mirror for sells against row i + 1). **Stacked imbalance** = ≥ 3
  consecutive imbalanced rows; per bar the lowest buy stack (support) and highest sell stack (resistance) are kept.
- **Bubble (large trade):** an aggTrade whose size ≥ the 99.9th percentile of the **previous** month's aggTrade
  sizes (first month: no bubbles). big_buy / big_sell = their volume per bar.

## Rules (decided at the close of bar t, direction ±1)
- **D1 delta-divergence candle:** close[t] is the highest close of the last 16 bars, the bar is green
  (close > open) but its delta < 0 → −1 (buyers did not drive the high); mirror at a 16-bar low → +1.
- **F1 stacked imbalance continuation:** bar has a buy stack and no sell stack → +1; sell stack and no buy stack → −1.
- **F2 stacked imbalance retest:** a buy stack becomes support from the close of its bar; the first later bar
  (within 96 bars) whose low reaches the stack top, without any close below the stack bottom before or on that
  bar → +1 at that bar's close (bounce). Mirror for sell stacks → −1.
- **B1 bubble flow:** net bubble volume (big_buy − big_sell) of bar t ≥ its trailing 30-day 90th percentile and
  > 0 → +1 (follow large traders); ≤ 10th percentile and < 0 → −1.
- **B2 bubble at the extreme:** close[t] is the lowest close of the last 96 bars and big_sell[t] ≥ its trailing
  30-day 95th percentile and > 0 → +1 (capitulation, reversal); mirror at the high with big_buy → −1.

## Outcome and tests (identical to article 5)
- Outcome = side × return from open[t+1] to close[t+h], bps, GROSS; h ∈ {4, 16}; non-overlapping events per rule.
- 3 coins pooled; one-sided block bootstrap (block 10, 10,000 draws, seed 0); **Holm over 10 tests**
  (5 rules × 2 horizons). Article 5's 8 tests are disclosed alongside (18 order-flow tests in total).
- Tradable only if Holm p < 0.05 **and** pooled mean ≥ 12 bps **and** out-of-sample (≥ 2024-01-01) mean > 0 on every
  coin. Otherwise no edge; no threshold is changed afterwards.

## Amendment 2026-12-04 (before any outcome was computed)
The owner chose to limit disk use: **BTCUSDT only** (≈ 34 GB of raw aggTrades kept); the partial ETH/SOL
downloads were deleted. All tests above run on BTC alone instead of 3 coins pooled; "OOS positive on every coin"
becomes "BTC OOS mean > 0". Fewer events → less statistical power; disclosed. Article 5's 8 tests are re-run on BTC
only for the joint Holm count.

## Data-quality note (added 2026-12-05, after the run; changes no rule)
Binance's aggTrades files lack 8 whole days (2022-08-28/29/30, 09-01, 09-10, 10-29, 11-07, 11-14) and in 2022-09 some
bars carry up to 2× the kline volume; over the whole sample aggTrades volume = 99.5% of kline volume and 0.14% of
bars differ by > 1%. Bars without aggTrades have no footprint/bubble signal. Sensitivity check (not a new test):
blanking 2022-08 → 2022-11 changes no conclusion (every F/B rule still p > 0.27, Holm 1).
