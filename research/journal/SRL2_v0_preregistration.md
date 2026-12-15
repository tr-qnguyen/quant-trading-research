# SRL2-v0 preregistration — evaluation plan (declared 2026-12-15, before any SRL2 result)

Rules: `research/journal/strategy_SRL2_v0.md` (unchanged; SHA-256 in `prereg_registry.csv`). This file adds what the
rules file leaves open: dataset, evaluation period, benchmark, cost assumptions in one place, and the success and failure
criteria. Both files are hashed; `tests/test_prereg_registry.py` fails if either changes. A change = a new version
(SRL2-v1 files and a new registry row), never an edit of these files.

At declaration: 0 SRL2 trades, 0 SRL2 backtests or replays, no SRL2 outcome looked at. L2 data used so far: coverage,
reconstruction accuracy and feature distributions only (`research/data_quality/l2_coverage.md`,
`research/orderflow/feature_validation_20261215.md`).

## 1. Version and parameters

`SRL2-v0`. Parameters exactly as in the rules file: M15 entry frame; sweep bar closing 09:00–12:00 America/New_York;
liquidity pool of article 14 (max age 5 days); breakdown limit 1.0 × ATR(14, M15); OF1 = taker delta of the bar against
the bias with |delta| ≥ 75th percentile of the previous 96 bars; OF2 = mean 10 bp band depth imbalance over the last
60 s of the bar ≥ 0; stop low − 0.2 × ATR; target = nearest pool level with net R ≥ 1.5; 72 h time stop; 0.5 % risk;
one SRL2 trade per UTC day; Tier-1 bias of article 13 variant B on the last closed D1 bar.

## 2. Data

| input | source | timestamp used |
|---|---|---|
| M15 last-price OHLC, volume | Binance USD-M klines (API / Vision) | bar open time; known at bar close |
| Executed trades (OF1) | Binance Vision daily aggTrades (`transact_time`, `is_buyer_maker`) | exchange time + measured receive lag |
| Resting liquidity (OF2) | own L2 recording `data/raw/binance_l2/BTCUSDT` rebuilt by `lab/data/l2_book.py` | local receive time |
| Stop trigger | 1m mark price klines | minute open time |
| Funding | real `fundingTime` / `fundingRate` | fundingTime |

An event counts only if the L2 book is valid (synced, no sequence gap) through the sweep bar and aggTrades exist for it;
otherwise it is recorded as "no data", never filled.

## 3. Periods

- Calibration (feature distributions only, section 9 of the rules): 2026-12-07 → 2026-12-31.
- **Evaluation: events whose sweep bar closes on or after 2026-12-16 00:00 UTC** (the first full day after declaration),
  until the stopping rule of section 5. Earlier recorded data is never used for evaluation.
- A later version is evaluated only on data after its own declaration.

## 4. Benchmarks

1. **Primary — does the L2 confirmation add value:** the same SRL2-v0 events with OF2 removed (AR1-only, the component
   that already failed in article 14), same period, same costs. Statistic: mean net R(with OF2) − mean net R(without).
2. Zero: net expectancy after all costs.
3. Descriptive only: GROSS results (labelled GROSS), and the cost sensitivity ×2 / ×3.

## 5. Decision rules (fixed now)

Unit: net R per event (after taker / maker fees, slippage, funding), one event per UTC day, in time order.

- **Stopping rule:** evaluate when 100 SRL2-v0 events with valid data have closed, or on 2027-12-31, or when L2
  recording stops for good (the 150 GB budget lasts to about 2027-08 at the measured rate unless the owner archives),
  whichever comes first. Before that, results are reported with confidence intervals only and called inconclusive.
- **Edge shown** only if both hold at the stopping point: (a) mean net R > 0 with one-sided block-bootstrap p < 0.05
  (blocks 5, 10, 20; 10 000 resamples; seed 0; the largest p of the three), and (b) the primary benchmark difference
  has a 95 % bootstrap CI above 0.
- **No edge shown** otherwise. **Evidence against an edge** if the 95 % CI of mean net R lies entirely below 0.
- Fewer than 30 events at the stopping point: "not testable with the data recorded", not a pass or a fail.
- Multiple testing: SRL2-v0 is one trial family with these 2 tests; each version adds its own row to
  `research/trials.csv`. Article 14's 18 failed variants are prior evidence, not re-tested.

## 6. Costs (as the rules, section 6)

Taker 0.05 % / maker 0.02 % per side (VIP0, UNVERIFIED tier); entry slippage 0.01 %; stop fill = stop or gapped open
minus max(0.02 % × stop, 0.1 × ATR15); funding at real fundingTime with the real rate. Spread at plan time is recorded in
the journal (`spread_bp`) to check that slippage covers at least the half-spread.

## 7. Feasibility, stated before any result (see `research/article14/readiness_l2.md`)

Article 14 found 45 bias-aligned M15 AR1 events in 1,797 days (≈ 1 per 40 days) before the OF2 filter. At that rate
100 SRL2 events need about 11 years of L2, so the stopping rule will almost certainly end on 2027-12-31 with
about 9 events or fewer: **SRL2-v0 as specified cannot show or reject an edge with the data the project can record.**
This is declared now so that it cannot be discovered later and used to change the rules after seeing results. A design
that can be tested in time (for example without the bias filter, or with OF2 tested on all AR0 sweeps) must be declared
as a new version before it is run.
