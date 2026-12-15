# Resume checkpoint — data reliability & volatility audit (CLOSED as PARTIAL)

Last updated: 2026-12-08 08:45 UTC (15:45 Asia/Ho_Chi_Minh). The audit is closed for now; status **PARTIAL** because
the items in group C depend on future market hours or paid data. Main report: `research/asset_data_model_review.md`,
section A.1 (closeout answers, groups A/B/C), A.0 (status per item). SPEC section 10 has a status line.
No commit, no order, no strategy change; no raw data, v1 output, trial or checkpoint overwritten.

## Decisions in force

| asset | page model | status | record |
|---|---|---|---|
| BTC | EWMA94 | NO CLEAR WINNER → incumbent kept | `research/article15/model_decision.json` |
| GOLD | EWMA94 | NOT_VALIDATED for XAUUSDT (chosen on GLD) | same |
| NQ | GJR-N | owner decision 2026-12-08; EGARCH-N challenger (tied, p 0.78) | same |
| ES | GJR-N | owner decision 2026-12-08; EGARCH-N challenger (tied, p 0.81) | same |

GJR-t: stored, not selected. Keeping GJR-N is not a claim that it beats EGARCH-N.

## Last verified state

- Tests: `pytest -q` 298 passed, 0 failed (2026-12-08 08:38 UTC).
- Dashboard run `data/raw/live/presession/20261208_0821/`: all model / tail / comparison lines as expected; NQ/ES Asia
  H/L and NQ H4 swing L withheld (Yahoo NaN bars 04:15–04:45 UTC); independent check agrees on all values and all
  withheld levels.
- Trials: last T00294.

## Probe / processes

- Latency probe PID 11696 (`python -m research.article15.candle_latency --hours 24 --every 60`), started 2026-12-08
  06:19 UTC, ends ≈ 2026-12-09 06:19 UTC, raw `data/raw/live/latency/candles_20261208_0619.jsonl`, checkpoint
  `data/raw/live/latency/candles_state.json` (do not delete). Last snapshot `output/latency_snapshot_20261208_0840.json`.
- Binance latency probe PID 10084 (`python -m research.article15.candle_latency --binance BTCUSDT --hours 132`),
  started 2026-12-08 08:56 UTC, ends ≈ 2026-12-13 20:56 UTC; raw `data/raw/live/latency/binance_candles_20261208_0856.jsonl`
  (first run `..._0834.jsonl` kept, SHA256 b3e7e09d…); checkpoint `binance_candles_state.json` (do not delete); log
  `research/logs/binance_latency_20261208_r2.*`. Restart if gone:
  `.venv\Scripts\python.exe -m research.article15.candle_latency --binance BTCUSDT --hours 132`. Report C.2b.
- Tests after the Binance extension: 305 passed, 0 failed (2026-12-08 09:46 UTC).
- The two `lab.data.l2_recorder` processes seen at 06:20 UTC were no longer running at 08:20 UTC (not part of this
  audit; not touched).

## Waiting for real conditions (group C, report A.1)

US open/cash session 2026-12-08 14:30–21:00 UTC; weekend 12-11 22:00 → 12-13 23:00 UTC; CME policy change 12-12; roll
week 12-14 → 12-18; Christmas Eve short session 12-24 18:15 UTC; reopen 12-27 23:00 UTC; whether Yahoo fills the NaN
bars of 12-08 04:15–04:45 UTC; CME paid data (not bought); Binance latency ≥ 100 candles + weekend (probe running); EGARCH vs GJR-N re-test
on data after 2026-12-02.

## Commands

```
powershell -c "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Select ProcessId,CommandLine"
.venv\Scripts\python.exe -m research.article15.candle_latency --hours 24 --every 60      # only if the probe is gone
.venv\Scripts\python.exe -m research.article15.candle_latency_report --json research/article15/output/latency_snapshot_<stamp>.json
.venv\Scripts\python.exe -c "import os; os.startfile=lambda p: None; from lab.live import presession; presession.main()"
.venv\Scripts\python.exe -m research.article15.verify_dashboard data/raw/live/presession/<run>
.venv\Scripts\python.exe -m pytest -q
```

## Phase status 2026-12-08 11:40 UTC

- Data audit for this phase closed as PARTIAL: per-asset table in `research/asset_data_model_review.md` A.2.
- Binance latency: 12 bounded candles (weekday), 0 errors, 0 revisions; P90+ withheld until ≥ 100 (C.2b).
- Next strategy phase: proposal `research/notes/strategy_proposal_next.md` (volatility-managed BTC long, H1), awaiting
  owner review. Nothing declared, run or downloaded for it. Review `research/notes/strategy_proposal_next_review.md`:
  H1 REJECTED as an alpha test (power ≈ 10 %); H1-R (risk control) proposed; pre-existing funding-timing bug in
  `lab/backtest/daily.py` reported, not fixed.

## H1-R data readiness (2026-12-08 13:00 → 13:15 UTC)

- Owner: H1 (alpha) REJECTED; H1-R (vol targeting as risk control, BTC, cap 1×) approved for data / engineering
  preparation only. No H1-R backtest and no article 16 trial yet.
- Data: raw `data/raw/h1r_pre2021/` (143 files + 70 official CHECKSUM, `manifest.jsonl`), normalised
  `data/processed/h1r_pre2021/`. Report `research/h1r/h1r_data_readiness.md`: 2020 prices + funding VERIFIED; 2019 REST
  PARTIALLY_VERIFIED (warm-up only); mark price not needed, PARTIALLY_VERIFIED / NOT_AVAILABLE before 2019-12-23.
- Funding-timing fix in `lab/backtest/daily.py` (test first, 18 tests in `tests/test_daily_funding.py`); report
  `research/h1r/h1r_funding_audit.md`; article 9 recheck trials T00295–T00297 (effect ≤ 0.002 Sharpe).
- Re-run commands (idempotent; never overwrite): `python -m research.h1r.fetch` (skips existing archive files; API
  pages reused), `python -m research.h1r.fetch --checksums`, `python -m research.h1r.validate`,
  `python -m research.h1r.normalize`. Do NOT re-run `research.h1r.funding_fix_impact` (it logs new trials).
- Blockers / owner decisions:
  - (1) H1-R volatility unit: weekly (recommended) vs monthly, before article 16 is declared.
  - (2) Article 9 `report()` reproducibility assertion now fails by design: keep it as a record, or store new
    results under new trial IDs.
  - (3) E4 needs a daily data + paper-log job (not built).

## Article 16 preregistration, funding-engine audit, E4 collector (2026-12-08, evening)

- Owner decisions applied: H1 rejected as alpha; H1-R = risk control only; BTCUSDT; ≤ 1×; weekly unit; old Article 9
  logs kept (corrected results = T00295–T00297); E4 approved; no orders. The three owner blockers above are closed.
- Funding engines (`research/h1r/h1r_funding_engine_audit.md`):
  - B1 `engine.py`: entry-bar funding was charged before the fill. Fixed test-first. 1,950 of 31,622 saved trades
    affected; ≤ 0.005 R per trial. Not re-run.
  - B2 `stops.py` + `research/article12/run.py`: all 3 daily BTC events were charged to the overnight position.
    Fixed test-first. New trial **T00298** (Sharpe 0.6322 → 0.6334); T00100 untouched.
  - `futures_d1` has no funding (correct).
- Precision (`research/h1r/h1r_funding_precision_audit.md`): BTC ≤ 0.01 %/yr. Not changed. The script had a
  double-count bug found by review; it was fixed and re-run.
- Article 9 corrected record: T00295–T00297 (earlier today), linked to T00082–T00085. No new Article 9 trial,
  because nothing in this task changed `daily.py`.
- Preregistration `research/article16_preregistration.md` v1.1, review in §11. Code: `research/article16/{h1r,run,
  forward}.py`. Tests: `tests/test_article16.py`, `tests/test_h1r_forward.py`, `tests/test_funding_precision.py`.
  Freeze status: see §12 of the prereg and `research/article16/FREEZE.sha256`.
- **The E1b result has NOT been computed.** To run it after the owner signs §12: `python -m research.article16.run`,
  once. It logs one trial.
- E4: `research/article16/run_forward.cmd`. Daily scheduling is suggested in `research/h1r/h1r_forward_collection.md`
  and not registered. Resume = run it again.
- Logs of the failing tests written first: `research/logs/h1r_engine_tests_before_fix_20261208.txt` and
  `research/logs/h1r_review_fixes_tests_before_20261208.txt`.

## Momentum validation + data readiness (2026-12-08 17:10 → 18:30 UTC)

- Summary: `research/notes/research_status_20261209.md`. Momentum: `research/momentum_lookback/report_20261209.md`.
  Data: `research/notes/data_readiness_20261209.md`.
- Trials T00299–T00303 (exploratory) and T00304 (confirmatory, pre-1999 SPX/NDX, raw `data/raw/yahoo/pre1999/`).
  Do NOT re-run `research.momentum_lookback.explore` or `.confirm` (each logs trials).
- 130/65/14/2 unvalidated; no lookback predictive on BTC; pullback vs reversal not distinguished. Dashboard
  parameters unchanged; relabelling the arrows awaits the owner.
- Dashboard fixes test-first: DST-start crash, PWH/PWL by sessions, PWH/PWL vs 15m cross-check (presession.py);
  verifier DST (verify_dashboard.py). Backups of the pre-fix files are in the session scratchpad (untracked files).

## Final readiness (2026-12-08 17:40 → 18:15 UTC)

- **Main document: `research/notes/FINAL_SYSTEM_READINESS_20261209.md`.** Decisions: BTC CONDITIONAL (process-test paper
  only); NQ, ES, GOLD NO-GO.
- Sub-reports: `research/notes/data_source_matrix_20261209.md`, `research/notes/volatility_summary_20261209.md` (trial T00305),
  `research/notes/backtest_summary_20261209.md`.
- Fixes: GOLD weekend σ (`presession.sigma_path` + verifier) and the momentum label "Descriptive, not validated".
- Open (strict xfail): HAR floor (`volatility.py` is pinned by the article 16 hash, so it waits for the owner);
  article 12 stop slippage.
- Tests: 370 passed, 2 xfailed. Article 16 hashes verified unchanged.
- Next: latency report at ≥ 100 Binance candles (after ≈ 2026-12-09 09:00 UTC) and after the 12-12/13 weekend.

## Next steps (highest priority)

0. ≈ 2026-12-09 09:00 UTC (≥ 100 Binance candles): run the latency report, add P90 to C.2b; after the weekend add
   the weekend rows.
1. After 2026-12-08 21:00 UTC (04:00 12-09 Asia/Ho_Chi_Minh): run the latency report, add the US-session rows to
   report C.2 (with candle counts; no P95/P99 claim under ~100 candles); run the dashboard + verifier once and note
   whether the 04:15–04:45 UTC NaN bars were filled.
2. On the dates in group C: re-run the probe (it resumes from the checkpoint) and update C.2 / L.

## Foundation audit + workspace cleanup (2026-12-09 02:20 → 05:30 UTC)

- **Main document: `research/foundation/REPORT.md`** (supersedes FINAL_SYSTEM_READINESS_20261209). Index of active vs
  legacy: `research/INDEX.md`. Legacy moved to `research/legacy/` (54 files; nothing deleted).
- Results: data 0/4 PASS (BTC, GOLD PARTIAL; NQ, ES BLOCKED). Momentum descriptive only on all four (T00306–T00310).
  Volatility: NQ/ES GJR-N validated for daily risk on futures; BTC EWMA PARTIAL (σ too low); GOLD NOT VALIDATED
  (T00311–T00314). Do NOT re-run `research.foundation.momentum.run` / `.null_check` / `research.foundation.volatility.run`
  casually: each logs trials.
- `research/foundation/series.py` fixed after the runs (holiday roll, unclosed bar, cash cut, GOLD post-cutoff flag);
  NQ/ES momentum and volatility runs used the pre-fix loader (REPORT §4 S1).
- Latency probes and L2 recorder found stopped (last polls 2026-12-08 21:02 UTC); not restarted.
- Article 16: hashes verified unchanged; sign-off still pending; E1b not run.


## 2026-12-09 (afternoon): Milestones A/B closeout

- Read `research/foundation/MOMENTUM_VOLATILITY_CLOSEOUT.md` first; levels per purpose in `READINESS_MATRIX.md`.
- Calculation output: `python -m research.foundation.calculate` -> `research/foundation/output/calc/`.
- Trials T00315-T00322 (v1.1). No new trials after the counter-review fixes (see closeout §8).
- Open owner items: weekly manual Yahoo collector pull/merge, Dukascopy download resume, GOLD data-start decision,
  roll-aware rule for futures z14, Article 16 sign-off, L2 recorder and time service (untouched).

## 2026-12-09 (evening): scope revision 2

- **Scope:** BTCUSDT + QQQUSDT active; GOLD (Dukascopy XAUUSD) research-only; ES paused; NQ history only.
- **Trials:** T00323 (Monte Carlo, BTC/NQ/ES trade records), T00324 (QQQUSDT descriptive).
- **Running:** the XAUUSD Dukascopy download (`research/logs/dukascopy_xauusd_20261209.log`). It is a one-off run
  and stops by itself. If it is gone, resume with the command in `research/gold/XAUUSD_RECOVERY.md`, then rerun
  `python -m research.gold.xauusd_audit`.
- **Tests:** 456 passed, 2 xfailed (full suite). After that, `tests/test_foundation_dukascopy.py` got 2 more tests
  (8 passed).
- **Next:**
  - finish the XAUUSD contiguous download, then decide whether to run the foundation volatility/momentum on XAUUSD
    (new trials);
  - QQQUSDT validation is possible from about mid-2027 on forward data.
