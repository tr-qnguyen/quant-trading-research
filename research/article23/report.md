# Article 23 — Corrected conditional EVT (M3c) vs the board's Monte Carlo M0 (report, 2026-12-15)

Design declared first: `design.md` (hash in `output/result.json` and the trials). Code: `evt.py` (the corrected
quantile), `run.py`, `evaluate.py`; tests `tests/test_article23.py` (incl. a strongly dependent overlapping-sum test
that the article 21 formula fails and M3c passes) and `tests/test_article22.py` (adoption rule). Trials: strategy
`a23_evt_corrected` in `research/trials.csv`. Evaluated once.

**Samples:** primary = article 21's origins (07:00/13:00 UTC, 2023-02-02 → 2025-11-27, already seen for M0–M2; M3c never
run on it). Replication = 2025-12-03 → 2026-11-27 (opened year, not clean). Data after 2026-12-02 not read.
M3c needs ≥ 30 independent tail clusters, so it is undefined early on at long horizons: common origins in the primary
sample are 2 060 (4h), 2 006 (24h), 1 090 (72h), 422 (120h).

## Decision: M0 stays. M3c is a valid model now, but not a better one.
| h | IS98 vs M0, primary | IS80 | MAE 1% loss (CI upper) | IS98 vs M0, replication |
|---|---|---|---|---|
| 4h | −0.9% [−3.3, +1.6] | +2.2% | +0.6% (+7.0%) | +0.4% |
| 24h | −1.3% [−8.3, +5.1] | −0.9% | −2.8% (+5.2%) | +1.1% |
| 72h | +4.5% [−1.0, +10.2] | +0.4% | −6.2% (+16.5%) | +1.6% |
| 120h | −0.1% [−11.7, +12.9] | +2.5% | −24% (+40%) | −1.6% |

Holm p = 1.0 at every decision horizon. Rules failed: 1 (no IS98 win), 2 (centre: IS80 CI above +2%), 5 (MAE CI
above +2%). Rules met: 4h guardrail, calibration, no replication conflict.

## What the correction changed
| | article 21 M3 (θ in the quantile, GPD on cluster maxima) | M3c (marginal, all excesses) |
|---|---|---|
| IS98 vs M0 at 120h | +2 388% | −0.1% |
| 1% quantile at 120h | inside the threshold, wrong sign | lower 1% exceeded 2.4% [0.2, 5.5] (primary) |
| 98% coverage, 24h / 120h | — | 98.2% / 97.2% |

Fitted tail index ξ (lower tail, by monthly refit): 0.12–0.33; MAE tail 0.21–0.52. **ξ > 0 everywhere: BTC's multi-day
losses have a fat (power-law) tail**, which is what the board's 3σ stop under-statement (article 22) looks like from
the other side.

## What it means for risk
- The best-calibrated statement about the 1% multi-day loss now comes from two independent methods (M0 paths and M3c
  EVT) that agree within error on 2023–2025, and both drift too thin in 2025–26 at 72–120h (lower 1% exceeded 2–3%).
  The last year was rougher than any 365-day training window suggested.
- **Practical rule until a model passes:** at 72–120h, treat the board's 1% loss line as roughly a 2–3% line, and its
  −3σ stop probability as several times too low (article 22).

## Trial count
Articles 22 and 23 add 6 trials (4 + 2). Every adoption test so far on the board model (articles 20–23) has kept M0.
