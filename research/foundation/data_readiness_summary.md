# Data readiness summary: BTC, NQ, ES, GOLD (2026-12-09, 02:50 → 04:00 UTC)

Per-asset audits: `data_audit_BTC.md`, `data_audit_NQ.md`, `data_audit_ES.md`, `data_audit_GOLD.md`. Every number
is printed by `python -m research.foundation.data_audit` (output saved in `output/data_audit_output.txt`). Latency comes
from `research.article15.candle_latency_report` (`output/latency_snapshot_20261209.json`). Tests:
`tests/test_foundation_data_audit.py` (3 passed; with `tests/test_foundation_series.py` 8 passed). No trial was logged,
no backtest was run, nothing in `data/raw` was changed, no commit was made.

New raw downloads (new folders only):
- `data/raw/binance_vision/reset_20261209/`: XAUUSDT monthly klines 5m/15m/1h/1d and markPriceKlines 15m/1d,
  2025-12 → 2026-11, 144 files plus `.CHECKSUM`. All passed `sha256sum -c`.
- `data/raw/yahoo/reset_20261209/`: NQ=F, ES=F, GC=F, MNQ=F, MES=F 60d 5m, and `GCZ25.CMX_max_1d.json`. The other
  requests got HTTP 404 and wrote no file: NQZ25, NQH26, NQU26, NQZ24, MNQZ25, MNQU26, ESZ25, MESZ25 `.CME`, and
  `XAUUSD=X`.

Statuses: PASS / PARTIAL / FAIL / BLOCKED. (a) daily analysis, (b) intraday signals, (c) entries, (d) stops/execution,
(e) L2 for tier 2.

| asset | source | instrument identity | coverage (pre-cutoff / post-cutoff) | intended use | (a) | (b) | (c) | (d) | (e) | overall | precise reason |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **BTC** | Binance archive + REST | BTCUSDT USDⓈ-M perp = traded contract | 1d 1,797 / 366; 15m 172,512 / 35,136; 5m flow 517,536 / 105,120; funding 5,391 / 1,098; L2 15 hour-files | all tiers | PASS | PASS | PASS | PARTIAL | BLOCKED | **PARTIAL** | Clean: 0 gaps (1 mark 15m bar), 1d = 15m on 2,163 days, REST = archive, Kraken agrees. Blockers: 15 h of L2 vs ≥ 3 months needed; latency 50 < 100 candles and the probe has stopped. |
| **NQ** | Yahoo | traded: MNQ single contract (CME). Research: ^NDX cash index. NQ=F continuous is not back-adjusted. | ^NDX 6,771 / 253 d; NQ=F 1d 6,409 / 255; 1h 7,903 / 5,814; 15m and 5m 0 / 60 days | tier 1 on daily; tiers 2–3 on MNQ | PASS (^NDX signal); PARTIAL (futures daily) | BLOCKED | BLOCKED | BLOCKED | BLOCKED | **BLOCKED** | No intraday futures history beyond 60 d (5m/15m); expired contracts 404. 1h has 6 h holes on expiry days. No independent price for MNQ: daily ≠ 15m close in 24/30 sessions, 10/71 bars revised, ≈ 10 min delay. No trades or L2. |
| **ES** | Yahoo | traded: MES single contract. Research: ^GSPC. ES=F continuous. | ^GSPC 6,771 / 253; ES=F 1d 6,409 / 255; 1h 7,904 / 5,815; 15m and 5m 0 / 60 days | same as NQ | PASS (^GSPC signal; single-source before 2016-12); PARTIAL (futures daily) | BLOCKED | BLOCKED | BLOCKED | BLOCKED | **BLOCKED** | Same as NQ (MES daily ≠ 15m close 24/30; 6/71 bars revised; MESH27 pre-open max 15.02 min). |
| **GOLD** | Binance archive + REST | traded: XAUUSDT perp (composite-index-marked, 24/7). GLD, GC=F and PAXG are different instruments. | XAUUSDT 1d 0 / 355 (archive), 0 / 362 (REST); 5m 0 / 102,143; GLD 5,293 / 255; GC=F 6,422 / 255 | all tiers on XAUUSDT | PARTIAL | PARTIAL | PARTIAL | PARTIAL | BLOCKED | **PARTIAL** | XAUUSDT data is clean (0 gaps, archive = REST = 15m aggregate, PAXG corr 0.991), but it is 1 year long, entirely in the opened-holdout period, and has no latency measurement. The mark 15m archive misses 2026-06-29 (96 bars). One funding event is missing. No L2. |

**Result: 0 of 4 assets PASS overall.** The ≥ 3-of-4 target cannot be met without lowering standards or substituting
instruments. Closest to PASS: BTC (needs L2 months plus a latency sample) and GOLD (needs time, a latency probe, an
aggTrades audit and L2). NQ/ES need a source for CME contract data that is free, independent and has intraday history.
None was found without sign-up.

## Defects

| # | file / function | affected data | severity | evidence |
|---|---|---|---|---|
| D1 | `research/foundation/series.py` `futures_daily`, `gold_etf` | NQ_FUT, ES_FUT, GOLD_FUT, GOLD_ETF with `cut=False` | **medium** (open-candle leak; none with `cut=True`) | The raw files were fetched 2026-12-08 17:54 UTC (mtime), during the session. The loader returns a last row with close_time 2026-12-08 22:00 UTC (futures) or 21:00 UTC (GLD), which is after the fetch, so the bar was still running. Nothing drops a bar whose close_time > fetch time (unlike `xauusdt_perp`). |
| D2 | `series.py` `roll_flags` | NQ_FUT, ES_FUT `ret` | **high** for futures daily statistics | Expiries that are not sessions get no flag at all, neither on the expiry nor on the next session. 2008-03-21 (Good Friday, **pre-cutoff, inside the research sample**): basis jump NQ −184/+194 bp, ES −205/+216 bp on 03-20/03-24 kept in `ret`. 2026-06-19 (Juneteenth; real last trade 06-18): NQ +148 bp, ES +81 bp on 06-22 kept; NQ loader ret 06-18 +1.92 %, 06-22 +1.28 %. The docstring calls this an approximation, but these rolls are not excluded at all. |
| D3 | `series.py` `futures_daily("GC=F")` / `LOADERS["GOLD_FUT"]` | GOLD_FUT `ret` | medium (documented in `INSTRUMENTS`) | No roll exclusion (`attrs` has no roll count). GC=F − GLD return > 200 bp on 43 days, 7 since the cutoff. June-2026 flip-flops −355/+293/+292/−276 bp (earlier matrix). |
| D4 | `series.py` `LOADERS["GOLD_PERP"]` | XAUUSDT | medium (trap) | `cut=True` returns all 362 rows, all after the cutoff. Code that loops over `LOADERS` with `cut=True` gets opened-holdout data for GOLD only. |
| D5 | `series.py` `xauusdt_perp` | XAUUSDT last bar | low | The fetch time is taken from the file mtime. A copy or touch changes it and could admit a running bar. |
| D6 | `lab/data/download.py` funding REST fill | `BTCUSDT_funding.interval_hours` | low (counted as an issue by `download.py:88`) | NaN on the 9 newest events (2026-12-01 00:00 → 12-03 16:00). Spacing is still 8 h on all 6,488 intervals. |
| D7 | data: `data/processed/BTCUSDT_flow_5m` | 2023-11-10 16:30 UTC | low | The three 5m bars are flat at 37118.4, while the 15m last bar has O/H/L/C 37447.6/37474.0/37310.3/37388.0. 4 other bars differ on the open by 0.1 (2024-10-28 16:30, 2025-08-29 06:30), 83.9 (2024-10-28 21:00) and 142.7 (2025-01-29 01:30, where the 5m high 101770.1 is also above the 15m high 101700.0). |
| D8 | data source: Binance archive `XAUUSDT-15m-2026-06` markPriceKlines | XAUUSDT mark 15m | medium for mark-triggered stops | 96 bars missing = the whole day 2026-06-29. Not filled. |
| D9 | data source: Yahoo NQ=F / ES=F intraday | 1h, 5m, 15m | high for intraday use | 1h: 6-bar holes in the cash session on every expiry day (2024-09-20, 2024-12-20, 2025-03-21, 2025-06-20). 5m: the 00:00 NY bar is missing almost daily. 15m and 5m: no bars from 2026-11-26 23:00 UTC to 11-27 14:30 UTC, while `lab/data/cme_calendar.py` says Globex reopened at 17:00 CT (unresolved). |
| D10 | data source: Yahoo continuous daily | NQ=F, ES=F, GC=F 1d | medium | Invalid OHLC on NQ=F 24 rows, ES=F 10, GC=F 441 (2001–2011). Expiry-day closes are off-tick (e.g. NQ=F 2003-06-20 close 1238.08 > high 1238.0). 43/43/83 NaN closes. 44 rows with a non-midnight stamp. |
| D11 | data source: Yahoo `GCZ25.CMX` | expired gold contract | info | Returns weekly bars up to 2026-12-07 for a Dec-2025 contract, which is an identity mismatch. Expired NQ/ES contracts return 404. |
| D12 | data source: Coinbase cross-check file `coinbase_BTC-USD_1d_20261002_2026-12-07.json` | second source for BTC | low | The 2026-11-13 row has close = low = 64113.26, and the next open is 68236.54. Kraken (68235.9) and Binance (68279.8) agree with each other. Do not use this row as truth. |
| D13 | operations: latency probes | BTC, NQ, ES latency | medium | Both probes (PIDs 11696 and 10084 per `research/notes/RESUME_CHECKPOINT.md`) were gone at 02:53 UTC. Last polls were 2026-12-08 21:02 UTC. The Binance probe was meant to run until 12-13 20:56 UTC. The L2 recorder was also not running (last file write 02:18 UTC). None was restarted. |

## Could not verify

- CME futures prices against any independent source (paid or account-bound only). Hence whether Yahoo's daily
  futures close is a settlement price.
- The Thanksgiving 2026 overnight session (Yahoo vs `cme_calendar`).
- The MNQ/MES volume-crossover roll in live data (first event 2026-12-14 → 12-18).
- XAUUSDT latency and revisions (never probed), and the XAUUSDT aggTrades archive (≈ 60 MB/month, not downloaded).
- ^GSPC before 2016-12-05 (no second source in `data/raw`).
- A free spot-gold UTC-day series (Yahoo `XAUUSD=X` fetch failed).
