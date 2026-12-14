# Foundation volatility audit — report (2026-12-09)

Design (declared before the run): `design.md`. Code: `run.py` (run once). Outputs: `output/metrics.json` (by year,
by regime, top |z| events, parameters), `output/summary.csv`, `output/forecasts_*.csv`, `output/params_*.csv`, log
`output_run.log`. Trials: **T00311 BTC, T00312 NQ, T00313 ES, T00314 GOLD** (`foundation_volatility` 1.0.0; costs not
applicable). Series: `research/foundation/series.py` **before** the roll-holiday fix D2 (`../REPORT.md` §4): two NQ/ES
roll returns of 2008-03-24 (≈ +2 %) were inside the expanding fits (in-sample, before the 2010 OOS start); not re-run.

A volatility forecast is a **risk estimate** (expected size of the next daily move). It is not a direction forecast
and not a maximum-loss limit: 2.576σ moves happen 1.7–3.8 % of days below, not 1 %.

## Results (out of sample, proxy = squared daily return, benchmark RW30 = 30-day rolling variance, Holm over 6 primary tests)

| asset (instrument) | OOS window, n | model | QLIKE gain vs RW30, Holm p | mean z² [95 % CI] | > 1.96σ / > 2.576σ (nominal 5 / 1 %) | status |
|---|---|---|---|---|---|---|
| BTC (BTCUSDT perp) | 2022-01-01 → 2025-12-02, 1,432 | EWMA 0.94 | +0.076, 0.003 | 1.156 [1.00, 1.32] | 7.5 / 3.8 % | **PARTIAL** |
| NQ futures (NQ=F), refit on futures | 2010-01-01 → 2025-12-02, 3,875 | GJR-N | +0.129, 4e-8 | 0.969 [0.91, 1.04] | 5.0 / 1.9 % | **VALIDATED (daily, see limits)** |
| NQ as the dashboard runs it (^NDX fit → futures returns) | same, 3,872 | GJR-N | +0.128, 1e-8 | 0.951 | 4.9 / 1.8 % | **VALIDATED (daily, see limits)** |
| ES futures (ES=F), refit on futures | 2010-01-01 → 2025-12-02, 3,875 | GJR-N | +0.186, 1e-7 | 0.988 [0.92, 1.07] | 4.8 / 1.9 % | **VALIDATED (daily, see limits)** |
| ES as the dashboard runs it (^GSPC fit → futures returns) | same, 3,872 | GJR-N | +0.184, 5e-8 | 0.984 | 4.6 / 1.7 % | **VALIDATED (daily, see limits)** |
| GOLD (XAUUSDT perp, session clock) | 2025-12 → 2026-12, 227 sessions, all after the holdout cutoff | EWMA 0.94 | +0.054, 0.020 | 1.14 [0.76, 1.45] | 5.7 [3.4, 9.6] / 2.6 [1.2, 5.6] % | **NOT VALIDATED** (n < 500 declared minimum) |

Challengers (8 tests, Holm, two-sided): none beats the dashboard model (BTC GJR-N p 1.0, BTC HAR-RV p 0.28, EGARCH-N
p 1.0 on NQ and ES). EWMA 0.94 is significantly worse than GJR on NQ (p 2e-5) and ES (p 3e-4).

## Why each status

- **BTC — PARTIAL.** Beats RW30, also on a 15m realised-variance proxy (p 0.008). But σ is too low: mean z² 1.156 is
  above the declared 1.10 limit; calm (LOW) regime mean z² 1.35 (n 591), exceedance of 1.96σ 9.1 %; every year
  2022–2025 has mean z² 1.13–1.23. For stop buffers EWMA 0.94 **understates** BTC risk.
- **NQ / ES — VALIDATED for daily risk sizing, with limits:** HIGH regime σ too high (mean z² 0.84 / 0.87, cautious
  side), LOW regime too low (1.07 / 1.09); 1 % tail breached 1.7–1.9 %; 2017 lost to RW30. The OOS period 2010–2025 is
  the period on which GJR was chosen using the cash index, so this checks that the choice carries over to futures; it
  is **not** independent confirmation. Cash-fitted vs futures-fitted forecasts are indistinguishable (DM p 0.86 NQ,
  0.60 ES). Daily close-to-close only: nothing here validates intraday σ for MNQ/MES entries or stops, and the futures
  series is Yahoo NQ=F/ES=F with known bad early rows (defect V1).
- **GOLD — NOT VALIDATED.** 227 sessions < 500. Calibration undetermined (wide CIs). No GARCH fitted on one year.
  EWMA 0.94 was chosen on GLD; on GLD and GC=F it also understates σ (mean z² 1.12–1.14). That is context only and
  validates nothing about XAUUSDT.

## Stability (OOS mean z² by regime, regimes from past information only)

| asset | LOW | NORMAL | HIGH |
|---|---|---|---|
| BTC EWMA | 1.35 (591) | 1.06 (718) | 0.79 (123) |
| NQ_FUT GJR | 1.07 (941) | 0.96 (2,266) | 0.84 (668) |
| ES_FUT GJR | 1.09 (1,023) | 0.97 (2,224) | 0.87 (628) |

All models under-react: too low after calm periods, too high after turbulent ones. Year tables and the largest |z|
events with dates are in `output/metrics.json` (`results.<asset>.<model>.by_year`, `top_abs_z`).

## Defects found during this audit

1. `series.futures_daily` (NQ=F): bad early Yahoo prices are not flagged: close 2530.0 repeats 2000-11-29/30 (futures
   0.0 % vs cash −3.8 %), 2000-12-11 +8.5 % vs cash +2.6 %; 119 days differ from cash by > 1 % (ES 32). Before the OOS
   window but inside every expanding GJR fit. **Open.**
2. `series.xauusdt_perp`: bar set depends on the raw file's modification time (shortcut, documented in code). **Open.**
3. `series.cash_index` ignored `cut`. **Fixed 2026-12-09** (now `_cut` like the others).
4. `lab/backtest/trials.py log_trial`: trial ID = row count + 1 without a file lock; parallel writers could collide.
   No collision happened (T00306–T00314 unique). **Open.**
5. Trap: loaders index by close time, `presession.gold_sessions` expects open time; `run.py` shifts by one day (tested).
6. In this run's `metrics.json`, criterion "A" is the string "True" (fixed in `run.py` after the run; no number changes).
