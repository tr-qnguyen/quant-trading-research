# Article 20 — Monte Carlo paths scaled to the HAR + DVOL σ (report, 2026-12-15)

Design declared first: `research/article20/design.md`. Code: `research/article20/run.py`. Trial **T00355**.
Origins 07:00 and 13:00 UTC, 2023-02-02 → 2025-11-27 (2 060), BTCUSDT 15m before `holdout_start`. 1 000 paths each.
The median ratio ρ = C2/B of the 24h variances was 0.95.

| h | interval score B / H (×100) | Holm p (H better) | 90% coverage B / H | Kupiec p B / H |
|---|---|---|---|---|
| 15m | 3.40 / 3.22 | 0.004 | 89.0 / 88.9 | 0.76 / 0.56 |
| 1h | 7.40 / 7.02 | 0.003 | 89.6 / 89.6 | 0.89 / 0.72 |
| 4h | 15.45 / 15.00 | 0.26 | 91.1 / 91.0 | 0.08 / 0.03 |
| 24h | 38.99 / 38.13 | 0.26 | 91.2 / 90.8 | 0.18 / 0.08 |
| 72h | 68.08 / 68.57 | 1.00 | 90.6 / 90.2 | 0.08 / 0.007 |
| 120h | 89.17 / 90.77 | 1.00 | 89.9 / 89.1 | 0.18 / 0.007 |

The scaled paths won only at 15m and 1h; the rule needed 4 horizons. They also made the 1% lower tail worse at 72h–120h
(Kupiec red). **Not adopted.** The fan keeps the seasonal-EWMA paths, and the page states that the bands and the σ table
come from different models. The two agree at 15m–24h in this sample: coverage was close to nominal for both.
