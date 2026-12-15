# Article 23 — Corrected conditional EVT (M3c) vs the board's Monte Carlo M0 (design, declared 2026-12-15, NOT yet run)

Approved in principle by the owner on 2026-12-15 (follow-up 2 of article 21). Written before any code or result of
this article exists.

## 1. Why
Article 21's M3 was invalid by a design-formula error: the extremal index θ was put into the marginal quantile, and
the GPD was fitted to cluster maxima. Cluster maxima follow a different (heavier) distribution than single
observations, and θ belongs to return levels of block maxima, not to the quantile of one forecast. M3 therefore said
nothing about EVT.

## 2. Corrected model M3c (fixed; derived from theory, no tuning on results)
Same inputs as article 21 M3: past standardized outcomes z = X / σ_h(origin) from hourly origins whose windows ended
before the monthly refit (expanding window), X = R_h (both sides) and X = MAE_h (lower side).
- threshold u = 90th percentile of the side's losses;
- **GPD (ξ, β) fitted by maximum likelihood on ALL excesses over u** (the marginal tail; dependence between
  overlapping windows does not bias this estimator, it only widens its uncertainty);
- **marginal quantile q_p = u + β/ξ·[(p/F̄(u))^(−ξ) − 1], F̄(u) = exceedances / n, no θ**;
- declustering by runs (gap ≥ h) is kept only to count independent clusters; **fewer than 30 clusters → undefined**
  (unchanged rule);
- centre: empirical 10/90% quantiles of past z (as before).
A unit test with strongly dependent data (overlapping sums) checks that the quantile hits its nominal exceedance rate,
which the article 21 test (independent data) could not catch.

## 3. Samples
- **Primary: article 21's evaluation origins** (07:00/13:00 UTC, 2023-02-02 → 2025-11-27), so M3c is judged by the
  same rule and sample as M1/M2. That sample has been seen (for M0–M2); M3c has not been run on it.
- **Replication: the article 22 test period** (2025-12-03 → 2026-11-27, opened holdout, not clean). If it points the
  other way (M3c significantly worse on IS98 at a decision horizon), adoption is withheld.
- Data after 2026-12-02 23:45 UTC is not read.

## 4. Scores, inference, adoption
Article 21 design sections 5–7 apply unchanged, with M3c as the only challenger: IS98 primary at 24h/72h/120h, Holm
over 3 tests, both block lengths; IS80 non-inferiority +2%; 4h guardrail +3%; MAE 1% pinball non-inferiority +2%;
calibration rule 6. M3c has no paths, so it has no touch probabilities: if adopted it replaces M0 only for the 1%/99%
quantiles of the fan and "Where price may end", PROVISIONALLY.

## 5. Trials
2 trials (primary, replication) with all fit diagnostics (u, exceedances, clusters, ξ̂ with 90% CI per refit).
