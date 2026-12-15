# Article 25 — Plan evaluator: P(target before stop) and net EV, logistic vs M0 / M1 (DRAFT design)

Status: **DRAFT, written 2026-12-15, not approved, nothing run.** Owner chose design only (2026-12-15). Before any run:
owner approval, then this file is frozen and hashed in `research/journal/prereg_registry.csv`. `[~]` = default chosen
without data, open to change only before approval. Background and reasoning: `research/ml/ml_audit_20261215.md`.

## Question

For a plan fixed in advance, does a logistic model of P(target first) give better-calibrated probabilities, and a
better accept / reject decision on EV, than the Board's M0 and the article 22 M1? This is a probability-quality
question. It makes no claim about strategy edge.

## Data

BTCUSDT perp, 2021-01-01 → 2025-12-02 (pre-holdout). 1m last and mark klines (Binance Vision, download needed), M15 bars
and taker flow (stored), funding (stored), open interest 5m from Binance Vision `metrics` (download needed, 2021 →).
The year 2025-12-03 → 2026-12-02 was opened on 2026-12-07: it is reported as a second check, labelled NOT CLEAN.
Clean test: forward data after the model is frozen.

## Observations and labels

- Decision times t: every M15 bar close; one LONG and one SHORT plan per t.
- Brackets (declared grid, not optimised) `[~]`: σ = the Board's M0 σ for the horizon at t;
  B1 stop 1σ / target 1.5σ / hold 24 h; B2 stop 0.5σ / target 1σ / hold 4 h.
- Entry: open of the first minute after t + entry slippage (as `paper.settle`).
- Label y = 1 if the target is reached first; 0 if stop first, same-minute stop and target, or time exit. Mark-price
  stop, last-price target (paper rules). The net R of every plan is stored with its label (fees, slippage, real funding).
- Generator: a function reusing `paper.settle` on historical bars, with a test that it equals `paper.settle`.

## Features (all ≤ t; ≤ 10 inputs) `[~]`

log(σ_4h / σ_24h); Board trend states 24 h, 14 d, 65 d (as −1 / 0 / +1); hour-of-day block (Asia / London / NY /
other); M15 taker delta over the last 4 bars / volume; funding rate (last); OI change over 24 h (log); distance of
price to the previous day high / low in σ. Side enters as an interaction with the directional inputs.

## Models

M0: the Board's touch probability for the same bracket. M1: article 22 block bootstrap. M0-cal: isotonic recalibration
of M0, fitted on training folds only. LR: L2-penalised logistic regression (penalty fixed `[~]` λ = 1 on
standardised inputs), numpy Newton iterations, no new dependency.

## Validation

- Expanding-window walk-forward, test folds = calendar years 2022, 2023, 2024, 2025-01 → 2025-12-02.
- Purging: drop training rows whose label window [t, t + hold] overlaps a test fold; embargo = one holding period after
  each test fold.
- Metrics per bracket: log loss, Brier (differences vs M0, M1, M0-cal with day-block bootstrap 95 % CI, blocks 5 / 10 /
  20 days, the widest), reliability by decile, net R and profit factor of plans with EV > 0 vs all plans, max drawdown
  of accepted plans in R, the same per year and per volatility decile (regime vs setup skill).
- Trials: one row per model × bracket in `research/trials.csv`.

## Decision rule (fixed now)

LR is **kept as an advisory line** only if, for both brackets: (1) log loss and Brier better than M0, M1 and M0-cal with
the 95 % CI of each difference below 0; (2) better or equal in every test year; (3) reliability within ±5 percentage
points in every decile with ≥ 200 plans; (4) accepted plans' mean net R above rejected plans' with a CI above 0.
Otherwise LR is rejected and recorded; if M0-cal or M1 passes (1)–(3) against M0, that simpler model is proposed
instead. Nothing changes the Board or the trading rules without a separate owner decision.

## Out of scope

Order-book (L2 / L1) features, setup-specific models, the owner's-journal similarity (question 4: needs 30–50 trades),
deep learning.
