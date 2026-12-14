# Article 18 — Board models on QQQUSDT and XAUUSDT, US event volatility, cross-asset context (declared 2026-12-14, before any number was computed)

Purpose: decide whether the Market State Board models (article 17, unchanged) describe QQQUSDT and XAUUSDT within the
article 17 tolerances, and measure how much BTC moves around scheduled US releases. Not a strategy test; no direction.

## Data
- QQQUSDT (listed 2026-04-06) and XAUUSDT (listed 2025-12-11): Binance USD-M 15m last price, fetched 2026-12-14 from
  /fapi/v1/klines, raw pages in `data/raw/binance_api/article18_20261214/`, processed `{SYM}_last_15m`. Quality: 0 missing,
  0 duplicate, 0 invalid OHLC bars (XAUUSDT: 25 zero-volume bars kept).
- Both listed after `holdout_start` (2025-12-03): their whole history is post-cutoff and is read with
  `include_holdout=True`. They are exploratory, like QQQUSDT in phase 3: the results describe, they do not license a
  strategy. No model choice, tolerance or threshold below is changed after seeing them.
- BTCUSDT event study: evaluation sample of article 17 only (2022-01-01 → 2025-12-02).
- Event dates: `research/calendar/us_macro_events.csv` (official Fed / BLS pages, see SOURCES.md). Release time:
  CPI and NFP 08:30 New York, FOMC statement 14:00 New York, converted to UTC with the New York daylight-saving rules.

## Models (identical to article 17 except the history requirements, which the short listings force)
- Seasonal profile: same 672-slot table, monthly refit, estimated on all bars before the month start up to 365 days,
  first table once **90 days** of history exist (article 17: a full 365).
- Calibration factor c_h: same definition, defined once **60 days** of completed windows exist (article 17: 180).
- FHS residual pool: residuals of the up to 365 days before the origin, at least **60 days** (article 17: 250).
- Model A (daily EWMA 0.94 × h/24) and model B unchanged. Horizons {15m, 1h, 4h, 24h, 72h, 120h}.

## Tests (per symbol; same statistics and tolerances as article 17)
- Volatility: QLIKE A vs B, Diebold–Mariano B better than A, Newey–West lags = h hours + 5, Holm over the 6 horizons;
  mean z² of the board σ (B calibrated) with block-bootstrap CI. Origins: every full hour from the first hour at which
  B and every c_h exist to the last complete window.
- Monte Carlo: origins 07:00 and 13:00 UTC, 1 000 paths, seed 17; coverage 80/90/98 %, Kupiec 1 %, touch ±1σ.
- Grades: article 17 tolerances (green / amber / red). A horizon with fewer than 30 non-overlapping windows is reported
  as **insufficient data**, whatever its grade.
- Momentum frequencies: not tested (histories of 8 and 12 months give too few independent states).

## US event volatility (BTCUSDT, descriptive with CIs)
- For each event type E ∈ {CPI, NFP, FOMC}: the 15m bar that starts at the release time, and the 4h window (16 bars)
  starting there. Ratio = mean r² (resp. RV_4h) on event days / mean on weekdays without any of the three events at the
  same UTC slot, same sample. 95 % CI by bootstrap over event days (2 000 resamples, seed 18).
- The board shows these ratios as "what usually happens"; the volatility model is not changed by them.

## Cross-asset context (board, descriptive)
- Daily UTC log returns of BTCUSDT, QQQUSDT, XAUUSDT from 15m closes; correlation and BTC beta over the last 30 and 90
  days, at the time the board runs. No test, no trial (it is a description of the past window).

## Trials (rule 6)
Per symbol: volatility (6 tests) and Monte Carlo (6 horizons), one row each, period `post_cutoff_exploratory`; one row
for the BTC event study.

## What the report may say
Which horizons are within tolerance for each symbol, where data is insufficient, and the event ratios with CIs. Not: any
holding period, direction or tradable signal.
