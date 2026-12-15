# BTCUSDT L2 recorder benchmark (2026-12-15 10:26 UTC)

Source: Binance USD-M `btcusdt@depth@100ms` diffs + REST `/fapi/v1/depth?limit=1000` snapshots, recorded by `lab/data/l2_recorder.py` since 2026-12-07. Script: `research/data_quality/l2_benchmark.py` (read-only).

## Storage and network

- Raw diffs: 47 files, 529 MB gzip, 773,435 events; snapshots 42 files 0.4 MB.
- Fully recorded hour (15 hours with ≥ 30,000 events): 23.7 MB gzip per hour → **0.57 GB per day, 207 GB per year** (+ snapshots ≈ 0 MB/day at one per hour).
- Network (payload received, before TLS/WebSocket framing): 127 MB per hour → 3.1 GB per day. Compression ratio 5.4×.
- Event rate in a full hour: 9.7 events/s.
- Normalized long format (one row per level update, zstd parquet) measured on 2026-12-15: about the same size as the raw gzip (118 MB vs 131 MB): kept on demand only, regenerated from raw.

## Process (running recorder)

- PID 24792: CPU 1.5% of one core over 60 s; working set 8 MB.
- Offline replay + rebuild: 773,435 events in 197 s (3,924 events/s, one core).

## Coverage and event loss

- Minutes with at least one event: 1,336 of 11,619 since the first file (**11.5% coverage**). The recorder was started by hand until 2026-12-15 and stopped whenever the computer or terminal did; diffs missed are not downloadable later.
- Per day (minutes with data of 1,440): 2026-12-07 171, 2026-12-08 241, 2026-12-09 143, 2026-12-10 240, 2026-12-11 83, 2026-12-12 35, 2026-12-13 31, 2026-12-14 32, 2026-12-15 360
- Reconnects logged in gaps.csv: 3 ({'ConnectionResetError': 3}).
- Sequence breaks found on replay (pu ≠ previous u): 26; duplicates 0; damaged gzip members (killed process) 24, partial last lines 7, unparsable lines 0.

## Reconstruction

- Syncs from a snapshot: 27; failed syncs (buffer did not cover the snapshot): 0; crossed books: 0; events dropped as older than their snapshot: 106.
- Valid book time: 21.9 h in 27 intervals (98.4% of the minutes that have data).
- **Accuracy: 15 checkpoints against later snapshots, 29,093 price levels compared, 0 mismatched** (0.0000%).
- Snapshot depth (1000 levels per side) spans 52–66 bp around the mid (median 56 bp). Levels beyond that at sync time are unknown until they change: book features must stay inside this band.

## What this data is not

- Market-by-price: total quantity per price level. No queue position, order count, order id or trader.
- Resting liquidity, not executed volume: trades come from aggTrades (Binance Vision daily files, or the REST endpoint for the last 48 h only).
- REST snapshots exclude RPI orders (Binance docs); the diff stream is assumed consistent with the snapshot because the checkpoints match.
- Absorption, spoofing or liquidity pulling are NOT tested by anything here.
