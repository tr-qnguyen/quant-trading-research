# QQQ Dukascopy hourly (QQQ_duka_1h) — data quality (2026-12-15 10:06 UTC)

**Verdict: VERIFIED for hourly and daily research, with 6 partial sessions flagged (section 3): a task that needs every session hour or every daily close must exclude them, not fill them.** Report only; nothing filled or removed. Script: `research/data_quality/qqq_duka_check.py`.
Instrument: Dukascopy CFD quotes on the QQQ ETF (BID bars + ASK close), not the Binance QQQUSDT perp.

## 1. Files (BID and ASK, one per month)

- Expected 238 files (2017-01 → 2026-11, 2 sides); ok (on disk, SHA-256 matches manifest, one record per hour): **238**; not ok: **0**.

## 2. Structure

- 17353 bars, 2017-01-01 00:00:00+00:00 → 2026-11-30 20:00:00+00:00; UTC index: True; off the hour grid: 0; duplicates: 0; increasing: True.
- OHLC: NaN 0, non-positive 0, inconsistent 0.
- ASK close missing on 0 bars (left NaN); ASK < BID on 0 bars.
- Provider-filled hours dropped at load (flat, zero volume, unchanged close): see dukascopy_xau_qqq.md notes.

## 3. Sessions (reference: Yahoo QQQ daily sessions)

- Session days covered: 2475 (2017-01-26 → 2026-11-30): complete 2469, partial 6, missing 0.
- Bars: in session 17253; outside 09:00–15:00 NY on a session day 99; on a non-session day (weekend / holiday) 1. These are CFD quotes outside the cash session: kept in the file, excluded by daily_from_hourly.
- Expected session hours absent on partial days: 9
  - 2018-09-04 13:00 UTC (09:00 NY)
  - 2019-03-11 13:00 UTC (09:00 NY)
  - 2019-03-11 14:00 UTC (10:00 NY)
  - 2019-03-11 15:00 UTC (11:00 NY)
  - 2019-09-18 13:00 UTC (09:00 NY)
  - 2022-10-18 13:00 UTC (09:00 NY)
  - 2022-10-18 14:00 UTC (10:00 NY)
  - 2023-11-24 17:00 UTC (12:00 NY)
  - 2026-03-04 14:00 UTC (09:00 NY)
- Missing session days: none

| year | complete | partial | missing_day |
|---|---|---|---|
| 2017 | 235 | 0 | 0 |
| 2018 | 250 | 1 | 0 |
| 2019 | 250 | 2 | 0 |
| 2020 | 253 | 0 | 0 |
| 2021 | 252 | 0 | 0 |
| 2022 | 250 | 1 | 0 |
| 2023 | 249 | 1 | 0 |
| 2024 | 252 | 0 | 0 |
| 2025 | 250 | 0 | 0 |
| 2026 | 228 | 1 | 0 |

## 4. Impact of the missing hours on volatility inputs

- Missing last hour (no daily close, next daily return spans 2 sessions): 1
- Missing opening hour (daily open/high/low may miss the opening range; close-to-close unaffected): 5
- Missing middle hour (one 2-hour return; realised variance unbiased in expectation): 3
- Share of session hours missing: 9 of 17262 (0.052%). Effect on volatility estimates: negligible at this size; any study must still drop or flag these days rather than fill them.

## 5. BID/ASK spread (close, basis points of BID)

Missing ASK months leave spread unknown there (NaN, not filled from BID or Yahoo). Spread matters only for cost modelling on this CFD, not for BID-based volatility.

| year | bars with ASK | median bp | 99th pct bp | max bp |
|---|---|---|---|---|
| 2017 | 1735 | 0.98 | 2.62 | 4.78 |
| 2018 | 1747 | 1.98 | 3.59 | 7.28 |
| 2019 | 1755 | 1.84 | 3.03 | 9.19 |
| 2020 | 1765 | 0.92 | 3.63 | 13.30 |
| 2021 | 1761 | 0.70 | 1.55 | 11.40 |
| 2022 | 1752 | 0.95 | 2.43 | 16.93 |
| 2023 | 1743 | 0.69 | 2.55 | 8.31 |
| 2024 | 1755 | 0.64 | 3.48 | 6.67 |
| 2025 | 1741 | 0.66 | 4.68 | 12.40 |
| 2026 | 1599 | 0.64 | 4.40 | 7.11 |

Return and level agreement with Yahoo QQQ: research/data_quality/dukascopy_xau_qqq.md (written by the export).
