# Article 21 — Tail and stop-loss risk of the board's Monte Carlo (design v2, declared 2026-12-15, NOT yet run)

v1 (same day) was reviewed by the owner and an external review; v2 replaces it before any code or result exists.
Goal: decide whether there is enough evidence to REPLACE M0. Not: find a model that beats M0.

## 1. Problem (measured, not assumed)
Article 17 (board FHS Monte Carlo, BTCUSDT, origins 07:00/13:00 UTC):
- outer band too thin at long horizons: 98% coverage 96.6% (72h), 95.2% (120h); lower-1% exceedances Kupiec p
  0.048 (72h), 0.004 (120h);
- centre too wide: 80% coverage 83.6–85.0% at 24–72h; ±1σ touch probability 12–21 pp too high from 24h on.
Article 20: rescaling paths to the HAR + DVOL σ made the 72–120h lower tail worse.
Hypothesis (to test): i.i.d. residual draws ignore 15m mean-reversion (centre too wide) and multi-day volatility
clustering / jumps (tails too thin).

Two separate goals, judged separately:
- **Forecast quality** of the terminal return distribution (section 5a);
- **Risk-management quality**: depth of the worst move inside the horizon and the probability of touching a stop
  (section 5b). A model can be right on the terminal price and wrong on the stop, and vice versa.

## 2. Data and holdout
- BTCUSDT 15m last-price bars, `load("BTCUSDT_last_15m")`, 2021-01-01 → 2025-12-02 23:45 UTC. `holdout_start`
  2025-12-03 00:00 UTC is never read (`include_holdout` is not used anywhere in the article code; a test asserts it).
- Evaluation origins: every day at 07:00 and 13:00 UTC, 2023-02-02 → the last origin whose 120h window ends by
  2025-12-02 23:45 UTC. Same sample as article 20.
- **Pre-registered sub-sample 2022-02-01 → 2023-02-01** (same origin rule), reported separately: articles 17/20
  found the defect on 2023–2025, so evaluating the fix only there favours the fix. 2022 is a second look, with less
  training history (noted in the report).

## 3. Walk-forward rule (applies to every model)
At origin t only information with timestamp < t is used:
- the EWMA variance v_t from bars closed before t, the seasonal profile and c_h calibration as in article 17
  (trailing windows ending before t);
- the residual pool: standardized residuals of the 365 days before t;
- M2's ν and M3's GPD parameters, thresholds and declustering: refitted on the first UTC day of each month using
  only data before that day, then held fixed for the month;
- a realised outcome enters any fit only after its window has fully ended (window end < refit time).
A unit test builds an origin, perturbs every bar at or after t, and asserts that every model's forecast at t is
unchanged (`lab.validation.assert_no_lookahead`).

## 4. Models (fixed; no fourth model)
Shared: board EWMA recursion inside the paths (M0–M2), 365-day pool, seed 21, 2 000 paths per origin
(1 000 in article 17; more paths because 1% quantiles and path minima are being judged).
- **M0 (board):** FHS, i.i.d. draws of standardized residuals.
- **M1 stationary block bootstrap (Politis–Romano 1994):** residuals drawn in blocks of consecutive bars from the
  pool; block lengths geometric with mean L, blocks wrap inside the pool. Keeps intraday structure and multi-day
  runs of large residuals. **Primary L = 3 days (288 bars).** Sensitivity L = 1 day and 5 days, declared now; all three
  are run and logged. Known risk: the EWMA recursion already carries clustering, so blocks may double-count it and
  make tails too fat; calibration (5c) would show this.
- **M2 Student-t:** innovations from a unit-variance Student-t; ν by maximum likelihood on the pool at each monthly
  refit, grid ν ∈ {2.5, 3.0, …, 30}. Addresses fat tails only, not clustering.
- **M3 conditional EVT-POT (McNeil–Frey 2000):** no paths. For each horizon h and each side separately, past
  standardized outcomes z = X / σ_h(origin) are formed from hourly past origins whose windows ended before the refit,
  with X = terminal return R_h (for 5a) and X = MAE_h (for 5b, lower side only); σ_h = the board's calibrated σ at
  that past origin. Expanding window from the first origin with a defined σ_h.
  - threshold u = 90th percentile of the side's losses (fixed rule, from past data only);
  - declustering by runs: exceedances closer than h are one cluster, the cluster maximum is kept;
  - GPD (ξ, β) fitted by maximum likelihood on cluster maxima (numpy profile likelihood over ξ ∈ [−0.3, 1.0], no new
    library); the extremal index θ = clusters / exceedances enters the quantile: q_p = u + β/ξ·[(p/(θ·F̄(u)))^(−ξ) − 1];
  - if fewer than 30 cluster maxima are available, M3 has no forecast at that refit and those origins are counted
    as "undefined" (all models are then compared on the common defined origins);
  - reported per refit: number of exceedances, clusters, ξ̂ with a profile-likelihood 90% CI.
  The centre (10/90% quantiles) for M3 = empirical quantiles of past z, so 80% scores exist for M3 too.
  M3 has no path, so it gives no ±1σ touch probability; it is judged on 5a and on the MAE part of 5b.

## 5. Targets and scores (horizons: 4h guardrail; 24h, 72h, 120h decision)
For origin t, horizon h: R_h = log(C_{t+h}/C_{t−}) using 15m closes; MAE_h = min over the window of log(C_k/C_{t−}) (≤ 0),
close-path basis like the board (intrabar wicks not modelled; stated on the page).
- **5a terminal (primary):** interval score of the 98% band, IS98 = (q99 − q01) + 100·[(q01 − R)⁺ + (R − q99)⁺].
  Centre: IS80 with weight 10.
- **5b stop-loss risk:** (i) quantile (pinball) loss of the 1% quantile of MAE_h; (ii) touch probabilities of
  fixed stops at −1σ_h, −2σ_h, −3σ_h below the close (σ_h = board's calibrated σ at t), Brier score per level, and
  calibration (mean predicted − observed). (iii) ±1σ touch (either side): Brier and calibration.
- **5c calibration:** exceedance rate of q01 and q99 per side, 98% and 80% coverage, with moving-block bootstrap
  90% CIs.

## 6. Inference
- Paired score differences d_t = S_challenger,t − S_M0,t on common origins. Mean d tested with a **paired moving-block
  bootstrap** (resample blocks of consecutive origins, same blocks for both models), 5 000 resamples.
  Block length b = 2 × (h in origins) + 2 (4h: 4, 24h: 6, 72h: 14, 120h: 22). Sensitivity b × 2 reported; a "win"
  must hold under both.
- One-sided p for "challenger better" on IS98. **Holm over the 9 decision tests** (M1 primary, M2, M3 × 24h, 72h,
  120h). M1 sensitivity block lengths are not extra decision tests: they are a robustness condition (rule 4).
- Kupiec p is printed for continuity with article 17 only; it assumes independence and decides nothing.

## 7. Adoption rule (fixed now)
A challenger replaces M0 for the fan bands and the "Where price may end" chart at 24–120h only if ALL hold:
1. **Wins IS98** (Holm p < 0.05, under both bootstrap block lengths) at ≥ 2 of 24h, 72h, 120h.
2. **Centre not worse (non-inferiority):** at every decision horizon, the upper end of the 95% bootstrap CI of the
   relative IS80 change is < +2%.
3. **4h guardrail:** upper end of the 95% CI of the relative IS98 change at 4h is < +3%. A significant improvement at
   4h is not a reason to adopt.
4. **M1 only:** the win in rule 1 also holds (point estimate better, one-sided p < 0.10 unadjusted) at L = 1 and 5 days.
5. **Stop-loss risk not worse:** at every decision horizon, for the MAE 1% pinball loss and for each touch Brier
   score (−1σ, −2σ, −3σ; M0–M2 also ±1σ), the upper end of the 95% CI of the relative change is < +2%.
6. Calibration (5c): each side's q01/q99 exceedance CI contains 1% at ≥ 2 decision horizons.
7. Walk-forward test passes and the run status is "ok".
If more than one challenger passes, the lowest mean IS98 over 24–120h is adopted. If none passes, M0 stays and
the page keeps its long-horizon tail warning. Adoption, if any, is PROVISIONAL: the board marks it in the model notes,
and the comparison is repeated on forward data before it counts as final. The 2022 sub-sample result is reported
next to the decision; if it points the other way (challenger significantly worse on IS98 in 2022), the adoption is
withheld and the conflict is reported.
These conditions are fixed. If any of them turns out to be impossible to evaluate (e.g. too few defined origins), the
article stops and reports this; conditions are not loosened afterwards.

## 8. Stress section (descriptive, no adoption weight)
Windows in UTC, closed at the start day 00:00 and the end day 23:45; origins every hour inside the window; models fitted
only with data before the window start; outcomes may extend past the window end by up to 120h.
| Episode | start (UTC) | end (UTC) |
|---|---|---|
| May 2021 crash | 2021-05-12 | 2021-05-26 |
| Terra/LUNA | 2022-05-07 | 2022-05-20 |
| FTX | 2022-11-06 | 2022-11-15 |
| Yen carry unwind | 2024-08-01 | 2024-08-09 |
| October 2025 liquidation cascade | 2025-10-09 | 2025-10-17 |
Reported per model: q01/q99 exceedances, MAE 1% exceedances, and the worst realised R and MAE relative to the model's
1% quantile. May 2021 has under one year of history before it: models with undefined inputs are listed as undefined.

## 9. Runs, trials, checkpoints
- Trials (`research/trials.csv`), each with model version, all parameters, training rule, evaluation window,
  data hash, seed, paths, all metrics, pass/fail per rule, status (failed runs included):
  M1 L=3d (decision), M1 L=1d and M1 L=5d (sensitivity), M2, M3 → 5 trials.
- Checkpoints: per model × horizon × refit month to `research/article21/output/checkpoints/`; a restart skips
  finished pieces after checking the design hash and data hash stored with them. A changed design or data hash
  forces a fresh run.

## 10. Known limitations (stated before the result)
- Effective sample is small at 120h (~200 non-overlapping windows; ~2 lower-1% exceedances expected per side):
  power is low, and "keep M0" is the most likely outcome. It would mean "not enough evidence", not "M0 is right".
- The defect was found on the evaluation sample (section 2); the 2022 sub-sample and the provisional adoption only
  partly correct for this.
- Close-path basis: wicks below the 15m close are not modelled, so touch and MAE are understated for real stops.
- M3 relies on few clusters at long horizons; its ξ CIs are reported so its uncertainty is visible.

## 11. Out of scope
Gold and QQQ (separate article), direction, entries, any variant not listed here. A later variant is a new article
and adds to the trial count.
