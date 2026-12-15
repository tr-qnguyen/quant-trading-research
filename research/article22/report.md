# Article 22 — Touch probabilities: M1 block bootstrap vs M0 on the opened year (report, 2026-12-15)

Design declared first: `design.md` (written and hashed before any code; the design SHA-256 is stored in
`output/result.json` and in the trials). Code: `run.py`, `evaluate.py` (reusing article 21's forecast and scoring code
unchanged); tests `tests/test_article22.py`, `tests/test_article23.py`. Trials: see `research/trials.csv`, strategy
`a22_touch_m1_vs_m0`. Evaluated once.

**Data:** BTCUSDT 15m last price, origins 07:00 / 13:00 UTC, **2025-12-03 → 2026-11-27 (720 origins)**, bars up to
2026-12-02 23:45 UTC. This year was opened on 2026-12-07 and used by article 17 for M0 monitoring: **not clean
out-of-sample**. M1 had never been run on it. Data after 2026-12-02 (the new holdout) was not read.

## Decision: M0 stays (not enough evidence under the declared rule)
| rule | result |
|---|---|
| 1 ±1σ touch Brier win, Holm, both block lengths, ≥ 2 horizons | **pass at all 3** (Holm p ≤ 0.003) |
| 2 stop touches (−1/−2/−3σ) not worse, CI upper < +2% | **fail**: −2σ CI up to +4.1% (72h) / +7.1% (120h); −3σ up to +5.1% (72h) |
| 3 IS98 not worse, CI upper < +3% | **fail**: CI upper +5.1% (24h), +8.0% (72h), +7.4% (120h) |
| 4 block length robust (L = 1, 5 days) | pass |

Point estimates favour M1 almost everywhere (M1 vs M0, relative change of the score, lower is better):

| h | ±1σ touch Brier | −1σ | −2σ | −3σ | IS98 | IS80 | MAE 1% |
|---|---|---|---|---|---|---|---|
| 24h | **−8.7%** [−12.6, −4.4] | −2.4% | −0.3% | −1.4% | −1.1% [−7.9, +5.1] | −3.0% | −17% |
| 72h | **−8.7%** [−12.8, −4.0] | −3.1% | −0.7% | −1.4% | +0.3% [−9.5, +8.0] | −2.8% | −25% |
| 120h | **−9.2%** [−14.3, −3.1] | −2.5% | −0.6% | −2.1% | −1.1% [−13.2, +7.4] | −2.6% | −28% |

The failures are wide intervals, not worse estimates: with ~70 non-overlapping 5-day windows a year, a ±2–3% bound is
out of reach. This is the "power is limited" case stated in the design. It does not license a rule change.

## Board error vs reality (descriptive)
Predicted / observed touch probability and tail exceedances, M0 (the board) and M1_L3, close-path basis:

| period | model | h | ±1σ touch | −1σ stop | −3σ stop | lower 1% exceed | 98% cover |
|---|---|---|---|---|---|---|---|
| 2023-02 → 2025-11 | M0 | 24h | 53 / 40 | 25 / 20 | 0.5 / 1.2 | 1.2% | 97.2% |
| | M0 | 120h | 50 / 42 | 21 / 20 | 0.5 / 1.7 | 1.4% | 95.9% |
| | M1 | 24h | 40 / 40 | 19 / 20 | 1.5 / 1.2 | 0.9% | 98.0% |
| | M1 | 120h | 42 / 42 | 18 / 20 | 1.5 / 1.7 | 1.2% | 97.7% |
| 2025-12 → 2026-11 | M0 | 24h | 58 / 42 | 30 / 24 | 0.6 / 2.4 | 1.7% | 97.5% |
| | M0 | 120h | 58 / 39 | 32 / 24 | **0.4 / 5.0** | **3.5%** [1.0, 6.8] | 94.2% |
| | M1 | 24h | 45 / 42 | 24 / 24 | 1.9 / 2.4 | 1.0% | 98.1% |
| | M1 | 120h | 49 / 39 | 28 / 24 | 2.0 / 5.0 | 2.6% [0.4, 5.6] | 95.6% |

What this says, in plain terms:
- **The board over-states small moves and under-states large ones.** M0 says a ±1σ touch is ~55% likely; it happened
  ~40% of the time. It says a −3σ stop over 5 days is ~0.5% likely; it happened 1.7% (2023–25) and 5.0% (2025–26).
- **M1 fixes the small-move bias completely in 2023–25 and mostly in 2025–26, and halves the large-move gap**, but
  still under-states −3σ stops in the last year (2.0% vs 5.0%). 2025–26 had larger multi-day moves than either model
  expected (M0 lower 1% exceeded 3.5% of the time at 120h).
- The 5-day tail problem (articles 17, 19–21) is real and bigger in the last year. No tested model fixes it.

## Board
The fan bands and touch numbers stay M0. The page's warning stays, now with the measured sizes: ±1σ touch about
15 pp too high; −3σ / 5-day stop roughly 3–10× too low. Next step (needs its own design): re-test M1 for touch numbers
on the new holdout (data after 2026-12-07) once ≥ 6 months exist; the margins in rules 2–3 will then be
judged on more data, not loosened.
