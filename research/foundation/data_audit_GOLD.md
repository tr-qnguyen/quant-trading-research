# Data audit: GOLD (2026-12-09, written 02:55 → 03:55 UTC)

Numbers come from `python -m research.foundation.data_audit --section gold` (plus `revisions` and `loader`; full
output in `research/foundation/output/data_audit_output.txt`). Holdout cutoff 2025-12-03 00:00 UTC (opened once on
2026-12-07, no longer clean). **XAUUSDT exists only after the cutoff** (listed 2025-12-11 08:05 UTC), so all of its
history lies in the opened-holdout period. Nothing here was used to design a rule.

## 1. Instrument identity: four different things, no validation transfers

| series | what it is | provider / doc | role |
|---|---|---|---|
| **XAUUSDT perp** | Binance USDⓈ-M perpetual (`contractType TRADIFI_PERPETUAL`), USDT-margined, marked to a composite gold index, 24/7 | data.binance.vision archive with CHECKSUM, REST `/fapi/v1/klines`, `/fapi/v1/fundingRate`, `fundingInfo` | **traded instrument** (dashboard `presession.py`) |
| GC=F | Yahoo front-month continuous COMEX gold futures, roll not modelled | Yahoo | `LOADERS["GOLD_FUT"]`, reference only |
| GLD | SPDR Gold Shares ETF, NYSE 16:00 ET close, dividend/split-adjusted | Yahoo | earlier volatility model choice (article 15), `LOADERS["GOLD_ETF"]` |
| spot XAU/USD | OTC spot | **no free source found**. Yahoo `XAUUSD=X` fetch failed (2026-12-09 02:55 UTC). | — |
| PAXG/USD (Kraken) | gold-backed token, UTC days | Kraken public OHLC (`data/raw/crosscheck/`) | second source for XAUUSDT only |

The GLD-based model choice is **not** a validation on XAUUSDT (different clock: 16:00 ET vs 00:00 UTC; 5-day vs
7-day week).

## 2. Clock and candle conventions

- XAUUSDT: UTC open-time stamps. The daily bar is the UTC day. A bar is closed at open + interval. The venue trades on
  weekends while the underlying gold market is closed: **368 5m bars and 25 15m bars are flat with zero volume**
  (e.g. 2025-12-13 18:45, 2025-12-20 20:00, 2025-12-21 01:00 UTC).
- GC=F: CME session 18:00 → 17:00 NY. Yahoo daily stamps 00:00 NY (6,633), 09:30 NY (40), 07:20 NY (4).
- GLD: NYSE session. `close_time` 16:00 NY.

## 3. Coverage

| series | first → last | rows | pre-cutoff | post-cutoff |
|---|---|---|---|---|
| XAUUSDT 1d archive (new, `data/raw/binance_vision/reset_20261209/`) | 2025-12-11 → 2026-11-30 | 355 | 0 | 355 |
| XAUUSDT 1d loader `series.xauusdt_perp()` (REST) | close_time 2025-12-12 → 2026-12-08 | 362 | 0 | 362 |
| XAUUSDT 1h / 15m / 5m archive | 2025-12-11 08:00 → 2026-11-30 | 8,512 / 34,048 / 102,143 | 0 | all |
| XAUUSDT mark 15m archive | 2025-12-11 06:00 → 2026-11-30 23:45 | 33,960 | 0 | all |
| XAUUSDT funding | 2025-12-11 08:00 → 2026-12-08 16:00 | 2,174 events | 0 | all |
| XAUUSDT aggTrades (trade side) | 2025-12 → 2026-11 monthly on data.binance.vision (e.g. 2026-01 = 58.9 MB) | **not downloaded** | 0 | all |
| GC=F 1d | 2000-08-30 → 2026-12-08 | 6,677 (83 NaN) | 6,422 | 255 |
| GC=F 1h / 15m / 5m | 2024-07-18 → / 2026-09-29 → / 2026-09-29 → | 13,748 / 4,506 / 13,572 non-NaN | 7,936 / 0 / 0 | rest |
| GLD 1d | 2004-11-18 → 2026-12-08 | 5,548 | 5,293 | 255 |

All 144 new XAUUSDT archive files (klines 5m/15m/1h/1d and markPriceKlines 15m/1d, 2025-12 → 2026-11) passed
`sha256sum -c` against Binance's `.CHECKSUM` files.

## 4. Validation results

**XAUUSDT**
- Duplicates, NaN, non-positive, invalid OHLC: **0** at 1d, 1h, 15m and 5m. Missing bars on the 24/7 grid: **0** at
  every frequency.
- 1d vs 15m aggregate: 0 mismatches on 354 full days. Archive 1d vs REST 1d: 355 common days, 0 close and 0 high/low
  differences.
- **Mark 15m: 96 bars missing = the whole UTC day 2026-06-29** in the archive. It was not filled (no substitution
  without approval).
- First (listing) day is partial: volume 1,235 vs median 229,717.
- Second source, Kraken PAXG/USD: 353 common days, return corr **0.9913**, \|diff\| > 1 % on 4 days (2026-01-24,
  01-31, 02-28, 03-02: all Saturdays or Mondays, when the underlying is closed). Level basis median +19.5 bp (p5 −39.1,
  p95 +46.5).
- Outliers > 8σ: 0. With 355 days, the trailing-250 σ exists only on the last **104** days, so this test covers 29 % of
  the sample.
- Funding: 2,172 spacings of 4 h and **1 spacing of 8 h ending 2026-06-24 08:00** (one missing event). BTC's 8 h must
  not be assumed.
- Latency and revisions: **never probed** for XAUUSDT. The Binance probe only covers BTCUSDT and is stopped.

**GC=F**
- **Invalid OHLC on 441 distinct rows** (236 high < max(o,c), 227 low > min(o,c)): 2003: 54, 2004: 88, 2005: 65,
  2006: 84, 2007: 71, 2008: 44, 2009: 9, 2010: 5, 2011: 20, 2001: 1. Examples 2003-04-29, 2003-04-30, 2003-05-01.
- GC=F minus GLD daily return: median \|·\| 21 bp, p99 188 bp, 43 days > 200 bp (7 since the cutoff). Largest
  2008-09-18 +846 bp, 2008-09-19 −743 bp, 2009-03-18 −640 bp. The earlier matrix found June-2026 roll flip-flops
  (−355, +293, +292, −276 bp on 06-11/12/17/18). The loader does not flag any GC roll (`attrs` carry no roll count).
- Intraday missing vs the CME schedule: 1h 542 of 14,290 (3.79 %), 15m 119 of 4,625 (2.57 %), 5m 389 of 13,961, including
  a 186-bar 5m run from 2026-11-26 23:00 UTC (Thanksgiving).
- `GCZ25.CMX` ("Gold Dec 25", an expired contract) returns **weekly** bars up to 2026-12-07. That is not the data of an
  expired contract, so contract-level history from Yahoo cannot be trusted for gold either.

**GLD**
- 0 invalid OHLC, 0 NaN. Revisions: `GLD_chart_2026-12-07.json` vs `GLD_since1999_1d.json`: 5,546 dates, 0 changed.
- Outliers > 8σ: 2013-04-15 (−9.2 %; GC=F −9.8 %) and 2026-01-30 (−10.8 %; GC=F −11.4 %). Both real market moves,
  confirmed by GC=F.

## 5. Latency and closed candles

XAUUSDT latency: **not measured**. It is assumed to behave like BTCUSDT (same venue, same endpoint, 50 candles: upper
median 3.19 s), but that is not proven. GC=F futures carry the 10-min delayed CME feed (not probed separately).

## 6. Roll and adjustment

XAUUSDT has no expiry. Funding every 4 h, cap ±0.5 % (`fundingInfo`). GC=F rolls between active months
(Feb/Apr/Jun/Aug/Oct/Dec). It is not back-adjusted, and the loader does not handle the roll. Its returns include roll
jumps, so GC=F is not usable for return statistics without contract-level data. That data is not free: expired
contracts are unavailable or wrong on Yahoo.

## 7. Verdicts per use

| use | status | precise reason |
|---|---|---|
| (a) daily analysis on XAUUSDT (tier 1 momentum, 1b volatility) | **PARTIAL** | Data quality is clean (0 gaps, archive = REST = 15m aggregate, CHECKSUM verified, PAXG corr 0.991). But there are only 355 archive days (362 via REST), all inside the opened-holdout period. A long-horizon momentum (≥ 1 year lookback) cannot be computed at all, a percentile needs ≥ 250 forecasts, and no clean out-of-sample period exists. A GLD-based signal is a different instrument and clock. |
| (b) intraday signals (M5/M15/H1) | **PARTIAL** | 0 missing bars at 5m/15m/1h for 355 days. Weekend bars are flat or zero-volume. Taker-side trades exist (aggTrades, free) but were not downloaded or audited. One year, entirely post-cutoff: enough for an event study, not for a validated result. |
| (c) entries | **PARTIAL** | Same as (b). Next-bar open is available at 5m. No live latency measured. |
| (d) stops / execution | **PARTIAL** | Mark 15m exists, but **the whole day 2026-06-29 is missing**. Funding is 4-hourly with 1 missing event (2026-06-24 04:00). Latency is not measured. There is no depth data for slippage. |
| (e) order book / L2 | **BLOCKED** | No XAUUSDT depth recorded (`data/raw/binance_l2/` has BTCUSDT only). Historical L2 is paid. |
| **overall** | **PARTIAL** | The traded instrument's data is clean but too short and entirely in the opened-holdout period. L2 is missing. GC=F and GLD cannot stand in for it. |

Missing evidence to reach PASS: ≥ 250 daily observations for percentiles (≈ late Dec 2026) and a longer history
for momentum (time only). A declared comparison on XAUUSDT itself. An XAUUSDT latency probe of ≥ 100 candles plus a
weekend. An audit of the aggTrades archive. L2 recording for months. The 2026-06-29 mark day: get the owner's approval to
take it from REST `markPriceKlines`, or leave it missing.
