# Article 22 — Touch probabilities of the board's Monte Carlo: M1 block bootstrap vs M0 (design, declared 2026-12-15, NOT yet run)

Approved in principle by the owner on 2026-12-15 ("làm 2 việc đó đi tôi duyệt"; follow-up 1 of article 21). Written
before any code or result of this article exists.

## 1. Question
Article 21 (2023-02 → 2025-11, already seen) found, descriptively, that M1 (stationary block bootstrap of the board's
standardized residuals, mean block 3 days) fixes M0's over-statement of the ±1σ touch probability (M0 50–53% predicted
vs 40–42% observed; M1 40–42%). It carried no adoption weight because the declared score there was IS98.
**Does the improvement replicate on data where M1 vs M0 has never been compared?**
Second purpose, asked by the owner: measure the board's error against reality (M0 calibration) on that period.

## 2. Data
- BTCUSDT 15m last price, `load("BTCUSDT_last_15m", include_holdout=True)`, bars up to 2026-12-02 23:45 UTC only.
- **Test period: origins 07:00 and 13:00 UTC from 2025-12-03 to the last origin whose 120h window ends by
  2026-12-02 23:45 UTC** (~720 origins). This is the year opened on 2026-12-07 (`research/holdout.md`) and used by
  article 17 as "monitoring" (M0 only). It is **not clean out-of-sample**: M0's touch bias there is already known.
  M1 has never been run on it, and no setting of M1 is chosen here (L = 3 days, as declared in article 21).
- Data after 2026-12-02 23:45 UTC (the new holdout, holdout.md: "data after 2026-12-07") is not read: a test asserts
  the last bar.
- Training inputs (EWMA, seasonal tables, c_h calibration, 365-day residual pool) use only data before each origin,
  exactly as in article 21 (same functions: `research.article21.run`, `lab.live.state`).

## 3. Models (fixed)
M0 (board FHS, i.i.d. residual draws) and M1_L3 (stationary block bootstrap, mean 288 bars). Sensitivity: M1_L1 and
M1_L5 (robustness condition only, not decision tests). 2 000 paths per origin, seed 22.

## 4. Scores (horizons 24h, 72h, 120h decide; 4h reported)
Close-path basis (as the board). σ_h = the board's calibrated σ at the origin.
- **Primary: Brier score of the ±1σ touch** (either side touched within the horizon).
- Secondary: Brier of the −1σ, −2σ, −3σ stop touches; calibration (mean predicted − observed) of every touch.
- Guardrails: IS98 and IS80 of the terminal return, MAE 1% pinball loss.

## 5. Inference
Paired moving-block bootstrap of per-origin score differences (article 21 `paired_test`), 5 000 resamples, block
b = 2 × (h in origins) + 2, sensitivity 2b. One-sided p for "M1 better". **Holm over the 3 decision tests**
(±1σ Brier at 24h, 72h, 120h).

## 6. Adoption rule (fixed now)
M1_L3 replaces M0 **only for the touch probabilities** shown on the board (±kσ touch table and the trade plan's
stop-first / target-first probabilities); the fan bands stay M0. All must hold:
1. ±1σ Brier win (Holm p < 0.05 under both b and 2b) at ≥ 2 of 24h / 72h / 120h.
2. Stop touches not worse: for −1σ, −2σ, −3σ Brier at every decision horizon, upper end of the 95% CI of the relative
   change < +2%.
3. Tails not worse: IS98 relative change 95% CI upper end < +3% at every decision horizon.
4. Robust to block length: at each winning horizon, M1_L1 and M1_L5 also have mean ±1σ Brier below M0 (p < 0.10).
5. Run status "ok", last bar check passes.
If adopted, it is PROVISIONAL (marked in the board's model notes) and is checked again on the new holdout
(data after 2026-12-07) when ≥ 6 months exist. If not adopted, M0 stays and the page keeps its touch warning.
Conditions are not loosened afterwards. Power is limited (~70 non-overlapping 5-day windows): "not adopted" means
"not enough evidence", not "M1 is wrong".

## 7. Board error report (descriptive, no decision weight)
For M0 and M1_L3 on the test period: 80/98% coverage, 1% exceedances per side with block-bootstrap 90% CIs, ±1σ and
stop touch predicted vs observed, MAE 1% exceedance. Same table for the article 21 sample (from its checkpoints) next
to it, so stability across periods is visible.

## 8. Trials
4 trials (M1_L3 decision, M1_L1, M1_L5 sensitivity, M0 calibration record), all parameters, data hash, status.
