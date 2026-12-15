# Known data issues — classification and impact (2026-12-15 11:27 UTC)

Report only: no data is changed, filled or interpolated. Script: `research/data_quality/known_issues.py`.

## 1. BTCUSDT mark price 15m: one missing bar

- Bar: 2023-11-10 03:45 UTC. In the raw Binance vision file: **no** → class: **source gap** (the exchange never published it), not a download error. Not fillable from another source.
- Last-price bar exists: O/H/L/C 36774.4/36818.0/36742.9/36754.9; neighbouring mark bars close 36792.7, 36723.1.
- Engine rule (lab/backtest/engine.py, documented since v0.2): a bar without mark data triggers stops and liquidation on the last price and is counted in `mark_missing_bars`. No value is invented.
- Trade logs with a counted mark-less bar: 47 trials, 63 trades; trades that **exited inside the gap bar: 0**. A trade that only held through the bar had its stop checked on last instead of mark for 15 minutes.
- Impact: stop simulation — at most one 15-minute bar per trade judged on last price; outcome changes only if the stop lay between the last-price and the (unknown) mark-price extremes of that bar. Liquidation simulation: same bar, same rule. Board and articles 17–23: not affected (they use last-price 15m bars only).

Trials are not all BTC: a trade can also count mark-less bars of ETH / SOL files. `held through the BTC gap` = entry at or before 2023-11-10 03:45 and exit after it.

| trial | trades | with a mark-less bar | held through the BTC gap | exit in gap bar |
|---|---|---|---|---|
| T00009 | 137 | 1 | 1 | 0 |
| T00010 | 322 | 3 | 3 | 0 |
| T00011 | 137 | 1 | 1 | 0 |
| T00012 | 322 | 3 | 3 | 0 |
| T00021 | 178 | 1 | 1 | 0 |
| T00022 | 368 | 3 | 3 | 0 |
| T00023 | 178 | 1 | 1 | 0 |
| T00024 | 368 | 3 | 3 | 0 |
| T00029 | 266 | 1 | 1 | 0 |
| T00030 | 385 | 1 | 1 | 0 |
| T00031 | 266 | 1 | 1 | 0 |
| T00032 | 385 | 1 | 1 | 0 |
| T00033 | 120 | 1 | 1 | 0 |
| T00034 | 270 | 3 | 3 | 0 |
| T00035 | 120 | 1 | 1 | 0 |
| T00036 | 263 | 2 | 2 | 0 |
| T00037 | 314 | 1 | 1 | 0 |
| T00038 | 421 | 1 | 1 | 0 |
| T00039 | 314 | 1 | 1 | 0 |
| T00040 | 421 | 1 | 1 | 0 |
| T00041 | 280 | 1 | 1 | 0 |
| T00042 | 389 | 1 | 1 | 0 |
| T00043 | 280 | 1 | 1 | 0 |
| T00044 | 389 | 1 | 1 | 0 |
| T00045 | 124 | 1 | 1 | 0 |
| T00046 | 274 | 3 | 3 | 0 |
| T00047 | 124 | 1 | 1 | 0 |
| T00048 | 267 | 2 | 2 | 0 |
| T00049 | 314 | 1 | 1 | 0 |
| T00050 | 421 | 1 | 1 | 0 |
| T00051 | 314 | 1 | 1 | 0 |
| T00052 | 421 | 1 | 1 | 0 |
| T00057 | 70 | 1 | 1 | 0 |
| T00058 | 105 | 2 | 2 | 0 |
| T00059 | 70 | 1 | 1 | 0 |
| T00060 | 105 | 2 | 2 | 0 |
| T00065 | 673 | 1 | 1 | 0 |
| T00066 | 894 | 1 | 1 | 0 |
| T00069 | 630 | 1 | 1 | 0 |
| T00070 | 863 | 1 | 1 | 0 |
| T00073 | 1023 | 1 | 1 | 0 |
| T00074 | 1313 | 1 | 1 | 0 |
| T00075 | 939 | 1 | 1 | 0 |
| T00076 | 1120 | 1 | 1 | 0 |
| T00077 | 1172 | 1 | 1 | 0 |
| T00103 | 74 | 1 | 1 | 0 |
| T00104 | 77 | 1 | 1 | 0 |

## 2. BTCUSDT funding mark_price empty before 2023-10-31

- Events without mark_price before 2023-10-31: 3099 (2021-01-01 → 2023-10-30). Class: **API limitation** (Binance returns an empty string for old events); funding **rate is complete**.
- Engine rule (owner-approved, SPEC §9): missing funding mark price → open of the mark 15m bar containing the funding time.
- Measured on the 3389 events that do have the true mark price: |fallback / true − 1| median 0.0000%, 99th pct 0.0073%, max 0.0240%. Funding cost error per event (rate × that) max 5.68e-08 of notional; summed over all 3389 events 9.20e-07.
- Impact: funding cost in backtests before 2023-10-31 — immaterial at this size (also measured per strategy in research/h1r/h1r_funding_precision_audit.md). Stop / liquidation simulation: not affected (they use mark klines, not the funding file).
- Separate: interval_hours is empty on 9 events (2026-12-01 → 2026-12-03), the newest ones not yet in fundingInfo history; the engine uses fundingTime spacing, not this column.

## 3. Stored history through the data gate

Freshness and source consistency are judged live by the board (it appends API bars to these files); here every other check runs on the stored file.

| dataset | rows | first | last | status | checks not HEALTHY |
|---|---|---|---|---|---|
| BTCUSDT_last_15m | 207648 | 2021-01-01 00:00 | 2026-12-03 23:45 | HEALTHY | – |
| BTCUSDT_mark_15m | 207647 | 2021-01-01 00:00 | 2026-12-03 23:45 | INVALID | missing_intervals: 1 missing 15min bars, first 2023-11-10 03:45:00+00:00 |
| XAUUSDT_last_15m | 35296 | 2025-12-11 08:00 | 2026-12-13 23:45 | HEALTHY | – |
| QQQUSDT_last_15m | 24138 | 2026-04-06 13:30 | 2026-12-13 23:45 | HEALTHY | – |

BTCUSDT_mark_15m is INVALID under the strict gate because of the single source gap of section 1. It is not fed to the board; the backtest engine may use it only through the documented per-bar rule (stop on last price for that bar, counted). The gate does not override that rule and does not fill the bar.

Gold long history (XAUUSD_duka_1h, Dukascopy spot, weekends closed) is a different instrument from the XAUUSDT perp; its report is research/data_quality/dukascopy_xau_qqq.md.
