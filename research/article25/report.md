# Article 25 — Plan evaluator (logistic vs M0 / M1 / recalibrated M0): report

Design: `design.md`, approved and frozen 2026-12-15 (sha256 `8b979b7b…`, `research/journal/prereg_registry.csv`).
Run: `python -m research.article25.data`, `python -m research.article25.run`, `python -m research.article25.evaluate`.
Numbers: `output/result.json`. Trials **T00367–T00374** (8 = 4 models × 2 brackets).

**Data used.** BTCUSDT perp. Plans every 4 h from **2022-10-08 00:00 to 2025-12-01 20:00 UTC** (period A, decides);
walk-forward test years 2023, 2024, 2025. Period B (2025-12-03 → 2026-11-29, opened 2026-12-07, **NOT CLEAN**) is
reported only. Labels from 1m last / mark klines (Binance Vision, 2021-08 → 2026-11-30), real funding, board costs.

## Verdict

**LR rejected for both brackets. No simpler model replaces M0. The board keeps M0.**

| condition (design) | B1 (1σ / 1.5σ, 24 h) | B2 (0.5σ / 1σ, 4 h) |
|---|---|---|
| 1. better than M0, M1, M0-cal (95 % CI of loss difference < 0) | no: worse than M0 and M1 | no: worse than M0 |
| 2. better or equal in every test year | no | no |
| 3. calibrated within ±5 points per decile | no | no |
| 4. accepted plans beat rejected | no (36 plans accepted, CI −0.32 … +0.28 R) | not evaluable: no plan accepted |
| **kept** | **no** | **no** |

M1 and M0-cal against M0 alone (the simpler-model fallback): neither passes. M1 is close to M0 for B1 (log loss
+0.0019, CI −0.0008 … +0.0046) and worse for B2. Isotonic M0-cal is worse than M0 in both brackets.

## Scores on the test years (12 746 B1 plans, 12 762 B2 plans; lower is better)

| bracket | metric | LR | M0 (board) | M1 | M0-cal |
|---|---|---|---|---|---|
| B1 | log loss | 0.3740 | **0.3621** | 0.3640 | 0.3688 |
| B1 | Brier | 0.1051 | **0.1037** | 0.1040 | 0.1046 |
| B2 | log loss | 0.5023 | **0.4970** | 0.5026 | 0.5513 |
| B2 | Brier | 0.1595 | **0.1585** | 0.1599 | 0.1614 |

LR − M0 (per-day means, widest 95 % day-block CI): B1 log loss +0.0118 (+0.0047 … +0.0199), B2 +0.0053
(+0.0005 … +0.0105). LR is significantly **worse** than the board in both.

Per year, LR beat M0 only in 2025 for B2 (log loss 0.4945 vs 0.4990). On period B (not clean), LR scored best in
both brackets (B1 0.3347 vs M0 0.3389; B2 0.4830 vs 0.4888). This carries no weight: that year was already opened,
and it is the opposite of the walk-forward result.

## What the numbers say

- **The board's probability of "target first" is already well calibrated.** For B1 (test years) M0 says 11.1 % on
  average and the observed rate is 11.8 %. By decile, its predictions run from 7.1 % to 15.5 %, observed 8.7 % to
  13.5 %. The touch overstatement found in article 22 (±1σ touch either side) does not carry over to a target that
  must come before a stop.
- **LR did not learn a stable pattern; it learned the training years.** LR is spread too wide: its lowest decile says
  2.6 % where 9.8 % happened, and its highest says 20.3 % where 16.5 % happened. Its coefficients (2025 fold, B1)
  are small and mostly look like trend persistence (+0.19 for the 24 h state, +0.14 for the 14 d state) plus a long
  bias (+0.23 for LONG) that only held in the bull years it was trained on. The 2023 fold was trained on 3 months
  (1 010 plans; the board model is first defined on 2022-10-08, not "late 2021" as the design text estimated).
- **Regime, not setup.** By σ_24h tercile, LR loses to M0 in all three terciles of B1 and in the mid and high terciles
  of B2. The inputs carry no information about the target-first probability that the volatility model does not
  already carry.
- **These fixed brackets lose money after costs.** Mean net R per plan: B1 −0.037 R (LONG −0.002, SHORT −0.073),
  B2 −0.213 R. Exits: B1 64 % time / 24 % stop / 12 % target; B2 31 % / 49 % / 20 %. A 4-hour, half-σ stop pays
  about a fifth of R in fees and slippage on every trade.

## A flaw in the design (lesson for any v2; not corrected after seeing results)

The design's EV rule, EV = p·rr − (1 − p), counts every non-target exit as a full −1 R loss. With 64 % time exits in
B1 (average R near 0), the break-even p is about 0.42, while every model's p stays below 0.28. So condition 4 could
almost never be met for these brackets, whatever the model. A v2 must predict stop-first and target-first separately
(or the expected R of a time exit) and compute EV = p_target·rr − p_stop + (1 − p_target − p_stop)·E[R | time].

## Integrity notes

- 36 312 plans built, 36 236 used. Dropped: 60 plans whose open interest was 0 in the Binance `metrics` file (471 such
  5-minute rows, e.g. 2024-07-10 … 07-15; treated as missing, decided before evaluation); 16 B1 plans around
  2023-02-24 whose funding needed the mark price of a day missing from Binance's 1m mark file (2023-02-25).
- Two bugs were found and fixed **before any label or result was seen**:
  1. In `lab/live/paper.py`, a funding row without `mark_price` never took the minute's mark price. The fallback
     aligned on exact timestamps, and Binance funding times carry milliseconds. The live journal was not affected,
     because the API sends `mark_price`. Fixed with a test.
  2. A plan column was overwritten by the direction feature. It is now named `dir`, with a test.
- One reporting bug was found after the first evaluation. Condition 4 for B2 read `true` in trial **T00371** although
  no plan was accepted (an empty confidence interval compared as > 0). It is fixed and tested. `result.json` was
  regenerated and now says not evaluable / `false`. The trial row is kept as written (trials are never edited). The
  verdict was `passes: false` both times.
- Entry fills at the open of the minute **after** t (`paper.settle` unchanged: the minute after the plan minute). The
  design text said "the open of the minute t".
- Monte Carlo: 2 000 paths per origin and model, seed 25, close-path first passage (board basis). Labels: 1m intrabar,
  mark-price stops. The comparison is against the probabilities as the board shows them.

## Decision for the system

Nothing changes on the Board or in the paper journal. For an owner's plan, the Board's P(stop first) / P(target
first) from M0 is the best of the four estimates tested. ML on these inputs did not help. The next ML step that has
a reason to work is the owner's own journal (question 4, ≥ 30–50 trades), where the inputs are the owner's
setups, not generic market state.
