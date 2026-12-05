# Research article 1 — design (declared 2026-12-04, before running the unfiltered trials)

**Question (SPEC Module 6):** does the higher-timeframe trend filter (D1 and H4 structure trend must agree with the
zone direction) raise the out-of-sample EV of the ICT FVG setup?

- **Hypothesis H1:** mean net R per trade with the filter > without it, out of sample. **H0:** difference ≤ 0.
- **Arms:** `trend_filter = True` (existing trials) vs `False` (new trials). Everything else identical.
- **Configurations (4 comparisons):** layer 0 and layer 4 × TP `first` and `fixed`; risk 2%, max open 1.
  Filtered trials already logged: T00005 (L0 first), T00013 (L0 fixed), T00053 (L4 first), T00061 (L4 fixed).
  TP `farthest` is excluded: Module 5 showed its mean is carried by 1–3 outlier trades (this exclusion is made
  after seeing Module 5 results and is disclosed here).
- **Out of sample:** entries from 2024-01-01 to the holdout cutoff (same split as Module 5). Full period and
  in-sample are reported too, but the decision uses out of sample only.
- **Statistic:** difference of mean net R (filtered − unfiltered). 95% CI and one-sided p-value from a
  moving-block bootstrap (block = 10 trades) resampling each arm separately, 10,000 draws, seed 0.
  Holm adjustment over the 4 comparisons. The two arms share many trades (filtered ≈ subset of unfiltered),
  so treating them as independent samples makes the CI wider than necessary: conservative.
- **Decision rule:** the filter "helps" only if the Holm-adjusted p < 0.05 out of sample. Otherwise: no evidence.
- **Trials added:** 4 (one per unfiltered configuration). They count for multiple testing like all others.
- **Reproducibility:** `python -m research.article1.run` recomputes the unfiltered trades in memory and checks they
  equal the logged trade files before writing the report.
