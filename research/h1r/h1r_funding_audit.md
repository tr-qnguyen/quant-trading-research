# Funding-timing audit of `lab/backtest/daily.run_daily` (2026-12-08)

Status: **FIXED and tested.** Effect on article 9 is measured and negligible (≤ 0.002 Sharpe, ≤ 0.074 %/yr);
no article 9 conclusion changes. Independent code review: see §7.

## 1. The original bug

`lab/backtest/daily.py` before the fix (copy kept outside the repo only for the comparison; the old logic is
rebuilt inside `research/h1r/funding_fix_impact.py` → `old_funding`):

```python
fund = funding.rate.groupby(funding.index.floor("D")).sum().reindex(d.index).fillna(0.0)
out["funding"] = w * fund          # every event stamped on day d charged at the NEW weight w_d
```

Timing in the model:
- the weight decided at the close of day d−1 is held on day d and executed at the open of day d;
- for a 24/7 market, that open is 00:00 UTC;
- Binance BTCUSDT funding is settled at 00:00, 08:00 and 16:00 UTC, stamped 0–45 ms after the hour
  (`research/h1r/output/data_validation.json`: "ms after the hour: max 45").

An order based on the 00:00 close can only be sent after that close is known. Binance serves the closed candle 1–8 s
after the close (`research/asset_data_model_review.md` C.2b). The position held at the 00:00 funding is therefore
the **old** weight w_{d−1}. SPEC §4 says funding is charged "chỉ khi đang giữ vị thế tại thời điểm đó" (only on the
position held at that moment). The old code charged one of the three daily events at the wrong weight.

## 2. Failing tests before the fix (test first)

`tests/test_daily_funding.py` was written before any code change. Run on the old code:
**8 failed, 3 passed** (saved: `research/logs/h1r_funding_tests_before_fix_20261208.txt`).

| test | before fix | why |
|---|---|---|
| funding at the rebalance timestamp (00:00:00.000) → old position | FAIL | charged at the new weight |
| funding a few ms after midnight → old position | FAIL | same |
| funding immediately before the rebalance (23:59:59, previous day) | pass | correct before too |
| funding after the rebalance (08:00, and exactly open + exec_delay) → new position | FAIL | the 00:00 part and the new `exec_delay` setting |
| short receives; long → short switch uses the right side per event | FAIL | 00:00 event on the wrong side |
| unchanged position pays the same before / after | pass | the bug only matters when w changes |
| position increase / decrease (00:00 event uses the old size) | FAIL | |
| no position before the start day → no 00:00 funding on day 1 | FAIL | charged the first weight |
| missing funding is visible, not filled (`funding_events` = 0) | FAIL | the column did not exist; a missing day was silently 0 |
| several events in one day, each at its own position | FAIL | |
| later decisions do not change earlier days (no look-ahead) | pass | |

After the fix: **11 passed**. One of the 8 failures ("after the rebalance") failed on the old code only because
`CFG["exec_delay"]` did not exist, not on the logic itself; the other 7 failed on the wrong charge. Added after the
review: 1 ms before the execution moment (old position), events outside the simulated days (ignored), and the 7 input
checks above. **Total now 18 tests in `tests/test_daily_funding.py`, all pass.** The existing `tests/test_momentum.py` (4, including the hand-computed `run_daily` test
with 08:00 / 16:00 funding) still passes unchanged.

## 3. Corrected accounting convention

- **Execution moment:** `CFG["exec_delay"] = "1min"`. The new weight is in place at day open + 1 min.
  - The result is identical for any delay between ≈ 45 ms (the largest stamp offset seen) and 8 h (the next event).
  - The value is therefore not a fitted parameter. It only marks "after the close is known".
- **Funding event at time τ on day D:**
  - τ < D + exec_delay → paid by w_{D−1}, the old weight. This includes the 00:00 event at 00:00:00.000 exactly
    and when stamped a few ms later.
  - τ ≥ D + exec_delay → paid by w_D.
- **First simulated day:** the old weight is 0 (nothing is held before the start). This matches the existing
  turnover rule `w.shift(1, fill_value=0)`.
- **Ambiguity, stated rather than chosen silently:**
  - If an event were stamped after D + exec_delay but before the real fill, the code would charge the new weight.
  - No such event exists in BTCUSDT data: every event sits within 45 ms of 00/08/16 h.
  - A symbol with a 4 h or 1 h funding interval is handled the same way. Its 04:00 and 20:00 events are after
    execution.
- **Missing funding:** a day with no event in the input gets funding 0 and `funding_events = 0`. The zero is visible
  and can be audited, and nothing is filled. In the article 9 data (2022-02 → 2025-12-02) there are 0 such days for
  BTC, ETH and SOL.
- **Input checks added after the independent review (§7), tests first, 5 failed before:**
  - `run_daily` now raises `ValueError` on a funding index that is not UTC, on duplicate funding timestamps, on a NaN
    rate, and on `exec_delay` outside [0, 1 h). 1 h is the shortest Binance funding interval.
  - It also raises on a gap in the daily bars: a missing day has no known position.
  - Before, all of these were silently mis-charged.
  - Article 9's BTC, ETH and SOL data pass every check. After the checks, the corrected results were re-verified
    bit-for-bit against `funding_fix_impact.csv` without logging new trials.
- **Unchanged:** gross return, cost, turnover, `worst_intraday`, `liquidated` and the timing of weights.
  - One column was added at the end: `funding_events`.

## 4. Article 9 before / after (same data, forecasts and weights; trials T00295–T00297)

`python -m research.h1r.funding_fix_impact` → `research/h1r/output/funding_fix_impact.{csv,json}`. The "old" columns
reproduce the published article 9 table (BTC vol-target 0.631 / B&H 0.551 / momentum 0.431).

| coin — arm | Sharpe old → new | CAGR old → new | max DD old → new | funding paid old → new | Δ funding / yr |
|---|---|---|---|---|---|
| BTC — momentum | 0.4306 → 0.4299 | 8.49 % → 8.47 % | −34.02 % → −34.05 % | 10.05 % → 10.12 % | +0.019 % |
| BTC — vol-target long | 0.6306 → 0.6305 | 17.61 % → 17.60 % | −45.74 % → −45.73 % | 20.78 % → 20.79 % | +0.003 % |
| BTC — buy & hold | 0.5512 → 0.5512 | 16.36 % → 16.36 % | unchanged | 28.20 % → 28.21 % | +0.001 % |
| ETH — momentum | 0.2887 → 0.2899 | 4.27 % → 4.31 % | −38.65 % → −38.58 % | 7.70 % → 7.57 % | −0.033 % |
| ETH — vol-target long | 0.4091 → 0.4092 | 8.76 % → 8.77 % | unchanged | 16.82 % → 16.81 % | −0.003 % |
| SOL — momentum | 0.3862 → 0.3842 | 7.00 % → 6.95 % | −40.42 % → −40.38 % | 12.22 % → 12.41 % | +0.050 % |
| SOL — vol-target long | 0.6996 → 0.7017 | 20.04 % → 20.13 % | −45.12 % → −44.97 % | 1.78 % → 1.49 % | −0.074 % |

Notes on the comparison:
- IS/OOS Sharpe changes are ≤ 0.006, and the largest daily difference is 0.21 % of equity (SOL).
- The weighted arms differ on every day, because w changes daily.
- Buy & hold differs on exactly 1 day: the first day, where the 00:00 funding is no longer charged to a position
  that did not exist yet.

Effect on the article 9 tests:
- Sharpe moves by ≤ 0.002, against bootstrap CI widths of about ±1.4 (article 9 report).
- The published p-values (0.367 / 0.527 after Holm) were not recomputed. The change is two orders of magnitude
  smaller than their uncertainty.
- Conclusion unchanged: no edge.

## 5. Remaining limitations (not fixed: outside this change)

1. Funding is charged as weight × rate, i.e. a fraction of equity at the open.
   - Binance charges rate × position notional at the mark price at fundingTime.
   - The intraday price drift between the open and the 08:00 / 16:00 events is ignored, along with mark − last.
   - The error is second order: the rate is ≈ 1e−4, times the drift.
2. Turnover ignores weight drift within the day (`daily.py`: `|w_t − w_{t−1}|`), unchanged.
3. `research/article9/run.py report()` asserts that a fresh run equals the saved trade logs of T00082–T00085.
   - With the corrected funding and the new column, that assertion now fails, as expected.
   - The saved logs keep the old accounting (not overwritten).
   - T00295–T00297 hold the corrected numbers.
   - Article 9's code and outputs were not modified.
4. Article 12 / 13 / 14 use other engines (`lab/backtest/engine.py`, `futures_d1.py`) that were not part of this
   audit.

## 6. Files

- Changed: `lab/backtest/daily.py` (docstring, `CFG["exec_delay"]`, funding per event, `funding_events`).
- Added:
  - `tests/test_daily_funding.py`
  - `research/h1r/funding_fix_impact.py`
  - `research/h1r/output/funding_fix_impact.{csv,json}`
  - `research/logs/h1r_funding_tests_before_fix_20261208.txt`
  - trials T00295–T00297 (strategy `a9_funding_fix_recheck`).

## 7. Independent review (subagent, read-only, 2026-12-08)

| finding | verdict | action |
|---|---|---|
| core timing: 00:00:00.000, +3 ms, 23:59:59, ≥ +1 min, start day, shorts, several events, unsorted index | OK, checked on synthetic data | none |
| no look-ahead; `weight`, `asset_ret`, `gross`, `cost`, `worst_intraday`, `liquidated` identical to the HEAD code on real BTC data | OK | none |
| the "old" reconstruction equals the HEAD funding exactly; buy & hold's single changed day is 2022-02-01 (its 00:00:00.010 event, now 0) | OK | none |
| duplicates charged twice, NaN rate counted as an event, a non-UTC index silently dropped, daily gaps; all pre-existing | RISK | **fixed: now raise** (§3) |
| `exec_delay` unbounded (at 8 h the 08:00 event would flip) | RISK | **fixed: must be < 1 h** |
| one "before" failure was a KeyError, not logic | TEST-GAP | stated in §2 |
| missing tests: boundary −1 ms, out-of-range events, bad input | TEST-GAP | **added** |
| weight × rate instead of rate × mark notional (SPEC §4) | RISK, ≈ 1e−5 per event | documented (§5.1), not changed |
| article 9 `report()` assertion will fail | expected | **owner decision needed** (§5.3): keep it failing as a record, or save new article 9 results under new trial IDs; old trial files are never overwritten |

## 8. Full test suite

2026-12-08 ≈ 13:30 UTC: `pytest -q` **323 passed, 0 failed** (305 before + 18 in `tests/test_daily_funding.py`).
