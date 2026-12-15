# L2 reliability and liquidity-strategy validation — milestone report, 2026-12-15

Labels: **VERIFIED** (checked with evidence), **PARTIALLY VERIFIED**, **UNVERIFIED**, **BLOCKED** (external / data).
No commit, no live order, no new trial, no change to holdout, preregistration of earlier articles, trials.csv, raw
data or the production database. No Board or volatility-model change.

## 1. Baseline

Branch `research-2026-12-14`, commit `9b537e2`, with the uncommitted system-hardening work of the same day on top (not
a clean tree: the owner has not asked for a commit). `pytest -q` at start: 652 passed.

## 2. Files

Changed: `lab/data/l2_recorder.py` (storage budget, flush time in heartbeat), `lab/data/l2_book.py` (`replay_window`,
`valid_ms_in`, best-level quantities, lag per exchange minute), `lab/data/collector_health.py` (written / storage
levels), `lab/live/paper.py` (instrument, spread at plan time, structured SRL2 evidence), README, SPEC (status),
`research/journal/HUONG_DAN.md`.
New: `lab/signals/orderflow_l2.py`, `research/data_quality/l2_coverage.py` (+ `.md`, `_daily.csv`),
`research/orderflow/{features.md, validate_features.py, feature_validation_20261215.md/.csv}`,
`research/journal/{SRL2_v0_preregistration.md, prereg_registry.csv}`, `research/article14/readiness_l2.md`, tests
`test_l2_storage_coverage.py`, `test_orderflow_l2.py`, `test_paper_evidence.py`, `test_prereg_registry.py`.
Data added (new files only): Binance Vision aggTrades BTCUSDT 2026-12-07 → 12-14 (8 zips, 267 MB, checksum-verified),
15m klines API responses in `data/raw/binance_api/validation_20261215/`.

## 3. L2 collector reliability

| item | status | evidence |
|---|---|---|
| Snapshot + incremental diffs, sequence chain (pu = previous u), reconnect on a break with a new snapshot | VERIFIED | recorder code, `test_l2_book.py` recorder tests |
| Reconnect with backoff 1 → 60 s; silent connection dropped after 30 s | VERIFIED | existing tests |
| Duplicates / out-of-order events never applied twice | VERIFIED | rebuild tests; 0 duplicates in real data |
| Five levels kept apart: process alive, connected, events received, **events flushed to disk**, book valid | VERIFIED | `collector_health.l2_health`, `test_health_separates_received_from_written...`; book validity in the coverage report |
| Storage guard: ≤ 150 GB raw L2 (owner), ≥ 20 GB left on disk; stop, never delete | VERIFIED in tests | `test_recorder_*storage*`; **the running recorder (started before the change) gets it at its next restart** |
| Restart after reboot | PARTIALLY VERIFIED | Task Scheduler: logon trigger + every 15 min, IgnoreNew, restart on failure every 1 min, no time limit, runs on battery. It runs **only after the owner logs on** (interactive task), not at boot |
| Sleep / wake | BLOCKED (owner setting) | Modern Standby (S0) machine, sleeps after 5 h on AC / 4 h on battery; `WakeToRun` false; nothing records while asleep or off. Wake was not enabled or tested |
| Checkpoint and recovery | VERIFIED | stateless by design: each connection writes its own file and starts from a new snapshot; replay tolerates damaged gzip members (24 found, from killed processes) |
| Local clock | VERIFIED problem, handled | 1–16 s behind Binance until the 2026-12-15 resync (Windows Time now syncs with time.google.com); exchange time E in every event makes the data usable |

## 4. Recording coverage (`research/data_quality/l2_coverage.md`)

**Coverage 11.5 %** = 22.3 h valid book of 194 h since 2026-12-07 08:52 UTC (VERIFIED). Recording uptime 11.7 %;
98.5 % of recorded time has a valid book. 09:00–12:00 New York window: 1.3 h valid, on one day. 19 sequence gaps (all
at recorder stops), 0 failed syncs, 0 crossed books. These are not to be confused with accuracy (section 6).

## 5. Storage benchmark

0.57 GB per fully recorded day (0.66 GB at the 90th-percentile hour), ≈ 3.1 GB/day network, recorder 1.5 % of one CPU
core, 16 MB private memory. **150 GB lasts 227–263 days of continuous recording** (to about 2027-07 / 08). Health warns
30 days before. xz recompression would cut an archive to 68 % (measured). aggTrades add ≈ 33 MB/day (outside the budget).
VERIFIED.

## 6. Order book reconstruction

0 mismatches in 29,093 price levels at 15 checkpoints against later snapshots (VERIFIED). Windowed replay (per day,
2 h warm-up) gives the same valid time as a full replay: synthetic test VERIFIED; real data: 8 complete days, per-day valid minutes equal to a full replay within rounding (≤ 0.04 min) — VERIFIED.
Replay speed ≈ 3,900 events/s (≈ 4 min per recorded day): the daily report caches finished days.

## 7. Order-flow features (`research/orderflow/features.md`, `feature_validation_20261215.md`)

Spread, depth imbalance, OFI, depth change, inferred net replenishment, buy / sell volume, delta, CVD, volume imbalance,
trailing thresholds, price response (outcome only). Each has definition, formula, inputs, time convention, missing-data
rule, unit test with a hand example, limits. On recorded data: aggTrades = klines (VERIFIED), aggressor side VERIFIED,
trade-to-book time join VERIFIED (peaks at 0 shift) with ~100 ms precision limit, OFI vs contemporaneous mid change
R² 0.44–0.63 (VERIFIED), no look-ahead (VERIFIED in code). Depth-change family PARTIALLY VERIFIED (no outside
reference). Price response UNVERIFIED by design (not computed on the evaluation period).

## 8. Article 14 readiness (`research/article14/readiness_l2.md`)

**BLOCKED.** NY-window coverage is ~0 and SRL2-v0 (bias-aligned AR1, ~1 event per 40 days) needs ≈ 11 years for
100 events. Not relaxed; options listed for the owner.

## 9. Strategy V1 specification

SRL2-v0 (`strategy_SRL2_v0.md`, written earlier today) covers all 14 required items; the evaluation plan
(`SRL2_v0_preregistration.md`: data, periods, benchmarks, decision rules, stopping rule, feasibility) is new. Both
SHA-256-registered; `tests/test_prereg_registry.py` fails on any edit. VERIFIED as a document; edge UNVERIFIED.
Open owner questions in the rules file: 72 h time stop, 0.5 % risk, M15.

## 10. Paper journal

Full lifecycle (plan before outcome, fills from 1m bars, mark-price stops, real funding, GROSS / slippage / fees /
funding split, R, MAE / MFE, closed-trade lock with audit trail, account limits) was in place; added instrument,
spread at plan time, structured SRL2 evidence (level, sweep, reclaim, OF1, OF2) with an automatic completeness check
counted in rule compliance. Report: expectancy, PF, average R, win rate with CI, average win / loss, max drawdown,
MAE / MFE, by session / regime / version, cost sensitivity, strategy vs execution vs compliance. VERIFIED (tests);
0 SRL2 trades so far.

## 11. Tests

`pytest -q`: **676 passed, 0 failed** (2026-12-15 ~11:20 UTC; 652 before). New: test_l2_storage_coverage (10: storage full before / during a session, disk warning, flush time, health levels, windowed replay = full replay, daily coverage and cache reuse, gap runs, NY window with DST), test_orderflow_l2 (9: OFI hand example and gap, spread, imbalance, aggressor side, per-minute lag, volume imbalance, depth change / replenishment, trailing threshold, price response, no look-ahead), test_paper_evidence (4), test_prereg_registry (1). Already covered by earlier tests: reconnect / backoff, sequence gap, resync, duplicates, out-of-order, damaged files, paper lifecycle, PnL, fees / slippage / funding, MAE / MFE. No existing test edited.

## 12. Blockers and risks

- BLOCKED: L2 coverage of the NY window (computer off at 21:00–24:00 Vietnam); sleep settings are the owner's.
- BLOCKED: SRL2-v0 sample size (≈ 11 years); a testable version must be declared by the owner before any run.
- The running recorder lacks the storage guard until restarted (next logon / reboot, or a manual task restart).
- Recorder starts only after logon; a reboot without logon records nothing.
- Book known to ~100 ms (stream batching): no sub-second trade-by-trade inference.
- 150 GB is reached around 2027-07 / 08 at full recording. **Update (same night): the owner lowered the budget to 50 GB and the disk reserve to 50 GB → recording stops around 2027-02 / 03.** The hashed SRL2 preregistration still says 150 GB / 2027-08; its own rule "recording stops for good" applies at the earlier date.
- Uncounted but harmless: pending events trimmed after 50,000 without a snapshot; old snapshots skipped at a reconnect
  (their cost shows in the 98.5 % valid share).

## 13. Next

1. Owner: keep the computer awake and logged on 19:00–24:00 Vietnam time (or all day), plugged in.
2. Owner: decide a testable SRL2 version (or accept SRL2-v0 as untestable) and declare it before any replay.
3. Restart the L2 task once so the storage guard is active.
4. Run `python -m research.data_quality.l2_coverage` weekly; review NY-window hours.
5. After ≥ 2 months of covered NY windows: rerun readiness; only then the declared mechanical replay.
