# Research article 9 — daily time-series momentum, sized by GARCH volatility (declared 2026-12-05, before any
momentum return was computed)

## Data
BTCUSDT (primary), ETHUSDT, SOLUSDT perp daily bars, real funding; 2021-01-01 → 2025-12-02 (holdout excluded).
Trading starts 2022-01-01 (GARCH needs 365 days; momentum needs 120).

## Rules (decided at the daily close t, executed at the next daily open, 00:00 UTC)
- **Signal:** s_t = average of sign(log P_t − log P_{t−N}) for N ∈ {20, 60, 120} days → s ∈ {−1, −⅓, ⅓, 1}.
  Long **and** short (perpetuals). Lookbacks are the usual 1-, 3- and 6-month horizons from the literature;
  chosen once, no other values are tried.
- **Size (volatility targeting):** w_t = s_t × (0.40 / √365) / σ̂_{t+1}, σ̂ = GARCH(1,1) forecast of article 8.
  Target 40% a year (about half of BTC's own volatility). |w| capped at 2 (max 2× notional / equity).
- **Daily return:** R_{t+1} = w_t × (close_{t+1} / open_{t+1} − 1) − cost × |w_t − w_{t−1}| − w_t × Σ funding rates
  paid on day t+1. Cost = taker 0.05% + slippage 0.01% per unit of traded notional. Funding at its real times and
  rates (positive rate: longs pay).
- **Liquidation check:** with the account's full equity as margin, a position is liquidated if the intraday
  adverse move × w exceeds ~1 − mmr; every day is checked with the M15 high/low and any hit is reported as a total
  loss of the account (it is not expected at w ≤ 2).

## Benchmarks
- **Buy & hold** the same coin, 1× notional, from 2022-01-01 (paying funding, one entry cost).
- **Vol-targeted long-only** (w = target / σ̂, s ≡ 1): separates the momentum effect from the sizing effect.

## Tests
- Primary (BTC): (a) H0: mean daily net return of momentum ≤ 0; (b) H0: Sharpe(momentum) ≤ Sharpe(buy & hold).
  Paired moving-block bootstrap of days (block 20, 10,000 draws, seed 0), one-sided; Holm over the 2.
- Secondary: the same for ETH, SOL and an equal-weight portfolio of the 3; split in-sample (2022–2023) /
  out-of-sample (2024 → 2025-12-02). Reported: CAGR, annual vol, Sharpe, max drawdown, worst month, turnover,
  cost and funding paid, share of days long / short.
- Logged: one trial per coin and one for the portfolio (strategy `tsmom_vt` 0.1.0) in `research/trials.csv`.
- Decision: "supported on BTC" only if both primary tests have Holm p < 0.05. If supported, the next step is the
  plan in SPEC (other coins already in this test; then the single holdout test). Realistic expectation stated
  before: Sharpe 0.5–1, deep drawdowns, many losing months; 4 years is a short sample for a daily strategy.
