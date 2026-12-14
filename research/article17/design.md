# Article 17 — Market State Board: horizon evaluation (declared 2026-12-14, before any number was computed)

Purpose: measure how well the board's models describe BTCUSDT over day/swing horizons. This is NOT a strategy test.
No entry/exit rule is evaluated, so nothing here can say which holding period is optimal.

## Three different things (owner, 2026-12-14)
- **Forecast horizon h**: the window a model describes (here 15m … 120h after the forecast time).
- **Holding period**: how long a real position is held. Not tested here (no entry/exit rule).
- **Setup validity**: how long the conditions of a setup stay true. Not tested here (owner's discretionary setups).

## Data
- BTCUSDT USD-M last price, 15m bars, `lab.data.store.load("BTCUSDT_last_15m")` (data contract, UTC).
- **Evaluation sample**: bars 2021-01-01 → 2025-12-02 (store default). First 365 days = burn-in; forecast origins
  2022-01-01 → 2025-12-02. All model choices, tolerances and conclusions use this sample only.
- **Monitoring sample**: 2025-12-03 → 2026-12-03, the holdout opened on 2026-12-07 (`research/holdout.md`). Reported in a
  separate table, never used to change a model, tolerance or threshold.

## Notation
- r_k = ln(C_k / C_{k−1}), 15m log return of bar k.
- Slot(k) = 15-minute slot of the UTC day (0–95) × {weekday, weekend} → 192 slots.
- Diurnal profile p(slot) = mean r² in that slot / mean r² of all bars, over the 365 days before the first day of the
  month of the origin (re-estimated monthly, past data only). Normalised so the mean over all bars of the window is 1.
- Forecast origin t = every full UTC hour; only bars closed at t are used.
- Window of horizon h = the next h/15m bars. Targets: R_h = ln(C_{t+h} / C_t); RV_h = Σ r² over the window.

## Volatility models (2, fixed)
- **A — naive square-root-of-time (benchmark):** σ²_A(h) = σ²_D × h / 24h, σ²_D = EWMA λ = 0.94 of daily r² (UTC days),
  known at the last daily close before t. This is the method the owner said must not be assumed correct.
- **B — seasonal EWMA (Andersen–Bollerslev 1997 periodicity + RiskMetrics):**
  u_k = r_k² / p(slot_k);  v_{k+1} = λ₁₅ v_k + (1 − λ₁₅) u_k, λ₁₅ = 0.94^(1/96) (the same 11-day memory as daily λ 0.94);
  σ²_B(h) = v_t × Σ_{k in window} p(slot_k). Start: v = mean u of the first 30 days.
- **Calibrated versions (board layer L1b):** σ²_c(h) = c_h(t) × σ²(h), c_h(t) = mean of R_h² / σ²(h) over the origins of
  the 365 days before t whose windows ended before t (past only). Reported for A and B.

Loss and tests per horizon h ∈ {15m, 1h, 4h, 24h, 72h, 120h}:
- QLIKE(RV_h, σ²(h)); Diebold–Mariano B vs A, one-sided, Newey–West lags = h in hours + 5 (overlapping windows).
- Holm over the 6 horizons.
- mean z², z = R_h / σ(h), with a moving-block bootstrap 95 % CI (block = max(24, 2 × h in hours) origins).

## Monte Carlo (FHS on model B, board layer L2)
- Standardised residuals e_k = r_k / sqrt(v_k p(slot_k)) of the 365 days before t (past only).
- Path: r̃_k = e* sqrt(ṽ_k p(slot_k)), ṽ updated with the same recursion on the simulated returns (filtered
  historical simulation, Barone-Adesi et al. 1999). e* drawn i.i.d. from the pool. Calibration factor c_h not used inside
  the simulation (it is a check, layer L5).
- Evaluation origins: every day at 07:00 UTC (London open) and 13:00 UTC (pre New York), 1 000 paths each, seed fixed.
- Checks per h: coverage of central 80 / 90 / 98 % bands of R_h; Kupiec test on the lower 1 % quantile;
  touch calibration: P(close path touches ±1 σ_B(h) within h) simulated vs observed on 15m closes (close basis: wicks
  touch more often).

## Tolerances (board layer L5 traffic light; same numbers live)
| check | green | red |
|---|---|---|
| mean z² | 0.90–1.10 | < 0.80 or > 1.25 |
| band coverage 80 / 90 / 98 % | within ±3 / ±2 / ±1 pp | beyond ±6 / ±4 / ±2 pp |
| Kupiec 1 % | p > 0.05 | p < 0.01 |
| touch probability | within ±5 pp | beyond ±10 pp |
Amber = between green and red.

## Momentum: conditional frequencies (board layer L3)
- Lookbacks L ∈ {4h, 24h, 72h, 14d, 65d}; z_L = ln(C_t / C_{t−L}) / sqrt(v_t Σ_{last L bars} p(slot)) (model B variance of
  the lookback window, past only).
- State: DOWN z < −1, FLAT −1 ≤ z ≤ 1, UP z > 1 (fixed, not fitted).
- For each (L, h), h ∈ {1h, 4h, 24h, 72h, 120h}: P(R_h > 0 | state) with Wilson 95 % CI and n; base rate P(R_h > 0);
  mean R_h per state in bps.
- Test statistic: D = P(up | UP) − P(up | DOWN); two-sided p from a moving-block bootstrap of origins
  (block = max(24, 2 × h in hours), 2 000 resamples, seed 17). Holm over the 25 cells.
- A cell is called **informative** only if: Holm p < 0.05 AND |mean R_h(UP) − mean R_h(DOWN)| > 12 bps (round-trip taker
  fee 2 × 0.05 % + slippage 2 × 0.01 %) AND D has the same sign in 2022–2023 and 2024–2025.
  Informative ≠ tradable: no entry, exit or cost-of-holding model is tested.

## Session structure (descriptive)
Share of the average daily variance by UTC hour, weekday vs weekend; and by session window (UTC): Asia 00–07,
London 07–13, New York 13–20, late 20–24.

## Trials (rule 6)
One row each in `research/trials.csv`: volatility horizons (6 tests), Monte Carlo (6 horizons), momentum (25 tests);
the monitoring sample is logged as separate rows marked `opened_holdout_monitoring`.

## What the report may and may not say
- May: which horizons each model describes within tolerance; how uncertainty grows with h; where data is insufficient.
- May not: an optimal holding period, or that a horizon is profitable.
