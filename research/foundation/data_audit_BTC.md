# Data audit: BTC (2026-12-09, written 02:55 → 03:40 UTC)

Numbers come from `python -m research.foundation.data_audit --section btc` (full output saved in
`research/foundation/output/data_audit_output.txt`) and from the latency report
`python -m research.article15.candle_latency_report --json research/foundation/output/latency_snapshot_20261209.json`.
Holdout cutoff 2025-12-03 00:00 UTC. That period was opened once on 2026-12-07 and is no longer clean. Post-cutoff rows
are counted separately below. They were used for quality counts only, not to design anything.

## 1. Instrument identity

| item | value |
|---|---|
| traded instrument (SPEC §1, dashboard `lab/live/presession.py`) | **BTCUSDT USDⓈ-M perpetual, Binance** |
| data instrument | the same contract: last-price klines, mark-price klines, funding (`fundingRate`, `fundingTime`), taker-buy volume |
| provider / docs | data.binance.vision monthly/daily archive with SHA256 `.CHECKSUM` (https://github.com/binance/binance-public-data). REST `GET /fapi/v1/klines`, `/fapi/v1/markPriceKlines`, `/fapi/v1/fundingRate`, `/fapi/v1/fundingInfo` (https://developers.binance.com/docs/derivatives/usds-margined-futures). |
| processed files | `data/processed/BTCUSDT_{last,mark}_{15m,1h,4h,1d}`, `BTCUSDT_flow_{5m,15m}`, `BTCUSDT_funding` (read via `lab.data.store.load`) |
| identity check | data instrument = traded instrument. No proxy is involved. |

## 2. Clock and candle conventions

- Frequency: 5m (flow file, OHLCV + taker-buy volume), 15m, 1h, 4h, 1d. Index = UTC bar **open** time. Venue is 24/7
  with no session calendar and no holidays.
- The daily bar is the UTC day 00:00 → 24:00. Loader `series.btc_perp` sets `close_time = open_time + 1 day`.
- Closed-candle rule: a bar is closed when `open + interval ≤ now`. The dashboard drops the running UTC day and the
  running 15m bar (verified in run `20261208_1723`, readiness report §3).

## 3. Coverage (rows; pre-cutoff / on-or-after cutoff)

| series | first → last bar (open, UTC) | rows | pre-cutoff | post-cutoff |
|---|---|---|---|---|
| last 1d | 2021-01-01 → 2026-12-03 | 2,163 | 1,797 | 366 |
| last 1h | 2021-01-01 00:00 → 2026-12-03 23:00 | 51,912 | 43,128 | 8,784 |
| last 15m | 2021-01-01 00:00 → 2026-12-03 23:45 | 207,648 | 172,512 | 35,136 |
| flow 5m (OHLCV + taker buy) | 2021-01-01 00:00 → 2026-12-02 23:55 | 622,656 | 517,536 | 105,120 |
| mark 15m | 2021-01-01 00:00 → 2026-12-03 23:45 | 207,647 | 172,511 | 35,136 |
| mark 1d | 2021-01-01 → 2026-12-03 | 2,163 | 1,797 | 366 |
| funding events | 2021-01-01 00:00:00.002 → 2026-12-03 16:00 | 6,489 | 5,391 | 1,098 |
| L2 depth (self-recorded, `data/raw/binance_l2/BTCUSDT`) | 2026-12-07 08:00 → 2026-12-09 02:18 | 15 hour-files (6 + 6 + 3) | 0 | all |

Pre-2021 data (2019–2020) is in `data/processed/h1r_pre2021/` (audited in `research/h1r/h1r_data_readiness.md`). It was not
re-audited here.

## 4. Validation results

| check | result |
|---|---|
| duplicates, unsorted, NaN, non-positive, high < max(open, close), low > min(open, close) | **0** on every file listed in §3 |
| missing bars on the 24/7 grid | last 1d/1h/15m, flow 5m, mark 1d: **0**. Mark 15m: **1** (2023-11-10 03:45). |
| 1d vs 15m aggregate (last) | **0 mismatches** in O/H/L/C over 2,163 full days |
| 15m vs 5m-flow aggregate | 207,552 bars: open 5, high 2, low 2, close 1 mismatch. Worst: 2023-11-10 16:30, where the 15m bar has O/H/L/C 37447.6/37474.0/37310.3/37388.0 and the 5m bars give 37118.4 for all four. The others differ on the open by 0.1 (2024-10-28 16:30, 2025-08-29 06:30), 83.9 (2024-10-28 21:00) and 142.7 (2025-01-29 01:30), where the 5m high 101770.1 is also above the 15m high 101700.0. |
| mark 1d vs mark 15m aggregate | close matches on all 2,162 full days. Open differs on 2021-02-22, 2021-02-24, 2022-07-12, 2022-07-13, 2023-07-31; high on 4 of those; low on 2021-02-24. |
| mark vs last (15m close) | basis median 0.02 bp, p0.1 −11.2 bp, p99.9 +9.7 bp, max \|·\| 157.3 bp (2023-08-17 21:30) |
| funding | 6,488 spacings, **all 8 h**, 0 NaN rates. `interval_hours` is NaN on the 9 newest events (2026-12-01 00:00 → 12-03 16:00). These came from REST, which has no interval column. |
| outliers, \|log r\| > 8σ (trailing 250 d) | **0** daily. The largest is 2026-02-05, −15.1 %, at 7.8σ. The largest absolute move is 2021-02-08, +17.9 %. |
| second source (Coinbase BTC-USD spot, UTC days) | return corr 0.9978 on 2,162 days. \|diff\| > 1 % on 2 days: 2026-11-13/14. **This is a Coinbase defect, not a Binance one.** The Coinbase 11-13 row has close = low = 64113.26 and the next open is 68236.54. Kraken XBTUSD closes 68235.9 on 11-13, against BTCUSDT 68279.8. |
| REST vs archive | dashboard REST 1d (run `20261208_1800`) vs processed archive: 1,095 common days, **0** close differences |
| revisions (live probe) | 54 candles seen twice or more, **0** with more than one version |

## 5. Latency and closed candles

- Binance probe (`research/article15/candle_latency.py --binance BTCUSDT`, started 2026-12-08 08:56 UTC, meant to run
  until ≈ 12-13 20:56 UTC). **It is NOT running.** At 2026-12-09 02:53 UTC `Get-CimInstance Win32_Process` shows no
  probe process. The last poll was 2026-12-08 21:01:57 UTC, which suggests the machine slept or shut down. No new probe
  was started (task rule).
- Result: 748 polls, all HTTP 200, 0 errors, 50 bounded weekday candles (08:45 → 21:00 UTC). Delay upper median 3.19 s,
  max 8.18 s, 0 > 15 min. Clock offset median 3.24 s, RTT median 0.17 s. **P90/P95 withheld (50 < 100).** No weekend
  candle has been observed.
- Closed-candle handling is correct in the dashboard (readiness §3). There were 0 revisions, so a closed Binance bar
  is final.

## 6. Roll / adjustment

None: perpetual, no expiry. Funding is the carry cost. It is read from real `fundingTime`, and the engine
(`lab/backtest/daily.py`) does not use an 8 h constant.

## 7. Verdicts per use

| use | status | precise reason |
|---|---|---|
| (a) daily analysis (tier 1 momentum, tier 1b volatility) | **PASS** | Same contract. 1,797 clean pre-cutoff days (2021-01-01 →), 0 gaps, 1d = 15m aggregate on every day, Kraken/Coinbase agree. |
| (b) intraday signals (M5/M15/H1 OHLCV + taker-side flow) | **PASS** | 0 gaps at 5m/15m/1h. Taker-buy volume at 5m since 2021. 15m vs 5m-flow mismatch on 10 values of 207,552 bars. A rule that uses 5m flow must not be checked on 2023-11-10 16:30 without noting that bar. |
| (c) entries (fill at next bar open, NY window) | **PASS** for backtests on archive data | Next-bar open is available at 5m/15m. Live entries additionally need the latency tail (see d). |
| (d) stops / execution | **PARTIAL** | Backtest: last and mark 15m exist (stop trigger on mark, fill on last plus a modelled slippage). Mark 15m is missing 2023-11-10 03:45 (1 bar; do not fill it). Use 15m mark, not 1d mark, which disagrees on 5 days. Live: latency P90 is not measurable (50 < 100 candles, no weekend) and the probe stopped. Slippage cannot be calibrated from history, because no historical depth exists. |
| (e) order book / L2 for tier 2 (Absorption Rejection, Liquidity Breakout: resting limits, replenish, pulled vs filled liquidity) | **BLOCKED** | Only 15 hour-files of self-recorded depth (2026-12-07 → 12-09; ≈ 205 MB). The recorder was not running at 02:53 UTC. The owner proposed ≥ 3 months. Historical L2 is paid only, and C11 forbids buying it. |
| **overall (intended 3-tier strategy)** | **PARTIAL** | Tiers 1, 1b and the OHLCV/flow part of tier 2 are PASS. The L2 part of tier 2 is BLOCKED, and live execution latency is not established. |

Missing evidence to reach PASS overall: ≥ 3 months of continuous L2 recording with gap accounting, and ≥ 100 bounded
probe candles including one weekend (restart the probe: `.venv\Scripts\python.exe -m research.article15.candle_latency
--binance BTCUSDT --hours 132`). The owner should make that call; this audit did not restart it.
