# Research article 2 — design (declared 2026-12-04, before running the wide-stop trials)

**Question:** with no trend filter, does a wider stop (fewer costs per R) give a positive out-of-sample EV?
Motivation (from Module 5 and article 1, disclosed): costs are ≈ 0.2R per trade because stops are tight; layer 0
without the trend filter had a small, non-significant positive mean.

- **Wide stop (`stop_mode = wide`):** stop level = the farther of (nearest unswept M15 swing behind entry) and the
  zone's far edge (long: zone bottom, short: zone top); then the usual 0.2 × ATR buffer. If no unswept swing
  exists, the zone edge is used. Owner's request 2026-12-04 ("SL rộng hơn và bỏ lọc xu hướng thử").
- **Trend filter:** off. Everything else as the base rules (min R:R 2 after fees, Module 4 engine 0.2.0).
- **Configurations (4 new trials):** layer 0 and layer 4 × TP `first` and `fixed`; risk 2%, max open 1.
  Comparison arm (same configurations, swing stop, no filter): T00065, T00066, T00067, T00068.
- **Out of sample:** entries from 2024-01-01 to the holdout cutoff.
- **Primary test (does it make money?):** H0: OOS mean net R ≤ 0, one-sided, block bootstrap (block 10 trades,
  10,000 draws, seed 0); Holm over the 4 configurations. Positive only if Holm p < 0.05.
- **Secondary:** OOS difference wide − swing stop, same bootstrap, Holm over 4.
- **Multiple testing context:** these are trials 69–72; the full-period t-stat is also reported against the
  t ≈ 3 reference.
- **Reproducibility:** `python -m research.article2.run` recomputes the 4 trials from their logged parameters and
  checks they equal the saved trade logs before writing the report.
