# Binance derivatives collector — health (2026-12-15 01:58 UTC)

Source: Binance USD-M public endpoints, collected by `lab/data/derivs_collector.py`. Counts are what is stored in `data/raw/binance_derivs/derivs.sqlite`; nothing is filled or interpolated.

## BTCUSDT
- Open interest 5m: 8639 bars, 2026-11-15 01:50 UTC → 2026-12-15 01:40 UTC; 8639/8639 = 100.00% of the 5m grid; 0 missing bars in 0 holes
- Funding: 7959 events, 2019-09-10 08:00 UTC → 2026-12-15 00:00 UTC; spacing between events (hours: count) {8.0: 7958}. Spacing is reported, not assumed: a spacing that is not one of the symbol's interval settings is a hole or an interval change.
- fundingInfo: 1 daily snapshots; BTCUSDT listed in 1 of them (not listed = exchange default settings)
  - from 2026-12-15: interval 8 h, cap 0.003, floor -0.003
- Liquidation snapshots: 1, 2026-12-15 01:56 UTC → 2026-12-15 01:56 UTC

## Liquidation stream (`!forceOrder@arr`, all symbols)
**Incomplete by design:** Binance sends at most one liquidation order per symbol per second (the latest) and drops the rest. These rows are a lower bound, NOT the number or volume of liquidations. Nothing is received while the computer sleeps, is off or offline.
- Stored snapshots: 325 across 79 symbols; last received 2026-12-15 01:58 UTC
- Connected sessions: 6 since 2026-12-15 01:39 UTC; time not covered: 0.1 h (23.5%) in 1 holes > 1 min
  - 2026-12-15 01:41 UTC → 2026-12-15 01:46 UTC

## Last REST runs
- funding BTCUSDT: last `ok` at 2026-12-15 01:42 UTC
- funding_info : last `ok` at 2026-12-15 01:42 UTC
- oi_5m BTCUSDT: last `ok` at 2026-12-15 01:42 UTC
