# Article 20 — Monte Carlo paths scaled to the HAR + DVOL σ (design, declared 2026-12-15)

Article 19 adopted HAR + DVOL (C2) for the σ shown on the BTC board. The simulated paths (FHS, article 17) still start
from the seasonal-EWMA variance, so the fan chart and the σ table can disagree (on 2026-12-14 the 24h figures were
±5.5% and ±3.1%). Question: should the paths be scaled to the C2 σ?

## Candidate
- **MC-B (current):** FHS paths from v₀ = model B variance at the origin (article 17).
- **MC-H:** the same paths multiplied by √ρ, with ρ = C2_cal(24h) / B_cal(24h), the ratio of the two calibrated 24h
  variances at the origin. The recursion vₖ₊₁ = vₖ(λ + (1 − λ)e²) is linear in v₀, so this equals starting from
  v₀·ρ with the same draws. The comparison is therefore paired.

## Data and sample
BTCUSDT 15m, `load("BTCUSDT_last_15m")`, before `holdout_start`. Origins: 07:00 and 13:00 UTC in the article 19
common sample (2023-02-02 → 2025-11-28). 1 000 paths per origin, residual pool of 365 days (min 250), seed 20.
C2 and B are computed exactly as in article 19 (`research/article19/run.py`).

## Tests (horizons 15m, 1h, 4h, 24h, 72h, 120h)
- Interval score (Gneiting & Raftery 2007), summed over the central 80%, 90% and 98% bands:
  (u − l) + (2/α)(l − y)·1{y < l} + (2/α)(y − u)·1{y > u}. Lower is better.
- Test: one-sided Diebold–Mariano (MC-H better), Newey–West lags of h(hours) + 5, Holm over 6 horizons.
- Coverage, Kupiec test and touch grades as in article 17, for both.

## Adoption rule (fixed now)
MC-H replaces MC-B on the BTC board if Holm p < 0.05 at 4 or more horizons and no 90% coverage is graded red.
Otherwise the paths stay as they are, and the page states that the fan and the σ table come from different models.
No other variant is tried.

## Trials
One trial, period "evaluation".
