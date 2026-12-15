# Binance derivatives collector — health (2026-12-15 06:04 UTC)

Source: Binance USD-M public endpoints, collected by `lab/data/derivs_collector.py`. Counts are what is stored in `data/raw/binance_derivs/derivs.sqlite`; nothing is filled or interpolated.

## BTCUSDT
- Open interest 5m: 8688 bars, 2026-11-15 01:50 UTC → 2026-12-15 05:45 UTC; 8688/8688 = 100.00% of the 5m grid; 0 missing bars in 0 holes
- Funding: 7959 events, 2019-09-10 08:00 UTC → 2026-12-15 00:00 UTC; spacing between events (hours: count) {8.0: 7958}. Spacing is reported, not assumed: a spacing that is not one of the symbol's interval settings is a hole or an interval change.
- fundingInfo: 1 daily snapshots; BTCUSDT listed in 1 of them (not listed = exchange default settings)
  - from 2026-12-15: interval 8 h, cap 0.003, floor -0.003
- Liquidation snapshots: 159, 2026-12-15 01:56 UTC → 2026-12-15 06:03 UTC

## XAUUSDT
- Open interest 5m: 8677 bars, 2026-11-15 02:45 UTC → 2026-12-15 05:45 UTC; 8677/8677 = 100.00% of the 5m grid; 0 missing bars in 0 holes
- Funding: 2213 events, 2025-12-11 08:00 UTC → 2026-12-15 04:00 UTC; spacing between events (hours: count) {4.0: 2211, 8.0: 1}. Spacing is reported, not assumed: a spacing that is not one of the symbol's interval settings is a hole or an interval change.
- fundingInfo: 1 daily snapshots; XAUUSDT listed in 1 of them (not listed = exchange default settings)
  - from 2026-12-15: interval 4 h, cap 0.005, floor -0.005
- Liquidation snapshots: 50, 2026-12-15 01:54 UTC → 2026-12-15 06:03 UTC

## QQQUSDT
- Open interest 5m: 8677 bars, 2026-11-15 02:45 UTC → 2026-12-15 05:45 UTC; 8677/8677 = 100.00% of the 5m grid; 0 missing bars in 0 holes
- Funding: 782 events, 2026-04-03 08:00 UTC → 2026-12-15 00:00 UTC; spacing between events (hours: count) {0.0: 2, 1.0: 12, 4.0: 3, 8.0: 764}. Spacing is reported, not assumed: a spacing that is not one of the symbol's interval settings is a hole or an interval change.
- fundingInfo: 1 daily snapshots; QQQUSDT listed in 1 of them (not listed = exchange default settings)
  - from 2026-12-15: interval 8 h, cap 0.02, floor -0.02
- Liquidation snapshots: 0, – → –

## Liquidation stream (`!forceOrder@arr`, all symbols)
**Incomplete by design:** Binance sends at most one liquidation order per symbol per second (the latest) and drops the rest. These rows are a lower bound, NOT the number or volume of liquidations. Nothing is received while the computer sleeps, is off or offline.
- Stored snapshots: 3820 across 407 symbols; last received 2026-12-15 06:04 UTC
- Connected sessions: 7 since 2026-12-15 01:39 UTC; time not covered: 1.9 h (42.4%) in 2 holes > 1 min
  - 2026-12-15 01:41 UTC → 2026-12-15 01:46 UTC
  - 2026-12-15 04:00 UTC → 2026-12-15 05:47 UTC

## Last REST runs
- funding BTCUSDT: last `ok` at 2026-12-15 05:47 UTC
- funding QQQUSDT: last `ok` at 2026-12-15 05:47 UTC
- funding XAUUSDT: last `ok` at 2026-12-15 05:47 UTC
- funding_info : last `ok` at 2026-12-15 05:47 UTC
- oi_5m BTCUSDT: last `ok` at 2026-12-15 05:47 UTC
- oi_5m QQQUSDT: last `ok` at 2026-12-15 05:47 UTC
- oi_5m XAUUSDT: last `ok` at 2026-12-15 05:47 UTC
