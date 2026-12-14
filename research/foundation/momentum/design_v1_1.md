# Foundation momentum — design v1.1 (re-run with the fixed loader + added measures)

Written 2026-12-09, **before any v1.1 statistic was computed**. Extends `design.md` (v1.0, trials T00306–T00309,
exploratory null check T00310); everything in v1.0 not named below is **unchanged**. Code:
`python -m research.foundation.momentum.run_v1_1` (imports the v1.0 functions; v1.0 code and outputs untouched).
Outputs: `research/foundation/momentum/output_v1_1/`.

## 0. What changed vs v1.0 and why

1. **Loader fixes only** (`research/foundation/series.py`, owned by the lead, not edited here):
   (a) quarterly roll on a holiday expiry (2008-03-21 Good Friday → Thursday) is now excluded;
   (b) a bar still open at download time is dropped; (c) NQ=F / ES=F returns not credible against the cash index
   (`reference_flags`: |r_fut − r_cash| > 3 % or an unchanged futures close while cash moved > 0.5 %) are NaN
   (NQ 6 sessions, ES 1, mostly 2000). BTC and the cash indices are unaffected by (a)–(c); they are re-run anyway so
   every v1.1 number comes from one run.
2. **Added measures** (§3). No horizon, formula, split, cost, block length, Holm family or decision rule changes.

## 1. Data classification (stated before computing)

| class | content | use here |
|---|---|---|
| (a) exploratory / contaminated | every pre-cutoff period of BTC, ^NDX, ^GSPC (T00299–T00310) and NQ=F / ES=F (≈ 0.99 correlated with cash) | all BTC / NQ / ES numbers are re-measurements of seen data |
| (b) declared validation segment of v1.0 | last 40 % of each series' rows (split date printed) | reused, therefore **not fresh OOS** |
| (c) contaminated holdout | ≥ 2025-12-03, opened 2026-12-07 | loaders cut it (`cut=True`); never used as clean OOS. XAUUSDT exists only here |
| (d) future forward data | none yet | — |

No threshold, horizon or rule is tuned on any segment. The only clean OOS for any conclusion below is (d).

## 2. Unchanged from v1.0
Horizons n ∈ {130, 65, 14, 2}, outcomes h ∈ {1, 5, 20}, ROC / EWMA-0.94 sigma / z formulas, skip-1 outcome, 90 %-valid
rule, 60/40 split, Spearman IC of z with moving-block bootstrap (L ∈ {20, 65, 130}, B 2000, seed 20261209, primary p =
max over L), Holm family I (36: BTC, NQ_FUT, ES_FUT) and R (48: references), costs (BTC 0.06 %/side + actual funding;
MNQ/MES commission + 1 tick; GOLD 0.06 %/side, funding NOT modelled), regimes (expanding vol terciles of sigma_t,
ROC_250 up/down, sub-periods 2000–07 / 2008–15 / 2016–25, BTC 2021–22 / 2023–25), decision rule of v1.0 §7.

## 3. Added measures (all descriptive, outside the Holm families; validation segment unless stated)

- **Directional accuracy.** hit = sign(ROC_n,t) == sign(y_h,t), rows with ROC = 0 or y = 0 dropped. Hit rate with a
  Wilson 95 % CI computed on N_eff = N / h (overlapping outcomes). Baselines: (i) **no-signal = share of up outcomes**
  (always predicting "up"); (ii) hit rate expected under independence, q·u + (1−q)(1−u) (q = share ROC > 0, u = share
  y > 0). Excess = hit − baseline (i).
- **Conditional means.** mean(y | ROC > 0) − mean(y | ROC < 0) in bp, moving-block bootstrap (L = 65, B 2000, seed
  20261209) 95 % percentile CI and two-sided p (same convention as the IC p); effect size d = difference / pooled SD
  of y within the two groups (Cohen-style).
- **Rolling origin (expanding, nothing refitted — there are no fitted parameters).** Burn-in = the first 5 calendar
  years of rows (from the first row's date + 5 years); every later calendar year (whole or partial) is one
  evaluation year; per year the Spearman IC of z vs y over the full pre-cutoff sample. Because of the overlap bias
  found in `null_check.py`, the per-year reference is the **mean IC of the same year under the shuffled-return null**
  (valid returns permuted, NaN positions kept, 200 draws, seed 20261211), not 0. Reported: share of years with
  IC > null mean, one-sided exact binomial p (H0: 0.5), and for comparison the share with IC > 0. BTC (2021-01 →
  2025-12) and XAUUSDT have no year after a 5-year burn-in: **not applicable**, stated, burn-in not shortened.
- **Sensitivity.** Validation IC of z (primary) vs raw ROC; skip-1 outcome (primary) vs no-skip outcome
  y'_h,t = sum r over rows t+1 … t+h.
- **Benchmarks (NET, same cost config and timing; outside Holm).** (i) no-signal always-long (v1.0); (ii) **classic
  TSMOM**: position sign(ROC_252,t) (long/short, 90 %-valid rule, NaN → flat), held over r_{t+2}. Discovery and
  validation NET Sharpe and annual mean.
- **Regimes** (full sample, descriptive): hit-rate excess and conditional-mean difference per vol tercile, up/down
  market and sub-period (definitions of v1.0 §6, all from information ≤ t).

## 4. Conclusion per asset (mapping declared now)

On the intended instrument (BTC, NQ_FUT, ES_FUT), from the v1.0 rule (validation IC > 0, Holm p < 0.05 in family I,
discovery IC > 0, L/S NET validation mean > 0, for at least one n and h):
- **VALIDATED** — the rule is met. (Still on reused, non-fresh data: class (a)/(b).)
- **INCONCLUSIVE** — the rule is not met, but some cell has validation IC > 0 with unadjusted p < 0.05 and discovery
  IC > 0 (evidence that does not survive multiple testing).
- **NOT VALIDATED** — otherwise.
- **BLOCKED** — GOLD: XAUUSDT has ~1 year, all in class (c); v1.0 fixed "NOT VALIDATED (sample insufficient)" in
  advance; v1.1 calls it BLOCKED by data. GC=F / GLD never transfer to XAUUSDT.
Added measures (§3) can qualify but never upgrade a conclusion. A significant negative IC is reported as reversal
evidence, not momentum.

## 5. Trials
One `log_trial` row per family (BTC, NQ, ES, GOLD), strategy `foundation_momentum`, version `1.1`, params
`rerun_of` = T00306 / T00307 / T00308 / T00309, `loader` = fixed series.py; failed runs logged as `failed` and re-run.
A smoke run on one asset without logging precedes the single logged run.
