# Article 18 — Board models on QQQUSDT and XAUUSDT, BTC around US releases (report, 2026-12-14)

Design declared first: `research/article18/design.md`. Code: `research/article18/run.py`; models in `lab/live/state.py`,
unchanged except that the minimum history is now a parameter. Output: `research/article18/output/*.json`.
Trials: **T00346–T00347** (XAUUSDT), **T00348–T00349** (QQQUSDT), **T00350** (BTC events).

Both perps were listed after `holdout_start`. Their whole history is post-cutoff and was read with `include_holdout=True`.
These results are **exploratory**: they describe how the models fit and license no strategy.

## 1. XAUUSDT (gold perp)
Data: 15m bars 2025-12-11 → 2026-12-13. Profile from 2026-04-01. Evaluation origins 2026-06-30 → 2026-12-13, about 4 000
hourly origins and 324 Monte Carlo origins.

| h | QLIKE A / B | Holm p (B better) | z² board σ [95% CI] | MC 80 / 90 / 98 % | Kupiec p | touch sim / real |
|---|---|---|---|---|---|---|
| 15m | 2.472 / 2.070 | <0.001 | 0.99 [0.80, 1.25] | 75.0 / 89.5 / 97.8 | 0.68 | 20 / 24 |
| 1h | 1.474 / 0.929 | <0.001 | 1.04 [0.89, 1.20] | 76.5 / 88.0 / 97.2 | 0.89 | 31 / 33 |
| 4h | 1.073 / 0.584 | <0.001 | 1.12 [0.94, 1.33] | 85.2 / 90.7 / 97.2 | 0.07 | 42 / 33 |
| 24h | 0.608 / 0.339 | <0.001 | 1.13 [0.86, 1.41] | 83.3 / 90.4 / 96.6 | 0.07 | 51 / 43 |
| 72h | 0.166 / 0.085 | <0.001 | 1.18 [0.82, 1.65] | 78.4 / 86.7 / 96.6 | 0.36 | 55 / 53 |
| 120h | 0.080 / 0.047 | 0.004 | 1.30 [0.85, 1.94] | 75.3 / 86.1 / 95.7 | 0.36 | 57 / 55 |

- The seasonal model wins at every horizon by a large margin. Gold has a strong session shape: New York 39%, Asia 30%,
  London 23% and the late hours only 8% of weekday variance. The weekend is almost flat, because the underlying
  market is closed.
- σ is **right at 15m–1h**. At 4h–72h it is slightly small, with z² 1.12–1.18 (amber; σ about 6–9% too small, every CI
  includes 1). At 120h it is too small (1.30, red).
- The 90% band is right up to 24h; at 72–120h coverage is 86–87%. Touch probabilities are close to reality from 72h on,
  unlike BTC.
- **Use:** 15m–24h for sizing. For multi-day gold trades, widen the board σ by about 10–15%.

## 2. QQQUSDT (Nasdaq-100 perp)
Data: 15m bars 2026-04-06 → 2026-12-13. Profile from 2026-08-01. Evaluation only 2026-10-30 → 2026-12-13: **6 weeks**,
about 1 070 hourly origins and 80 Monte Carlo origins.

| h | Holm p (B better) | z² board σ [CI] | MC 90 % | touch sim / real | note |
|---|---|---|---|---|---|
| 15m | 0.37 | 1.29 [0.96, 1.69] | 88.8 | 26 / 25 | |
| 1h | <0.001 | 1.15 [0.87, 1.47] | 93.8 | 38 / 28 | |
| 4h | <0.001 | 1.12 [0.78, 1.57] | 86.2 | 53 / 48 | |
| 24h | 0.006 | 0.96 [0.56, 1.62] | 91.2 | 63 / 51 | |
| 72h | 0.76 | 0.89 [0.34, 1.38] | 83.8 | 67 / 59 | too little data |
| 120h | 0.89 | 0.63 [0.28, 1.01] | 88.8 | 69 / 61 | too little data |

- New York hours carry **58%** of weekday variance, the strongest session effect of the three assets. The seasonal model
  wins at 1h–24h.
- The CIs are very wide (z² from 0.56 to 1.62 at 24h). Six weeks cannot confirm or reject the model.
- **Use:** descriptive only. The confidence column on the board reads Medium/Low for most horizons and "Too little data"
  at 72–120h. The numbers become testable around mid-2027.

## 3. BTC around US releases (2022-01 → 2025-12, evaluation sample)
σ multiple of BTC moves vs the same UTC time on quiet weekdays (square root of the variance ratio), with 95% bootstrap CI:

| Release | Events | First 15 minutes | Next 4 hours |
|---|---|---|---|
| CPI (08:30 NY) | 45 | **4.8×** [3.4, 6.1] | **1.7×** [1.4, 2.1] |
| FOMC (14:00 NY) | 31 | **4.0×** [1.9, 5.9] | **2.0×** [1.5, 2.5] |
| NFP (08:30 NY) | 45 | **2.0×** [1.5, 2.5] | **1.2×** [1.1, 1.4] |

- The board's σ does not include scheduled releases. Before CPI or FOMC, the 4h σ on the page is about **half** the
  realistic size, and a stop sized by it is twice as likely to be hit by noise. The board now warns 24h ahead with these
  multiples.
- These ratios measure size, not direction.

## 4. Cross-asset (board, descriptive)
Correlations of daily returns over 30 and 90 days, and the BTC beta on QQQ, are recomputed each time the board runs. On
2026-12-14: BTC–QQQ +0.46 / +0.51, BTC–Gold +0.17 / +0.25, QQQ–Gold +0.66 / +0.44, BTC beta on QQQ 1.04 (30d) / 0.97 (90d).
No test was run; these describe the past window.

## 5. Limits
- Short histories mean wide CIs. A slight misfit at 4h–72h for gold and every QQQ number could be noise or real.
- The longer minimum-history settings (90 / 60 / 60 days) were chosen because of the listing dates, before results. They
  are not tuned.
- 2022–2025 CPI/NFP dates come from BLS archive file names (see `research/calendar/SOURCES.md`).
