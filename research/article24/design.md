# Article 24 — Does best-quote order flow confirm a liquidity sweep? BTC bookTicker history (DRAFT design)

Status: **DRAFT, written 2026-12-15 (owner asked for the design), not approved, nothing downloaded or run.** Before any
run: owner approval of this file and of the disk use, then it is frozen and hashed in
`research/journal/prereg_registry.csv`. `[~]` = default chosen without data. Why this exists:
`research/article14/readiness_l2.md` (own L2 cannot answer the question for years).

## Question

On article 14 sweep events (AR0: sweep of a pool level and close back, M15), does order flow **at the best bid / ask**
in the last 60 s of the sweep bar separate better from worse outcomes? The test variable is best-level depth imbalance,
or OFI, in the direction of the trade. This is the L1 version of SRL2's OF2 (SRL2 uses the ±10 bp band from own L2;
bookTicker has only the best level). The result is evidence for or against the idea. It is not a test of SRL2-v0.

## Data

- Binance Vision `bookTicker` BTCUSDT daily, 2023-05-16 → 2024-03-30 (320 files, every best-quote change with
  quantities, `transaction_time` and `event_time`; ≈ 340 MB a day zipped). Downloaded only for days with an event
  `[~]` (estimated 40–80 GB), checksum-verified, into `data/raw/binance_vision/` (never modified).
- M15 last-price bars, aggTrades delta (stored), the article 14 level pool, unchanged.
- Period lies before the holdout cutoff. Article 14 already looked at **price outcomes of these AR events** in
  aggregate (no edge): this test is in-sample for the base setup and new only for the L1 filter. It is reported that way.

## Events and variables

- Events: AR0, no Tier-1 bias filter `[~]` (bias-aligned events are ≈ 1 per 40 days: too few), **all hours** `[~]`,
  ≤ 1 per UTC day (first), M15. Expected ≈ 100–300 events (UNKNOWN before counting; counting uses no outcomes).
- d = the trade direction (+1 after a low is swept and reclaimed).
- X1 = d × mean best-level imbalance (qb − qa) / (qb + qa) over the last 60 s of the sweep bar (exchange time).
- X2 = d × OFI summed over the last 60 s, divided by the mean best-level quantity.
- Outcome: net R of a fixed plan: entry at the next bar's open (taker), stop beyond the sweep extreme + 0.2 × ATR(14,
  M15), target 1.5 × the stop distance, time exit 24 h, paper.settle cost and fill rules (mark-price stop, real funding).

## Tests (2, Holm-adjusted)

For X in {X1, X2}: difference in mean net R between events with X > 0 and X ≤ 0 (threshold 0 declared, not tuned).
One-sided block bootstrap (blocks 5 / 10 / 20 events, 10,000 resamples, seed 0, largest p). **Pass:** Holm p < 0.05,
the difference > 0 in both halves of the period, the X > 0 group has mean net R > 0, ≥ 40 events in each group.
Otherwise: no evidence that L1 order flow confirms sweeps. Two rows in `research/trials.csv`.

## After the test

- Pass → declare SRL2-v1 using the passing variable, tested forward on own L2 / L1 recording (5–6 months, all hours).
- Fail → record it; SRL2's order-flow confirmation is then unsupported at L1, and own L2 recording is kept for the band
  version only if the owner wants to continue.

## Data checks before outcomes

bookTicker update-id continuity, crossed quotes, gaps > 5 s inside the event windows, agreement of best bid / ask
with aggTrades prices (first touch, as `research/orderflow/feature_validation_20261215.md`). Events with failed
checks are excluded **before** outcomes are computed, and counted.
