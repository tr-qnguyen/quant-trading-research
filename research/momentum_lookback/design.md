# Momentum lookback study — design (written 2026-12-08 17:30 UTC, before any result)

## Question

The dashboard and article 13 use momentum horizons 130 / 65 / 14 / 2 days. Where do they come from, and do they (or
nearby lookbacks) carry information about the next 5–40 days? Do they tell a rally inside a downtrend apart from a
reversal?

## Two stages, kept apart

| stage | data | role |
|---|---|---|
| **Exploratory** (this file) | BTC, ETH, SOL 2021-01-01 → 2025-12-02; ^NDX, ^GSPC 1999-01-04 → 2025-12-02 (`lab.data.store.load`, holdout excluded) | describe, compare lookbacks, form at most 2 hypotheses. **No claim.** All of this data has been used by earlier articles. |
| **Confirmatory** (`confirm_design.md`, written after the exploratory stage and **before** the data is downloaded) | ^GSPC 1950-01-03 → 1998-12-31 and ^NDX 1985-10-01 → 1998-12-31 from Yahoo (free), never used by this project | test the declared hypotheses once |

Not used: BTC 2020 (reserved for article 16 E1b), the opened holdout 2025-12-03 → 2026-12-02 (inspected), GOLD
(XAUUSDT history too short; GLD is a proxy).

## Exploratory measurements (fixed now)

- Lookbacks n ∈ {2, 5, 10, 14, 20, 40, 65, 90, 130, 180, 250} days; horizons h ∈ {5, 10, 20, 40} days.
- Signal at close t: m_n = log(C_t / C_{t−n}). Outcome: log(C_{t+1+h} / C_{t+1}), with one day skipped.
- **Predictive spread** = mean(outcome | m_n > 0) − mean(outcome | m_n < 0). The t statistic is HAC (Newey-West,
  lag h). Results are reported per asset, and per sub-period:
  - NDX / SPX: 1999–2007, 2008–2015, 2016–2025;
  - crypto: 2021–2022, 2023–2025.
- **Trading check** per lookback: long / flat on m_n > 0, decided at close t, earning the close-to-close return
  from t+1, with costs on |Δposition|:
  - 0.06 % per side for crypto (fee + slippage, as in `run_daily`);
  - 0.02 % for the index proxies (estimate).

  NET Sharpe vs buy & hold. Funding and CFD financing are not modelled, so this is labelled **NET OF TRADING COSTS
  ONLY**.
- **Downtrend-rally events**: m_14 crosses from ≤ 0 to > 0 while m_130 < 0, de-clustered by 10 days (`lib.cross_up_events`).
  - Outcomes after h = 5, 10, 20, 40:
    - forward return;
    - P(up);
    - class DOWN / FLAT / UP at ±0.5 σ√h (σ = EWMA forecast at t);
    - max drawdown and run-up;
    - P(new close below the 20-day pre-event low within 40 days), i.e. the downtrend resumed.
  - Compared with:
    - all days with m_130 < 0;
    - all days;
    - the mirror event (m_14 crosses up while m_130 > 0: the end of a pullback in an uptrend).
  - Wilson 95 % intervals. Events overlap in time across assets, so assets are not pooled.
- **Sideways**: |m_65| / (σ√65) < 0.5 vs the rest. Outcomes are forward |return| and forward realised volatility.
- Every run is logged in `research/trials.csv` as `mom_lookback_explore`, with the grid size in params. The
  multiple-testing burden (11 × 4 × 5 assets) is reported with every number. Nothing from this stage is called
  significant.

## Rules

- No dashboard parameter is changed by this study. A change would need the confirmatory result and an owner
  decision.
- Correlation is not causation. These are conditional frequencies, not effects.
