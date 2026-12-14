# Foundation volatility — design v1.1 (re-run with the fixed loader + added measures)

Written 2026-12-09, **before any v1.1 statistic was computed**. Extends `design.md` (v1.0, trials T00311–T00314);
everything in v1.0 not named below is **unchanged**. Code: `python -m research.foundation.volatility.run_v1_1`
(calls the v1.0 functions; v1.0 code and outputs untouched). Outputs: `research/foundation/volatility/output_v1_1/`.

## 0. What changed vs v1.0 and why

1. **Loader fixes only** (`research/foundation/series.py`, lead-owned, not edited): holiday-expiry roll excluded
   (2008-03-21); unclosed last bar dropped; NQ=F / ES=F returns not credible against the cash index set NaN
   (`reference_flags`, NQ 6 sessions, ES 1, mostly 2000 — inside the expanding GJR / EGARCH fits). Models, refit
   scheme, proxies, OOS windows, families and decision rule are unchanged; all forecasts are recomputed.
2. **Added measures** (§3), all diagnostic: they never change the v1.0 status.

## 1. Data classification and segments

Classes: (a) exploratory / contaminated — every pre-cutoff period of BTC, ^NDX / ^GSPC (and NQ=F / ES=F via ≈ 0.99
correlation) was explored in T00299–T00310; article 15 selected GJR-N on ^NDX / ^GSPC 2010–2025. (b) the declared
validation (= v1.0 "OOS") window, reused, therefore not fresh. (c) contaminated holdout ≥ 2025-12-03 (opened
2026-12-07), cut by the loaders; XAUUSDT exists only there. (d) future forward data: none yet.

| instrument | IS (fit warm-up; scored part descriptive) | validation (v1.0 OOS, reused) | clean OOS |
|---|---|---|---|
| BTC | 2021-01-01 .. 2021-12-31 | 2022-01-01 .. 2025-12-02 | none (class d only) |
| NQ_FUT / ES_FUT / DEPLOYED / cash refs | 1999-01-01 .. 2009-12-31 (first GJR fit 2003-11) | 2010-01-01 .. 2025-12-02 (also the article-15 selection period on cash) | none |
| GOLD_FUT / GOLD_ETF (context) | 1999-01-01 .. 2012-12-31 | 2013-01-01 .. 2025-12-02 | none |
| GOLD_PERP | none | all complete sessions, **class (c)**, descriptive | none |

No threshold is tuned on any segment; nothing here is reported as clean OOS.

## 2. Unchanged
Models RW30 (benchmark), EWMA94, GJR-N, EGARCH-N (NQ/ES), HAR-RV (BTC, 15m RV); monthly expanding refits, min_days
750 / 365; proxy r²; QLIKE primary, MSE secondary; DM (NW 5 lags) one-sided vs RW30; **primary Holm family** (6:
dashboard model vs RW30 on BTC, NQ_FUT, ES_FUT, NQ_DEPLOYED, ES_DEPLOYED, GOLD_PERP); **secondary Holm family** (8,
two-sided); calibration (mean z², MZ, two-sided coverage + Kupiec), regimes (dashboard 730-day percentile), by year;
decision criteria N, A, C1, C2, S, T and statuses of v1.0.

## 3. Added measures (validation segment; IS segment also reported, descriptive)

z_t = r_t / sigma_t (sigma_t from information < t). Model distribution = Normal (all models here are -N).
- **VaR exceedance**, p ∈ {1 %, 5 %}, both tails reported; **lower tail (long position) is the declared one**:
  hit_t = z_t < −q_p (q = 2.3263, 1.6449). Kupiec unconditional coverage (LR_uc, χ²₁) and **Christoffersen
  independence** (first-order Markov LR_ind, χ²₁) and conditional coverage LR_cc = LR_uc + LR_ind (χ²₂).
- **Expected Shortfall.** Model ES in sigma units: ES_p = φ(q_p) / p. (i) Ratio R = mean(−z | hit) / ES_p (= realised
  mean loss beyond VaR over model ES, in sigma units); 95 % CI by i.i.d. bootstrap of the exceedances (B 5000, seed 0);
  R > 1 = losses beyond VaR larger than the model says. (ii) **Acerbi–Szekely Z2** = Σ z_t·hit_t / (T·p·ES_p) + 1;
  E = 0 under the model, negative = risk under-stated; one-sided p = share of 5 000 simulations under N(0,1) i.i.d.
  z with Z2_sim ≤ Z2_obs (seed 0).
- **VaR family (diagnostic, Holm declared):** the 6 primary (instrument, dashboard model) × {1 %, 5 %} ×
  {Kupiec, Christoffersen-ind}, lower tail, validation = 24 tests, Holm. Context rows unadjusted.
- **Calibration by regime:** per dashboard regime (LOW / NORMAL / HIGH, past-only): n, mean z², lower-tail VaR
  exceedance at 1 % and 5 % with Kupiec p.
- **Parameter stability** (from the refit parameter files): persistence = α + β + γ/2 (GJR), β (EGARCH); per refit
  year min / mean / max, overall range, implied half-life ln 0.5 / ln(persistence) at the mean.
- **DM with Holm**: the v1.0 primary and secondary families, recomputed (no new DM family).
- **Under-statement of extremes** (stated per instrument): lower-tail 1 % exceedance rate vs 1 % (Kupiec), ES ratio CI
  vs 1, Z2 p, and the 0.1 % / 99.9 % quantile of z vs ±3.09.

## 4. Conclusion mapping (declared now)
v1.0 status from the unchanged criteria → v1.1 label: VALIDATED → **VALIDATED** (on the reused validation segment; no
clean OOS exists); PARTIAL → **NOT VALIDATED** (PARTIAL, failing criteria named); NOT VALIDATED → **NOT
VALIDATED**; GOLD_PERP (n < 500 by construction, class c) → **BLOCKED**. Added diagnostics qualify, never upgrade.

## 5. Trials
One `log_trial` row per family (BTC, NQ, ES, GOLD), strategy `foundation_volatility`, version `1.1.0`, params
`rerun_of` T00311 / T00312 / T00313 / T00314, loader = fixed series.py; failed runs logged `failed` and re-run. A
smoke run on one asset (v1.0 forecast files, no logging) precedes the single logged run.
