# BTCUSDT L2 recording coverage (2026-12-15 10:52 UTC)

Script: `research/data_quality/l2_coverage.py` (read-only replay of `data/raw/binance_l2`). Daily rows: `l2_coverage_daily.csv`.

Three different measures, never to be read as one another:

- **Coverage = valid book time / expected time = 11.5%** (22.3 h valid of 194.0 h since the first recorded event).
- Recording uptime = minutes with events / expected = 11.7% (22.6 h).
- Valid share of recorded time = 98.5% (time lost to waiting for a snapshot after a break).
- Reconstruction error rate (inside valid time only) = 0 of 29,093 levels at 15 checkpoints = 0.0000%. Says nothing about coverage.
- Sequence gaps 19, duplicates 0, failed syncs 0, crossed books 0, damaged gzip members 24.
- Storage: 0.54 GB raw + snapshots for 22.6 recorded hours (0.57 GB per fully recorded day).

- Valid book time inside 09:00-12:00 New York (the SRL2 sweep window): 1.3 h of 24 h on complete days; days with the whole window valid: 0.
- Days with the local clock more than 1 s off Binance (median lag): 2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-14. Local times of those days are shifted by that lag; exchange times (E in every event) are not.

| day (UTC) | expected h | recorded h | valid h | coverage | valid h 09-12 NY | missing runs | longest gap min | seq gaps | connections | checkpoints (mismatch) | lag p50 / p99 / min ms | GB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-07 | 15.1 | 2.9 | 2.8 | 18.5% | 1.3 | 3 | 420 | 2 | – | 2 (0) | -1297 / -1227 / -1917 | 0.10 |
| 2026-12-08 | 24.0 | 4.0 | 4.0 | 16.5% | 0.0 | 3 | 825 | 2 | – | 3 (0) | -4996 / -3333 / -5124 | 0.07 |
| 2026-12-09 | 24.0 | 2.4 | 2.4 | 9.8% | 0.0 | 3 | 676 | 2 | – | 3 (0) | -4861 / -4789 / -6777 | 0.05 |
| 2026-12-10 | 24.0 | 4.0 | 4.0 | 16.6% | 0.0 | 3 | 1021 | 4 | – | 2 (0) | -7668 / -7596 / -7771 | 0.11 |
| 2026-12-11 | 24.0 | 1.4 | 1.4 | 5.6% | 0.0 | 3 | 980 | 1 | – | 1 (0) | -9903 / -9853 / -10567 | 0.03 |
| 2026-12-12 | 24.0 | 0.6 | 0.5 | 2.2% | 0.0 | 4 | 624 | 2 | – | 0 (0) | -12325 / -11822 / -12677 | 0.01 |
| 2026-12-13 | 24.0 | 0.5 | 0.5 | 2.0% | 0.0 | 4 | 601 | 2 | – | 0 (0) | -14042 / -13761 / -14488 | 0.01 |
| 2026-12-14 | 24.0 | 0.5 | 0.5 | 2.1% | 0.0 | 3 | 898 | 1 | – | 0 (0) | -15709 / -15656 / -16639 | 0.01 |
| 2026-12-15 (so far) | 10.9 | 6.3 | 6.3 | 58.1% | 0.0 | 3 | 107 | 3 | – | 4 (0) | -63 / 208 / -471 | 0.16 |

Missing intervals of 5 minutes or more (UTC start + length) per day:

- 2026-12-07: 10:24+75m;11:41+242m;17:00+420m
- 2026-12-08: 00:00+81m;01:25+293m;07:22+825m
- 2026-12-09: 02:19+676m;13:37+213m;17:12+408m
- 2026-12-10: 00:00+73m;03:09+106m;06:59+1021m
- 2026-12-11: 00:00+98m;03:00+279m;07:40+980m
- 2026-12-12: 00:00+71m;01:17+380m;07:51+330m;13:36+624m
- 2026-12-13: 00:00+104m;01:54+478m;10:05+226m;13:59+601m
- 2026-12-14: 00:00+87m;01:51+423m;09:02+898m
- 2026-12-15: 00:00+85m;04:01+107m;08:33+79m

Lag = local receive time − Binance event time E. It includes network latency and any local clock offset; a negative minimum means the local clock was behind Binance. Features join trades (exchange time) to the book (local time) through this lag (`lab/signals/orderflow_l2.py`). Connections are counted from `sessions.csv`, which exists from 2026-12-15 (– before).
