# Funding-engine audit — all backtest engines (2026-12-08)

The `daily.py` fix (`research/h1r/h1r_funding_audit.md`) did not fix other engines automatically, so each engine was
traced separately. **Status: 2 more timing bugs found and fixed test-first; impact measured; no published conclusion
changes.** Independent review: §6.

## 1. Engines and their funding sequence

| engine | used by | decision → execution | funding rule before | verdict |
|---|---|---|---|---|
| `lab/backtest/daily.py` `run_daily` | article 9; H1-R | close d−1 → open d | all events of day d at w_d | **bug, fixed earlier today** (`h1r_funding_audit.md`) |
| `lab/backtest/engine.py` `run_backtest` (M15 setups) | articles 1–4 (ICT, T00001–T00077), research/run_backtest.py, article 13 BTC layer (mtf_momentum) | close of signal bar t → open of bar t+1 | held if entry bar open ≤ fundingTime < exit bar close | **bug B1: fixed** |
| `lab/backtest/stops.py` `run_risk_stops` (daily, fixed-risk stop) | article 12 (NQ, ES, BTC); `lab/live/daily.py` (carry 0) | close d−1 → open d | the whole day's carry `cl[d]` on the position held overnight into open d | **bug B2 for BTC funding: fixed** (CFD overnight financing for NQ/ES is correct as is) |
| `lab/backtest/futures_d1.py` | article 13 CME futures | close d → open d+1 | no funding | **correct**: CME futures have no funding; carry is in the price |
| article 14 | event study, GROSS returns, no position accounting | — | none | not applicable |

## 2. Bug B1 — `engine.py`: funding charged before the entry fill

**Sequence.** A setup is decided at the close of bar t. The entry fills at the open of bar t+1, after the close is
known, so a few seconds in. When bar t+1 opens at 00:00, 08:00 or 16:00 UTC, the funding stamped there (0–45 ms
after the hour) is settled before the position exists.

**Old code.** `held = (f_time >= idx_ns[k]) & ...` charged that event anyway. The existing test only used an entry
at 00:15 and so never met the boundary.

**Fix.**
- `held = (f_time >= idx_ns[k] + exec_delay) & (f_time < idx_ns[j] + BAR)`, with `exec_delay` = 1 min by default and
  bounded to [0, 15 min).
- The exit side is unchanged and stated in the docstring. An exit inside the exit bar, or at its gapped open, counts
  as after that bar's funding. For a resting stop filled at a gapped open, the true order of fill and funding is
  unknown at ms resolution, so the conservative "held" is kept.

**Tests first** (`research/logs/h1r_engine_tests_before_fix_20261208.txt`):
`test_funding_at_the_entry_bar_open_is_not_paid_by_a_position_not_yet_filled` and
`test_funding_exec_delay_is_bounded` failed before and pass after. The existing interval-change test is unchanged and
passes.

**Impact**, from all 93 saved trade logs with `qty` and `funding`; read-only (`research/h1r/engine_fix_impact.py` →
`research/h1r/output/engine_fix_impact.{csv,json}`):
- 31,622 trades, of which **1,950 are affected (6.2 %)**, all in `ict_fvg` (articles 1–4).
- `mtf_momentum` enters at 09:30 New York, never at a funding hour, so 0 trades are affected.
- The correction removes one funding event: ΔR = side × rate × qty × mark / risk.

| measure | value |
|---|---|
| largest change of a trial's mean net R | **+0.0049 R** (T00009 / T00011) |
| largest change of one trade | 0.38 R (a very tight stop, so notional ≫ risk) |
| sign | mostly positive: longs no longer pay a positive rate they did not owe |

Articles 1–4 concluded "no edge", with Holm p ≥ 0.65 and CIs about ±0.05 R wide. A shift of at most 0.005 R does not
change any conclusion. The ICT trials are therefore **not re-run**; the per-trade correction is exact in R. Path
effects through compounding position sizes are second order and are not re-simulated. This is stated here instead
of creating 73 new trials.
- The 93 logs include the holdout trials T00167–T00170. Without them the largest per-trial change is the same
  (T00009 / T00011 are development trials). They were only re-read to measure the fix; no strategy decision uses them.

## 3. Bug B2 — `stops.py` (article 12 BTC): all three events charged to the overnight position

**Sequence.**
- The carry for day d was `|q| × close_{d−1} × cl[d]`, where `cl[d]` = the sum of the 00:00, 08:00 and 16:00 rates
  (`research/article12/run.py` `inputs`). It was charged to the position held into the open.
- A position closed at the open (signal exit, or stop gap) still paid the 08:00 and 16:00 funding of a day it no
  longer held.
- A position opened at the open did not pay them.

**Fix.**
- `stops.split_funding` separates events before open + 1 min (overnight) from those after.
- `run_risk_stops(..., carry_long_intraday, carry_short_intraday)` charges the later events on the position held
  after the open's exits and entries, valued at the open.
- `research/article12/run.py` passes the split for BTC. NQ/ES pass 0 intraday, so their results are unchanged.
- Stated convention: a position stopped out *intraday* still pays that day's 08/16 events. Daily bars do not show
  whether the stop came before them.

**Tests first:** split, exit at the open, entry at the open, short receives.
- Before the fix they failed at import (`split_funding` missing).
- One test's setup was wrong as written (`[1,1,0,0]` exits on day 3, not day 2). It was corrected to `[1,0,0,0]`;
  the code's answer for the original setup was correct. This is recorded in the log file.

**Impact.** Article 12 BTC was re-run with the old and the new funding inputs and the same engine otherwise:
**new trial T00298** (`a12_funding_fix_recheck`), linked to T00100. T00100 and its files are untouched.

| | old funding | new funding |
|---|---|---|
| Sharpe | 0.6322 | 0.6334 |
| CAGR | 7.918 % | 7.935 % |
| max DD | −16.35 % | −16.32 % |
| mean R (82 trades) | 0.1670 | 0.1673 |
| financing paid | 5.73 % | 5.67 % |

- "Old" here reproduces T00100 to 0.0005 Sharpe (T00100: 0.6316).
- The remaining gap comes from the GARCH estimator, which was upgraded to grid+pattern-v2 after T00100 (review F.3),
  not from funding. **Verified** by the reviewer: the old funding with `estimator="grid-v1"` reproduces the saved
  T00100 parquet exactly (max difference 0.0; Sharpe 0.6316402524).
- T00298's params do not record the estimator version (grid+pattern-v2). Compare its new Sharpe with its own
  "old" (0.6322), not with T00100. The trial row is not edited; this note is the correction.
- `gross`, `cost` and `leverage` change slightly: equity, and therefore size, follows the funding path.
- Article 12's conclusion (BTC Sharpe 0.63 vs buy & hold, p not significant) is unchanged.

## 4. Other checks per engine

| check | daily.py | engine.py | stops.py |
|---|---|---|---|
| UTC handling | raises on a non-UTC index | int64 ns comparison (UTC-aware data) | `split_funding` raises on a non-UTC index |
| duplicate / NaN funding | raises | NaN rate → NaN pnl (loud); duplicates not checked (none in data) | raises (split) |
| missing mark price | not used (weight × rate) | SPEC §9 fallback: mark 15m open, owner-approved | not used (valued at close / open) |
| fees vs position timestamps | fee at the open on \|Δw\| | entry / exit fills | at the open / stop |
| funding interval change (8 h → 4 h) | per real event | per real event (test) | per real event (split by time) |

## 5. Files

- Changed:
  - `lab/backtest/engine.py` (`exec_delay`, docstring)
  - `lab/backtest/stops.py` (`split_funding`, intraday carry)
  - `research/article12/run.py` (`inputs` / `simulate`)
- Added:
  - tests in `tests/test_backtest.py` (+2) and `tests/test_stops.py` (+4)
  - `research/h1r/engine_fix_impact.py` and its output
  - trial T00298
  - `research/logs/h1r_engine_tests_before_fix_20261208.txt`

## 6. Independent review (2026-12-08, read-only subagent)

| # | finding | tag | action |
|---|---|---|---|
| 1 | `engine.py` sequence after the fix | OK | — |
| 2 | no other engine or caller with its own copy of the bug; `futures_d1` correct | OK | — |
| 3 | `stops.py` traced for overnight, exit / flip / entry at open, first day, intraday stop, short sign, NQ/ES | OK | — |
| 4 | `split_funding` did not bound `exec_delay`; days without funding become 0 silently; NaN carry not checked | RISK | bound added test-first; the other two are older behaviour, noted |
| 5 | impact script sign and trial→symbol mapping | OK | — |
| 6 | impact scan includes holdout trials T00167–T00170 | RISK | stated in §2 |
| 7 | T00100 vs T00298 "old" gap = estimator version (verified) | OK / RISK | stated in §3 |
| 8 | `funding_precision.py` counted day d−1's move twice for the 00:00 event | **BUG** | fixed test-first (`tests/test_funding_precision.py`); re-run; `h1r_funding_precision_audit.md` corrected |
| 9–10 | missing tests: flip / intraday stop / gap stop with intraday funding; short overnight; inclusive edge at entry + delay; exit-bar convention; mark fallback | TEST-GAP | the `split_funding` bound test was added; the rest are listed here as open |

Not checked by the reviewer: `crypto-perp-lab/`, and articles 1–3 re-run under the new engine (not re-run, §2).
