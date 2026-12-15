# System hardening and data infrastructure — 2026-12-15

Scope: data quality gate, per-instrument collector health, Board status, known-issue impact, the QQQ Dukascopy
report, BTCUSDT L2 order book rebuild + benchmark, and the paper journal research fields. No model, signal, holdout, preregistration or trial changed. Locked files (`holdout*.md`,
`article16_preregistration.md`, `asset_data_model_review.md`) not touched. Production DB not touched.

Labels: **VERIFIED** (checked with evidence), **PARTIALLY VERIFIED**, **UNVERIFIED**, **BLOCKED** (external dependency).

## 1. Done

| item | status | evidence |
|---|---|---|
| Data Quality Gate (`lab/data/gate.py`), 10 checks, HEALTHY / DEGRADED / STALE / INVALID (+ UNSUPPORTED) | VERIFIED | `tests/test_gate.py` (12) |
| Board runs the gate before any calculation; STALE / INVALID show no number; DEGRADED shows a warning | VERIFIED | `tests/test_board.py` (3 new), live build 2026-12-15 08:43 UTC: BTC / QQQ / GOLD HEALTHY |
| Per-instrument collector health (`lab/data/collector_health.py`): heartbeat, last ok sync, last data time, last error, holes 30 d, latency | VERIFIED | `tests/test_collector_health.py` (12), `research/data_quality/collector_health.md` |
| Board status strip per asset: data status, collector per dataset, actual data time, build time, model version, forecast time and horizons, tail-risk warning | VERIFIED | page text of the three `latest_*.html` |
| Known issues classified with measured impact | VERIFIED | `research/data_quality/known_issues_20261215.md` |
| QQQ Dukascopy session-aware report | VERIFIED (238/238 files; 6 partial sessions flagged) | `research/data_quality/qqq_duka_check.py`, `tests/test_qqq_duka_check.py` (6) |
| L2 order book rebuild (`lab/data/l2_book.py`): sequence chain, duplicates, snapshot resync, invalid until resynced, checkpoint vs later snapshots | VERIFIED | `tests/test_l2_book.py` (13), `research/data_quality/l2_benchmark_20261215.md`: 29,093 levels, 0 mismatched |
| L2 recorder heartbeat + sessions.csv, health view | VERIFIED | `tests/test_collector_health.py` (15) |
| Paper journal: plan before outcome, research fields (strategy_version, setup_evidence, rule_check, orderflow_ref to the live raw L2 file), cost split, closed-trade lock | VERIFIED | `tests/test_paper.py` (14) |
| SRL2-v0 strategy spec written before any SRL2 trade or backtest | VERIFIED (document only, no test of edge) | `research/journal/strategy_SRL2_v0.md` |
| Operations documentation | VERIFIED | README "Operations", `research/journal/HUONG_DAN.md` section 1a, SPEC section 10 |

Already in place before this work and re-used (not rebuilt): retry / Retry-After / 418 handling, append-only storage
with raw JSON, checkpoint-and-resume, duplicate-proof inserts, empty-200 detection (`lab/data/derivs_collector.py`,
`tests/test_derivs_collector.py`: API error, empty, duplicates, interrupted run, restart, ping-only stream); the
browser-side stale greying of the Board page.

## 2. Architecture and files

```
klines (Binance API + data/processed) --> gate.check_bars --> board.compute (M0, unchanged) --> render
derivs.sqlite (collector, unchanged)  --> collector_health.health ------------------------------^
```

New: `lab/data/gate.py`, `lab/data/collector_health.py`, `research/data_quality/known_issues.py`,
`research/data_quality/qqq_duka_check.py`, four test files. Changed: `lab/live/board.py` (gate call, status strip,
mark price from premiumIndex), `lab/live/board.css` (strip style), README, HUONG_DAN, SPEC.

Design choices:
- One status vocabulary for data and collector, defined once in `gate.py`.
- Outlier threshold in the gate is robust z > 30, not the report's 10: z 10–25 moves around US releases are routine on
  all three assets (11 BTC bars in 30 days at z > 10, all real moves), so z > 10 would leave the Board permanently
  DEGRADED and the warning would carry no information.
- Collector problems do not block Board numbers (those come from klines); they are shown, not hidden.
- Liquidations: zero events for a symbol while the stream was connected = zero snapshots, not missing.

## 3. Data status per instrument (2026-12-15)

| instrument | price data (gate) | OI 5m | funding | liquidations | L2 order book |
|---|---|---|---|---|---|
| BTCUSDT | HEALTHY (live build); stored last 15m HEALTHY; stored mark 15m INVALID (1 source gap) | HEALTHY | HEALTHY | DEGRADED (stream down ~17 h of the last 24 h: collector installed today, machine off earlier; connected at 10:31 UTC) | DEGRADED (11.5 % of minutes since 2026-12-07 recorded; recording at 10:32 UTC) |
| XAUUSDT | HEALTHY | HEALTHY | HEALTHY | DEGRADED (same stream) | not recorded (BTC first) |
| QQQUSDT | HEALTHY | HEALTHY | HEALTHY | DEGRADED (same stream) | not recorded (BTC first) |
| XAUUSD Dukascopy (research) | unchanged: dukascopy_xau_qqq.md | – | – | – | – |
| QQQ Dukascopy (research) | VERIFIED, section 4 | – | – | – | – |

DEGRADED above is the rolling 24 h window: it clears by itself after a full day with the streams connected.
Scheduled tasks at 10:30 UTC: DerivsWS and L2 Running (last result 0x800710E0 = the 15-minute trigger refused because
the instance is already running, IgnoreNew; expected); Board and DerivsSync last result 0; QuantDailySignals Disabled
(last result 0x80070002, file not found; left disabled, not part of this work).

## 4. QQQ Dukascopy

Report: `research/data_quality/qqq_duka_quality_20261215.md` (+ return/level check in `dukascopy_xau_qqq.md`).
The download was resumed (no duplicate process); the 4 ASK months that timed out (2020-09, 2024-01, 2025-08,
2025-09) were recovered by a later retry, and `QQQ_duka_1h` was exported again.

- Files: 238 expected (2017-01 → 2026-11, BID + ASK). **238 ok** (on disk, SHA-256 = manifest, one record per hour).
  ASK close missing on 0 bars; ASK < BID on 0 bars. Nothing was filled from BID or Yahoo.
- Structure: 17,353 hourly bars, UTC, on the hour grid, 0 duplicates, 0 NaN / non-positive / inconsistent OHLC, ASK < BID 0.
- Sessions (reference: Yahoo QQQ session dates): history starts 2017-01-26. 2,475 session days: **2,469 complete, 6
  partial (9 missing session hours, listed), 0 missing days.** 99 bars outside 09:00–15:00 NY and 1 on a non-session
  day are CFD quotes, kept and excluded by `daily_from_hourly`. Nights and weekends are closures, not gaps.
- Agreement with Yahoo: level |Dukascopy 15:00 bar close / official close − 1| median 0.013 %, 99th pct 0.13 %;
  daily returns within 0.5 % on 2,454 of 2,455 sessions (2020-03-13: +9.48 % vs +8.47 %, closing-auction day in the
  COVID crash).
- Verdict: **VERIFIED** for hourly and daily research; the 6 partial sessions must be excluded (not filled) by any task
  that needs every session hour or every daily close.

## 4b. BTCUSDT L2 order book

Report: `research/data_quality/l2_benchmark_20261215.md` (script `research/data_quality/l2_benchmark.py`, read-only).

- Rebuild accuracy: 15 checkpoints against later REST snapshots, **29,093 price levels compared, 0 mismatched**; 27
  syncs, 0 failed syncs, 0 crossed books. 26 sequence breaks (every one at a recorder stop/restart) each end a valid
  interval and the book stays invalid until the next snapshot resync.
- Valid book time: **21.9 h in 27 intervals = 98.4 % of the minutes that have data.** (An earlier run printed 193.4 h /
  878.9 %: it ran before the fix that ends a valid interval at the last good event instead of at the next event after
  the break, so intervals spanned recorder downtime. Re-run after the fix; per-interval listing checked by hand.)
- Coverage: 1,336 of 11,619 minutes since 2026-12-07 (**11.5 %**): the recorder was started by hand until 2026-12-15.
  Missed diffs cannot be downloaded later. This is the main limit for any order-flow research now.
- Storage: 0.57 GB gzip per full day (≈ 207 GB per year), network ≈ 3.1 GB per day; recorder CPU 1.5 % of one core,
  memory 8 MB working set / 16 MB private (the real process, not the venv launcher).
- Snapshot depth 1000 levels per side: book features must stay inside that band (levels beyond it are unknown).
- L2 shows neither queue position nor who owns an order: no feature may assume either.

## 5. Known issues still open

- BTCUSDT mark 15m 2023-11-10 03:45: source gap, cannot be filled; engine rule (stop on last for that bar, counted). 0 trades exited in that bar.
- Funding mark_price empty before 2023-10-31: API limitation; fallback error ≤ 5.7e-08 of notional per event.
- Funding interval_hours empty on the 9 newest stored events (2026-12-01 → 12-03): not used by the engine.
- Liquidation feed is a lower bound by design (Binance: one order per symbol per second); hours with the computer off are lost.
- Open interest history: Binance keeps 30 days only; a collector outage longer than that loses data for good.

## 6. Tests

`pytest -q`: **652 passed**, 0 failed (2026-12-15 10:30 UTC, after all changes; 596 before this work). New:
test_gate, test_collector_health (15), test_qqq_duka_check (6), test_l2_book (13), test_board (+3), test_paper
(+90 lines: lifecycle, cost split, research fields, closed-trade lock). Existing tests: insertions only, none edited. No existing test was changed to pass. Required
cases: API error / empty / duplicates / interrupted run / restart → existing collector tests plus health tests for
failed and empty syncs; stale data, unsupported instrument, gate rejection and per-asset Board status → new tests;
no regression of research results → full suite plus unchanged model code (`state.py`, engine, articles untouched).

## 7. Remaining technical risks

- Single machine: collectors stop when the computer sleeps or is off (UNVERIFIED mitigation: none). Tasks have
  WakeToRun off. L2 coverage is 11.5 % so far; order-flow results need weeks of near-continuous recording first.
- Collector health counts raw L2 files written before `sessions.csv` existed (before 2026-12-15) as not covered:
  conservative, so the L2 DEGRADED figure overstates the loss on 2026-12-15.
- L2 storage ≈ 207 GB per year if recorded nonstop: disk space must be checked before it runs for months.
- `gate.INSTRUMENTS` is a hand-written list checked against collected data on 2026-12-15; a delisting would show up as
  STALE in collector health, not as UNSUPPORTED.
- Funding hole detection cannot see a single missed event on a 4 h symbol (looks like a valid 8 h spacing).
- `collector_health.md` is written only when the command is run; the Board computes health live on every build.

## 8. Next

1. Re-test M1 touch probabilities on the new holdout after ≥ 6 months (article 22 follow-up).
2. Gold and QQQ σ from the long Dukascopy history (needs an approved design).
3. Add `python -m lab.data.collector_health` to the daily sync task if a stored daily health history is wanted.
4. Article 14 step 1 (BTC sweep/reclaim event study, pre-registered) only after enough continuous L2 + liquidation
   coverage; then paper-trade SRL2-v0 per `strategy_SRL2_v0.md`.
