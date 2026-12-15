# Article 21 — Tail and stop-loss risk of the board's Monte Carlo (report, 2026-12-15)

Design declared first: `design.md` (v2, approved by the owner before any code). Code: `tails.py`, `run.py`,
`evaluate.py`; tests `tests/test_article21.py` (22, incl. a walk-forward perturbation test). Trials **T00356–T00360**
(M1_L3, M1_L1, M1_L5, M2, M3). BTCUSDT 15m before `holdout_start`; evaluation origins 07:00/13:00 UTC,
2023-02-02 → 2025-11-27 (2 060). 2 000 paths per origin, seed 21. Evaluated once.

## Decision: M0 stays. No challenger met the adoption rule.
Holm-adjusted p for "challenger has a lower 98% interval score than M0" was 1.0 in all 9 decision cells.

| Model | IS98 vs M0 (24h / 72h / 120h) | rules failed |
|---|---|---|
| M1 block bootstrap, L = 3 days | −0.7% / +1.7% / −2.7% (p 0.39 / 0.64 / 0.33) | 1 no win; 3 4h guardrail (CI upper +3.2% > +3%); 4; 5 MAE non-inferiority not shown |
| M2 Student-t | −0.3% / −0.8% / −0.5% (p 0.35 / 0.33 / 0.41) | 1; 5; 6 calibration (upper tail 2.1% at 72h, 3.1% at 120h) |
| M3 EVT-POT | +225% / +826% / +2 388% | invalid model, see below |

## M3 is invalid: error in the design formula (found after the run, not corrected)
The design's quantile formula multiplied the exceedance rate by the extremal index θ:
q = u + β/ξ·[(p/(θ·F̄u))^(−ξ) − 1]. θ belongs in return levels of block maxima, not in the marginal quantile of one
forecast. Overlapping windows make θ tiny (0.017 at 120h), so p/(θF̄u) > 1 and the "1% quantile" fell inside the
threshold, at 120h even with the wrong sign (q01 = +0.30σ, q99 = −1.30σ). The unit test used independent data
(θ = 1) and could not catch it. As agreed before the run, the model was not fixed and re-run after seeing results:
M3's numbers above are kept in the trial log as a failed design, not as evidence about EVT. A corrected M3
(marginal quantile without θ) would be a new, separately declared trial. The M1/M2 conclusion does not depend on M3:
none of their unadjusted p-values is below 0.05.

## What the run does show (descriptive, no adoption weight)
M0 in this sample (block-bootstrap 90% CIs):

| h | lower 1% exceed | upper 1% exceed | 98% cover | 80% cover | ±1σ touch pred / obs |
|---|---|---|---|---|---|
| 4h | 1.3% [0.9, 1.7] | 1.4% [1.0, 1.8] | 97.3% | 83.6% | 45% / 38% |
| 24h | 1.2% [0.7, 1.7] | 1.6% [1.0, 2.2] | 97.2% | 85.4% | 53% / 40% |
| 72h | 1.3% [0.6, 2.0] | 1.5% [0.7, 2.4] | 97.2% | 83.9% | 51% / 41% |
| 120h | 1.4% [0.4, 2.4] | **2.8% [1.4, 4.3]** | 95.9% | 83.2% | 50% / 42% |

- With dependence-aware CIs, M0's **lower** tail is within error at every horizon; the clear miss is the **upper**
  tail at 120h. Article 17's "lower tail too thin" relied on Kupiec, which ignores the overlap.
- **M1 fixes the ±1σ touch overstatement almost exactly:** predicted / observed 40% / 40% (24h), 41% / 41% (72h),
  42% / 42% (120h), against M0's 50–53% predictions; Brier −3% to −6%. Its 1% exceedances are 0.8–1.2% per side.
  This is the "centre too wide" defect, and it supports the mean-reversion hypothesis. It did not count for adoption:
  the declared primary score is IS98, and the MAE / 4h non-inferiority bounds were not met at the given sample size.
- 2022 sub-sample (Aug 2022 – Jan 2023 only, σ undefined before): M1_L3 IS98 −7% to −14% vs M0, same direction.
- Stress (hourly origins, heavily overlapping; counts are not rates): FTX, 24h lower-1% breaches M0 45/240,
  M1 32/240, M2 47/240; 120h M0 67/240, M1 49/240. May 2021 and Terra/LUNA undefined (σ needs history to 2022-08).

## Board
Unchanged. The page keeps the warning that long-horizon tails and touch probabilities are not reliable in size.

## Follow-ups (each needs its own declared design; trial count now 360)
1. Article on touch probability: M1 vs M0 with the ±1σ / stop touch Brier as the primary score. The 2023–2025
   sample has now been seen, so the test must use data not yet looked at: the period collected from now on (the
   holdout stays closed).
2. Corrected M3 (no θ in the marginal quantile), declared separately.
