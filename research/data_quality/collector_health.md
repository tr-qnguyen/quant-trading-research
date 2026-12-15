# Collector health per instrument (2026-12-15 11:49 UTC)

Read-only view of data/raw/binance_derivs/derivs.sqlite (`python -m lab.data.collector_health`). Statuses: HEALTHY / DEGRADED / STALE / INVALID as lab/data/gate.py; UNSUPPORTED = not offered for the instrument.

| instrument | dataset | status | why | last data (liquidations: last event of this symbol) | last ok sync / heartbeat | latency min | missing 30d | last error |
|---|---|---|---|---|---|---|---|---|
| **BTCUSDT** | all | **DEGRADED** | worst of the datasets | | | | | |
| BTCUSDT | oi_5m | HEALTHY | fresh, last sync ok, no holes in 30 days | 2026-12-15 05:45 UTC | 2026-12-15 05:47 UTC | 364 | 0 | – |
| BTCUSDT | funding | HEALTHY | fresh, last sync ok, no holes in 30 days | 2026-12-15 00:00 UTC | 2026-12-15 05:47 UTC | 709 | 0 | – |
| BTCUSDT | liquidations | DEGRADED | stream down 942 min in the last 24 h (events lost) | 2026-12-15 11:45 UTC | 2026-12-15 11:48 UTC | – | – | ConnectionAbortedError: [WinError 10053] An established connection was aborted by the software in your host machine |
| BTCUSDT | order_book | DEGRADED | not recording 1425 min in the last 24 h (diffs lost for good) | – | 2026-12-15 11:49 UTC | – | – | – |
| **XAUUSDT** | all | **DEGRADED** | worst of the datasets | | | | | |
| XAUUSDT | oi_5m | HEALTHY | fresh, last sync ok, no holes in 30 days | 2026-12-15 05:45 UTC | 2026-12-15 05:47 UTC | 364 | 0 | – |
| XAUUSDT | funding | HEALTHY | fresh, last sync ok, no holes in 30 days | 2026-12-15 04:00 UTC | 2026-12-15 05:47 UTC | 469 | 0 | – |
| XAUUSDT | liquidations | DEGRADED | stream down 942 min in the last 24 h (events lost) | 2026-12-15 11:30 UTC | 2026-12-15 11:48 UTC | – | – | ConnectionAbortedError: [WinError 10053] An established connection was aborted by the software in your host machine |
| **QQQUSDT** | all | **DEGRADED** | worst of the datasets | | | | | |
| QQQUSDT | oi_5m | HEALTHY | fresh, last sync ok, no holes in 30 days | 2026-12-15 05:45 UTC | 2026-12-15 05:47 UTC | 364 | 0 | – |
| QQQUSDT | funding | HEALTHY | fresh, last sync ok, no holes in 30 days | 2026-12-15 00:00 UTC | 2026-12-15 05:47 UTC | 709 | 0 | – |
| QQQUSDT | liquidations | DEGRADED | stream down 942 min in the last 24 h (events lost) | 2026-12-15 06:41 UTC | 2026-12-15 11:48 UTC | – | – | ConnectionAbortedError: [WinError 10053] An established connection was aborted by the software in your host machine |

BTCUSDT L2 storage: 0.6 GB used of the 50 GB budget, 256 GB free on the disk (reserve 50 GB), 0.66 GB/day at the 90th-percentile hour → **75 days left** (ok).

Liquidations are Binance snapshots (at most one per symbol per second): a lower bound, never the full feed. No event for a symbol while the stream was connected means zero snapshots, not missing data.
