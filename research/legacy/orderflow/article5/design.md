# Research article 5 — does order flow / volume profile predict price? (declared 2026-12-04, before any order-flow
feature was computed on real data)

Owner's request 2026-12-04: test order flow alone first (not as an ICT filter), add volume profile.
This article is a **predictive test, not a strategy**: if no rule predicts the next move by more than the cost of
a round trip, no strategy is built on it.

## Data
- Taker-buy volume per M15 bar from the Binance kline files already in `data/raw/` (column `taker_buy_volume`;
  no new download). BTCUSDT, ETHUSDT, SOLUSDT perpetual, 2021-01-01 → holdout cutoff 2025-12-03 (excluded by `load()`).
- Approximation, disclosed: bar-level data only. No order book, no per-trade footprint (aggTrades not used yet).

## Definitions (M15 bars)
- delta = taker buy volume − taker sell volume = 2 × taker_buy − volume. CVD = cumulative delta.
- imbalance over k bars = Σ delta / Σ volume ∈ [−1, 1].
- Daily volume profile (UTC day): each bar's volume is spread evenly over its [low, high]; price bins of
  0.1% of the day's open. POC = bin with most volume; value area = smallest set of bins around the POC holding 70%
  of the volume → VAL..VAH. A day's profile is known only from the next day's 00:00 UTC.
- Trailing thresholds use only the last 30 days (2,880 bars) up to and including bar t.

## Rules (each gives an event at the close of bar t with a direction ±1)
- **H1 delta momentum:** imbalance over the last 4 bars ≥ its trailing 90th percentile → +1; ≤ 10th → −1
  (continuation).
- **H2 CVD divergence:** close[t] is the lowest close of the last 96 bars (1 day) but CVD[t] is above the lowest CVD
  of the previous 96 bars → +1 (sellers did not push); mirror for highs → −1.
- **H3 absorption:** bar imbalance ≤ trailing 5th percentile and |close − open| ≤ trailing median |close − open|
  → +1 (selling absorbed); imbalance ≥ 95th percentile and small body → −1.
- **H4 volume profile, value-area re-entry ("80% rule"):** the day opens below yesterday's VAL and an M15 bar
  closes back inside [VAL, VAH] → +1 (expect travel toward VAH); opens above VAH and closes back inside → −1.
  First event of the day only.
- After an event, the same rule ignores new events for h bars (non-overlapping outcomes).

## Outcome and tests
- Outcome = direction × return from open[t+1] to close[t+h], in basis points (GROSS: no costs).
  Horizons h ∈ {4, 16} bars (1 h, 4 h).
- Primary: per rule × horizon, 3 coins pooled, H0: mean outcome ≤ 0, one-sided block bootstrap (block 10 events,
  10,000 draws, seed 0). **Holm over 8 tests** (4 rules × 2 horizons).
- Also reported: in-sample (< 2024-01-01) vs out-of-sample (≥ 2024-01-01), each coin, number of events.
- **Cost bar:** a round trip costs ≈ 12 bps (taker 2 × 5 bps + slippage). A rule counts as tradable only if
  Holm p < 0.05 **and** the pooled mean ≥ 12 bps **and** the out-of-sample mean > 0 on every coin.
- Decision: a rule that passes goes to a strategy design (new declaration, backtested with the engine). If none
  passes, order flow from bar data is reported as no edge; no threshold is changed to rescue it.
- No trial is added to `trials.csv` (no backtest); the 8 tests are counted in the multiple-testing record.
