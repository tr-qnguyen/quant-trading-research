# Article 19 — Other models for the board: HAR, HAR + DVOL, event-adjusted σ, empirical touch (design, declared 2026-12-14)

Question: can a different model give better σ or touch probabilities than the board's current models
(article 17: seasonal EWMA "B", FHS Monte Carlo)? This is a forecast comparison. No direction and no strategy are tested.

## Data
- BTCUSDT 15m last-price bars, `load("BTCUSDT_last_15m")` (2021-01-01 → 2025-12-02, before `holdout_start`).
  The holdout is not read.
- Deribit BTC DVOL (30-day implied volatility index), 1h candles from the public endpoint
  `public/get_volatility_index_data`. Raw pages go to `data/raw/deribit/dvol/<run>/`, processed to
  `data/processed/BTC_DVOL_1h.parquet`. A candle is stamped at its open; its close is used only from stamp + 1h.
- US releases: `research/calendar/us_macro_events.csv` (article 18). Release times: CPI and NFP 08:30 New York,
  FOMC 14:00 New York.

## Common sample
Hourly origins t (bar open times) from 2022-01-01 to the last origin whose 120h window ends by 2025-12-02, keeping
only origins where every model in a comparison and its calibration are defined. The first and last origins are
reported. Targets as in article 17: R = log return over the window, RV = sum of 15m r² in the window.

## Models
- **B (current):** seasonal EWMA, horizon variance v·Σp, calibrated with c_h (trailing 365 days, min 180 days).
- **C1 HAR:** log-HAR on de-seasonalised variance x = r²/p. Inputs at t are the means of x over the last 96, 672 and
  2 880 bars (1, 7, 30 days). Target: log(RV / Σp over the window). OLS is refitted on the first day of each month,
  using only origins whose windows ended before that day (expanding, min 180 days). Forecast:
  exp(fit) × mean(exp(residual)) (Duan smearing) × Σp. The same c_h calibration as B is applied.
- **C2 HAR + DVOL:** C1 plus log(DVOL²) at t as a fourth input. Same fit, smearing and calibration.
- **C3 event-adjusted B:** B plus extra variance for each US release inside the window:
  v·[(k₁ − 1)·p_release + (k_rest − 1)·Σ p of the next 15 bars in the window]. k₁ and k_rest are the variance ratios of the
  release bar and of the following 15 bars against the same UTC slot on quiet weekdays (article 18 definition). They are
  estimated per release type only from events finished before t, with a baseline from the 365 days before each event,
  and need at least 8 past events; otherwise there is no adjustment. Calibrated with c_h like B.
- **C4 empirical touch:** P(close path touches +σ_board) and P(touches −σ_board) within h, estimated as the frequency over
  hourly origins of the previous 365 days whose windows ended before t (min 180 days). σ_board = √(c_h·B). Compared with
  the FHS Monte Carlo touch the board shows: 1 000 paths, pool of 365 days of residuals, seed 19.
  Origins: 07:00 and 13:00 UTC.

## Tests (horizons 15m, 1h, 4h, 24h, 72h, 120h)
- C1 vs B, C2 vs C1, C3 vs B: QLIKE of the calibrated forecasts, one-sided Diebold–Mariano with Newey–West lags of
  h(hours) + 5, Holm over the 6 horizons within each comparison. The z² of each model is reported with a block-bootstrap CI.
  For C3, the test uses only windows containing at least one release. The all-window QLIKE is also reported.
- C4 vs MC: per-origin Brier loss (up + down), one-sided DM, Holm over the 6 horizons. Calibration gap is
  mean predicted − observed touch frequency, per side.

## Adoption rules (fixed now)
- **C1** replaces B for the σ shown at a horizon if Holm p < 0.05 and its z² is graded green or amber.
  If it is adopted at 4 or more horizons, it is used at all six horizons, so the table stays consistent.
- **C2** replaces C1 under the same rule against C1, provided C1 itself was adopted or C2 also passes the rule against B.
- **C3** is adopted if Holm p < 0.05 at 4 or more horizons on release windows and the all-window QLIKE is not worse:
  the one-sided test of B better than C3 must have p > 0.05 at every horizon.
- **C4** replaces the Monte Carlo touch figure at a horizon if Holm p < 0.05 and its calibration gap is within ±5 pp
  on both sides.
- No other variant is tried. Any later variant is a new article and adds to the trial count.

## Trials
One trial per comparison (C1, C2, C3, C4), period "evaluation", logged in `research/trials.csv`.
