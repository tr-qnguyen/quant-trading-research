# Article 25 — Plan evaluator: P(target before stop) and net EV, logistic vs M0 / M1 / recalibrated M0

Status: **APPROVED by the owner on 2026-12-15 ("vậy bạn làm đi"), FROZEN the same day before any 1m / open-interest
data was downloaded and before any code of this article existed.** Hashed in `research/journal/prereg_registry.csv`;
any later change is a new file with its own row. Background: `research/ml/ml_audit_20261215.md`.

Changes from the draft written earlier that day, all made before seeing any data of this article:
(1) decision times every 4 h instead of every 15m bar: the Monte Carlo benchmarks cost one simulation per decision
time, and 4-hourly plans already overlap within a 24 h label; (2) test years 2023, 2024, 2025, because the board model
first has a 250-day residual pool in late 2021, leaving under 6 months to train a 2022 fold; (3) every `[~]` default
replaced by the value below.

## Question

For a plan fixed in advance, does a logistic model of P(target first) give better-calibrated probabilities, and a
better accept / reject decision by expected value, than the board's M0, the article 22 M1 and isotonic-recalibrated
M0? This is a question about the quality of the probabilities. It makes no claim about strategy edge.

## Data

- BTCUSDT perp. 15m last bars `BTCUSDT_last_15m`, taker flow `BTCUSDT_flow_15m`, funding `BTCUSDT_funding`
  (stored, `include_holdout=True`, never read past 2026-11-30 23:59 UTC).
- New downloads, raw kept unchanged under `data/raw/binance_vision/`, SHA256 checked: 1m last and mark-price
  klines, monthly files 2021-08 → 2026-11; daily `metrics` (open interest, 5 min) 2021-08-01 → 2026-11-30.
- Decision period A (decides): origins up to 2025-12-01 20:00 UTC, so every label ends before the holdout cutoff
  2025-12-03.
- Period B (reported only, **NOT CLEAN**: opened on 2026-12-07): origins 2025-12-03 00:00 → 2026-11-29 20:00 UTC.
  No setting is chosen from it. Data after 2026-11-30 is not read (a test asserts the last 1m bar).

## Plans and labels

- Decision times t: 00, 04, 08, 12, 16, 20 UTC, from the first t where the board model is defined (σ table, EWMA
  variance, ≥ 250 days of residuals, calibrated σ for 4 h and 24 h). One LONG and one SHORT plan at each t.
- Reference price c = the last 15m close before t. σ_h = the board's calibrated σ (log units) for horizon h at t
  (`research.article21.run.inputs_from_bars`, unchanged).
- Brackets (fixed): **B1** stop 1.0 σ_24h, target 1.5 σ_24h, hold 24 h. **B2** stop 0.5 σ_4h, target 1.0 σ_4h,
  hold 4 h. Prices: stop = c·exp(−d·k_s·σ), target = c·exp(d·k_t·σ), d = +1 LONG, −1 SHORT.
- Label: `lab.live.paper.settle` called **unchanged** on 1m last and mark bars and the funding file. Taker entry at
  the open of the minute t, mark-price stop, last-price target, same-minute stop and target = stop, time exit at
  t + hold. Costs: the board's `COSTS` (taker 0.05 %, maker 0.02 % on the target, entry slippage 0.01 %, stop
  slippage max(0.02 %, 0.1 × ATR(14) of 15m at t)), real funding. qty = 1; risk_usd = the board calculator's loss per
  unit (`lossUnit` in `lab/live/board_calc.js`, funding term from the last known rate and interval at t).
- y = 1 if exit_reason = target, else 0. net R = net_pnl_usd / risk_usd is stored with every label.
- A plan with any missing input (a feature, 1m bars, a funding mark price) is dropped and counted by reason.

## Features (all known at t; 10 inputs + intercept)

1. log(σ_4h / σ_24h).
2.–4. d × board momentum state 24 h, 14 d, 65 d (`lab.live.state.momentum_z`, `state_of`: UP = +1, FLAT = 0,
   DOWN = −1).
5. d × taker imbalance of the last 4 closed 15m bars: Σ(2·taker_buy − volume) / Σ volume.
6. d × last funding rate with funding_time ≤ t, in basis points.
7. log(OI_t / OI_{t−24h}), OI = `sum_open_interest` of the latest metrics row with create_time ≤ t − 5 min.
8. Room to the previous UTC day's extreme in the trade direction, in σ_24h: LONG log(H_prev / c) / σ_24h,
   SHORT log(c / L_prev) / σ_24h, clipped to [−5, 5].
9. US hours: 1 if t is 12:00 or 16:00 UTC.
10. d.

Inputs are standardised with the training fold's mean and standard deviation.

## Models (per bracket)

- **M0**: board FHS (i.i.d. residual draws), 2 000 paths, 15m close-path first passage (`lab.live.state.first_passage`):
  P(target first) as the board shows it. **M1**: stationary block bootstrap, mean block 288 bars (article 22 M1_L3).
  Both with the article 21 code unchanged, seed 25, pool = residuals of the 365 days before t.
- **M0-cal**: isotonic regression (pool-adjacent-violators) of y on M0's probability, fitted on the training fold.
- **LR**: logistic regression with an L2 penalty λ = 1 on the 10 standardised inputs (intercept not penalised),
  Newton iterations, numpy only.
- Probabilities are clipped to [0.00025, 0.99975] (half a path out of 2 000) for log loss.

## Validation

- Walk-forward, period A. Test folds: calendar years 2023, 2024, 2025 (to 2025-12-01). Training for a fold: every
  earlier plan whose label window [t, t + hold] ends before the fold starts (purging). Training only uses the past,
  so no embargo is needed.
- Period B: models trained on all of period A, scored on B, reported, no decision weight.
- Scores per bracket: log loss and Brier. Differences d = loss(LR) − loss(benchmark) for benchmark ∈ {M0, M1, M0-cal}
  (negative = LR better). Inference: per-day means of d, moving-block bootstrap over days with blocks 5, 10, 20 days,
  2 000 resamples, seed 25. The reported 95 % CI is the widest of the three.
- Reliability: LR probabilities in deciles over the pooled test folds, mean probability vs observed frequency.
- Decision value: a plan is accepted when EV = p·rr − (1 − p) > 0, rr = the board calculator's gain / loss per unit.
  Compare the mean net R of accepted vs rejected plans (same day-block bootstrap).
- Also reported, no decision weight: scores per year, per σ_24h tercile (regime vs setup skill), and the share of
  target / stop / time exits.

## Decision rule (fixed now)

LR is **kept as an advisory line** only if, for both brackets:
1. log loss and Brier better than M0, M1 and M0-cal on the pooled test folds, with the upper end of every 95 % CI of d
   below 0;
2. mean loss ≤ each benchmark's in every test year (log loss and Brier);
3. |mean probability − observed| ≤ 0.05 in every decile with ≥ 200 plans;
4. accepted plans' mean net R above rejected plans', with the lower end of the 95 % CI of the difference above 0.

Otherwise LR is rejected and recorded. If M0-cal or M1 meets conditions 1–3 against M0 (with M0 as the only
benchmark), that simpler model is proposed to the owner instead. Nothing changes the board or the trading rules
without a separate owner decision.

## Trials

One row per model × bracket in `research/trials.csv` (LR, M0-cal, M1, M0 × B1, B2 = 8), with parameters, data hash,
status, the pass / fail of each condition.

## Out of scope

Order-book (L2 / L1) features, setup-specific models, the owner's-journal similarity (needs 30–50 trades), other
model classes, any tuning of λ, the brackets or the features.
