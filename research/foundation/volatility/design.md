# Foundation: volatility forecast validation per asset (design, declared before any result)

Declared 2026-12-09, before `run.py` was written or run. Code: `research/foundation/volatility/run.py`;
outputs: `research/foundation/volatility/output/`; report: `report.md`.

## What is being validated and why

The dashboard (`lab/live/presession.py`, `VOL_MODEL`; owner decision `research/article15/model_decision.json`)
shows a one-day-ahead volatility forecast sigma per asset, used for **position sizing** and the **stop buffer**
(SPEC section 11, tier 1b and tier 3). A volatility forecast is a **risk estimate** (expected size of the next
move), **not a direction forecast** and **not a maximum-loss limit**: moves of several sigma happen and are
reported below as tail exceedances.

The question is whether each dashboard model is validated on the **instrument that is traded**:

| Asset | Dashboard model | Chosen on (article 15) | Intended instrument (series.py loader) |
|---|---|---|---|
| BTC | EWMA lambda 0.94, calendar UTC days | BTCUSDT perp (same) | `BTC` |
| NQ | GJR-GARCH(1,1)-Normal, monthly refit, expanding | ^NDX cash index | `NQ_FUT` |
| ES | GJR-GARCH(1,1)-Normal, monthly refit, expanding | ^GSPC cash index | `ES_FUT` |
| GOLD | EWMA lambda 0.94, session clock (Sat+Sun folded into Monday) | GLD ETF | `GOLD_PERP` (XAUUSDT) |

A result on ^NDX, ^GSPC or GLD does not transfer to NQ futures, ES futures or XAUUSDT; each is tested here on
the intended series. Prior conclusions (article 15, vol_review_20261209) are not reused, only their functions.

Known before this design (disclosure): article 15 cash-index results (GJR-N beats RW30 and EWMA94 on ^NDX/^GSPC
2010-2025; all models under-forecast the 1 % tail; GOLD chosen on GLD). The thresholds below were set with that
knowledge; the futures, BTC 2022+ and XAUUSDT results of this run were not seen.

## Data (only `research/foundation/series.py` LOADERS, default `cut=True`)

- Holdout: data on or after 2025-12-03 is cut by the loaders (BTC, futures, cash, GLD). That period was opened
  on 2026-12-07 and is not used here. **XAUUSDT exists only after the cutoff** (listed 2025-12-11): every
  XAUUSDT number is on post-cutoff data, labelled as such.
- BTC 2020 is reserved for article 16 E1b: the `BTC` loader starts 2021-01-02 (UTC day 2021-01-01); the
  15m realised-variance proxy is cut to UTC days 2021-01-01 .. 2025-12-02. `data/processed/h1r_pre2021` is not read.
- Returns: `ret` from the loader (log close-to-close). NaN returns (futures roll sessions, gaps, first row) are
  **dropped** before modelling: models run on the clock of valid returns, so the forecast for the first valid
  return after a dropped day uses returns up to the last valid one (no fill, no look-ahead).
- Date label of an observation: BTC = UTC day of the bar (close_time - 1 day); futures / cash = New York date of
  the close; XAUUSDT = session date (Monday for Sat+Sun+Mon).
- Data hash: SHA-256 of the returns used (index + values) per instrument, logged in `trials.csv`.

## Models and estimation scheme

All forecasts for day t use returns up to day t-1 only (unit-tested).

| Model | Definition | Fit |
|---|---|---|
| RW30 (benchmark) | mean of the last 30 squared returns (`vol.rw_forecast`) | none |
| EWMA94 | `vol.ewma_forecast(r, 0.94)`, start = mean of first 30 r^2 | none (lambda fixed, RiskMetrics) |
| GJR-N | `vol.garch_family_forecast(asym=True, dist="normal")`, estimator grid+pattern-v2 | expanding window, refit at the first observation of each month on all earlier returns; first fit after `min_days` returns (750 for NQ/ES, 365 for BTC) |
| EGARCH-N | `vol.egarch_forecast` (NQ/ES challenger) | same scheme, min_days 750 |
| HAR-RV | `vol.har_forecast(RV15m, 365)` (BTC challenger) | expanding OLS, monthly refit |

Per instrument:
- **BTC**: EWMA94 (dashboard), RW30, GJR-N and HAR-RV (challengers). Warm-up 2021-01-01 .. 2021-12-31
  (365 returns); OOS 2022-01-01 .. 2025-12-02 (about 1 432 days).
- **NQ_FUT / ES_FUT**: GJR-N refitted on the futures returns themselves (the dashboard model specification on the
  intended instrument), EWMA94, RW30, EGARCH-N (challenger). First GJR fit after 750 valid returns (2003-11);
  OOS 2010-01-01 .. 2025-12-02 (about 3 875 valid returns). 2003-11 .. 2009 appears only in the by-year table.
- **NQ / ES deployed** (`DEPLOYED`): what the dashboard actually does: GJR-N fitted on the cash index
  (`NQ_CASH` / `ES_CASH`, from 1999, min_days 750), its forecast for New York date d (made at the cash close of the
  previous NYSE day, 16:00 NY) scored against the futures return of session d (17:00 NY d-1 to 17:00 NY d). The
  forecast is known one hour before that futures return starts. Same OOS window; dates are inner-joined.
  The futures OOS period 2010-2025 is the same calendar period on which GJR-N was **selected** on the cash index:
  the futures check tests instrument transfer, it is **not** an independent out-of-sample period.
- **GOLD_PERP**: session clock exactly as `presession.gold_sessions` (applied to an open-time index:
  close_time - 1 day): session variance v_s = sum of daily r^2 in the session; EWMA94 = `vol.ewma_variance(v_s, 0.94)`
  (dashboard), RW30 = mean of the last 30 v_s. Observation = session return R_s = sum of daily log returns (the
  Friday-close to Monday-close move for Mondays). Only complete sessions are scored (Monday = 3 days, else 1).
  OOS = every complete session after the 30-session warm-up (about 225 sessions). **No GARCH is fitted on
  XAUUSDT** (one year of data; GARCH fits on 1 year are unstable, and claiming them would be unfounded).
- **Context only** (not intended instruments, no status): NQ_CASH and ES_CASH (GJR-N, EWMA94, RW30, OOS
  2010-01-01 .. 2025-12-02), GOLD_FUT (GC=F, roll not modelled by the loader: roll jumps are in the returns) and
  GOLD_ETF (GLD) with EWMA94 and RW30, OOS 2013-01-01 .. 2025-12-02.

## Loss functions and realised proxy

- Realised proxy: **r_t^2** (squared daily / session return) for every instrument. It is what sizing and stop
  buffers face. BTC secondary proxy: RV15m = sum of squared 15m log returns of the UTC day
  (`vol.realized_variance`, BTCUSDT_last_15m, min 90 bars, else NaN) -- reported, not used for the status.
- **QLIKE (primary)**: L = x/h + ln h (QLIKE up to a model-free constant; robust to proxy noise for ranking,
  Patton 2011). Reported also as QLIKE = q - ln q - 1, q = x/h, on days x > 0.
- **MSE (secondary)**: (x - h)^2, reported with its own DM test, not used for the status.

## Tests

- **Diebold-Mariano** on the QLIKE differential d = L_RW30 - L_model, Newey-West (Bartlett) variance, 5 lags
  (`vol.diebold_mariano`), one-sided H0: model not better than RW30.
- **Primary family (Holm, 6 tests)**: dashboard model vs RW30 on BTC, NQ_FUT, ES_FUT, NQ DEPLOYED, ES DEPLOYED,
  GOLD_PERP.
- **Secondary family (Holm, 8 tests, two-sided, descriptive)**: vs the dashboard model -- BTC: GJR-N, HAR-RV;
  NQ_FUT: EGARCH-N, EWMA94; ES_FUT: EGARCH-N, EWMA94; NQ and ES: DEPLOYED (cash-fitted) vs GJR-N fitted on futures.
  The secondary family never changes the dashboard model here (that would be selection on this run).
- Context rows: DM p-values unadjusted, labelled descriptive.

## Calibration (on the OOS window, z_t = r_t / sigma_t)

- Mean of z^2 (= mean r^2 / sigma^2) with a 95 % moving-block bootstrap CI (block 10, 5 000 draws, seed 0).
- Mincer-Zarnowitz: r^2 = a + b h + e, OLS, Newey-West (5 lags) SE of b; report a, b, R^2 and the t-test of b = 1.
- Coverage: share of |z| > 1.645 / 1.96 / 2.576 / 3.291 (nominal 10 / 5 / 1 / 0.1 %) with Kupiec POF p-values
  (`research.article15.run.kupiec`) and Wilson 95 % intervals.
- Standardised-residual quantiles of z at 0.1, 1, 5, 25, 50, 75, 95, 99, 99.9 % vs N(0,1), and excess kurtosis.

## Tails

Exceedances at 1 % and 0.1 % (above), and the 10 largest |z| events with date, return, sigma and z. The normal
quantiles are not a loss bound; tails are a stated limitation.

## Stability (only past information)

- By calendar year: QLIKE gain vs RW30, mean z^2, 5 % exceedance rate.
- By volatility regime as the dashboard defines it: percentile of sigma_t among the previous 730 forecasts
  (sigma_t itself excluded; at least 250 earlier forecasts, else UNDEFINED); LOW < 20, NORMAL 20-80, HIGH > 80.
  Per regime: n, mean z^2, 5 % exceedance rate, QLIKE gain vs RW30.

## Decision rule (declared now; for the dashboard model on each intended instrument and for DEPLOYED)

Criteria, all on the OOS window:
- **N**: at least 500 scored observations.
- **A (accuracy)**: QLIKE gain vs RW30 > 0 and Holm-adjusted DM p < 0.05 in the primary family.
- **C1 (level)**: mean z^2 in [0.90, 1.10] (sigma biased by at most about 5 %).
- **C2 (coverage)**: exceedance rate at 1.645 and at 1.96 sigma within +/- 25 % of nominal (7.5-12.5 %, 3.75-6.25 %).
- **S (stability)**: QLIKE gain vs RW30 > 0 in at least 60 % of calendar years with >= 100 observations, and
  mean z^2 in [0.80, 1.25] in each defined regime with >= 50 observations.
- **T (tail)**: exceedance rate at 2.576 sigma at most 2x nominal (<= 2 %).

Status:
- **VALIDATED**: N, A, C1, C2, S and T all pass.
- **PARTIAL**: N passes and (A passes or C1 and C2 both pass), but not every criterion; the failing ones are named.
- **NOT VALIDATED**: N fails, or A fails and calibration (C1 or C2) fails, or the model is significantly worse
  than RW30 (two-sided DM p < 0.05 with negative gain).

GOLD_PERP has about 225 scored sessions: N fails by construction, so it is **NOT VALIDATED** whatever the
metrics; its numbers are reported with confidence intervals as descriptive evidence only.

## Trials

One `research/trials.csv` row per instrument family (BTC, NQ, ES, GOLD) via `lab.backtest.trials.log_trial`,
strategy `foundation_volatility`, all parameters, data range, data hash. Costs: not applicable (forecast
evaluation, no trading). Failed runs are logged with status `failed`.
