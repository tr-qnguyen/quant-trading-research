# Research article 8 — can we forecast tomorrow's volatility better than "the last 30 days"?
(declared 2026-12-05, before any forecast was computed)

Owner's request 2026-12-05 (plan items 1–4: volatility forecast → momentum sized by it → order flow for execution
→ dashboard). This is a forecasting test, not a trading test: no trial is added.

## Data
BTCUSDT (primary), ETHUSDT, SOLUSDT perp, 2021-01-01 → 2025-12-02 (holdout excluded). Daily UTC bars:
r_t = log(close_t / close_{t−1}). Target ("truth"): realized variance RV_t = Σ of the 96 squared M15 log returns of
day t (intraday measurement, far less noisy than r_t²).

## Models (forecast of day t+1 made at the close of day t, data ≤ t only)
- **RW30** (the simple baseline): mean of r² over the last 30 days.
- **EWMA** (RiskMetrics): σ²_{t+1} = 0.94 σ²_t + 0.06 r_t², started with the first 30-day mean.
- **GARCH(1,1)**, zero mean, Gaussian quasi-likelihood, variance targeting (ω = (1 − α − β) × sample variance):
  σ²_{t+1} = ω + α r_t² + β σ²_t. Fitted on an expanding window (≥ 365 days), re-fitted on the first day of
  each month, by grid search over α ∈ [0, 0.30], β ∈ [0.50, 0.999], α + β < 0.999 (coarse grid 0.01 then fine
  grid 0.001 around the best point). numpy only (no new library).
- **HAR-RV** (Corsi 2009, uses the intraday RV): RV_{t+1} = b0 + b1 RV_t + b2 mean(RV_{t−4..t}) +
  b3 mean(RV_{t−21..t}), OLS on an expanding window, re-fitted monthly. Forecast floored at 1% of the sample mean.

## Evaluation
- Forecast days: 2022-01-01 → 2025-12-02 (every model has ≥ 1 year of history).
- Loss: **QLIKE** = RV/h − log(RV/h) − 1 (robust to noise in the target; lower is better). Secondary: MSE of
  variance, and the share of days the realized move exceeded 2 × forecast σ.
- Test: Diebold–Mariano, loss(RW30) − loss(model), Newey–West variance with 5 lags, one-sided (H0: model not better),
  per coin; **Holm over 3 models on BTC** (primary). ETH and SOL reported as robustness.
- Decision: a model "beats the simple baseline" only if Holm p < 0.05 on BTC and its mean QLIKE is also lower on ETH
  and SOL. Article 9 sizes positions with **GARCH** as the owner asked, whatever the result here; if HAR or EWMA
  is clearly better, that is reported and not switched afterwards.
