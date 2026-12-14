# E4 forward collection — article 16 / H1-R (BTCUSDT USD-M)

Approved by the owner on 2026-12-08. **No orders, no API key, no account access**: only the public endpoints
`/fapi/v1/klines` and `/fapi/v1/fundingRate`. Code: `research/article16/forward.py`. Tests:
`tests/test_h1r_forward.py`.

## What one run does

1. **Collect.** For each closed UTC day from 2026-12-03 that has no COMPLETE record (at most 60 per run), it fetches:
   - the 1d kline;
   - the 96 × 15m klines;
   - the day's funding events.

   Every HTTP response is appended verbatim to `data/raw/live/h1r_forward/responses.jsonl`, with the retrieval time
   (UTC), endpoint, parameters, status, error and SHA256 of the body.
2. **Validate (fail closed).** A day is COMPLETE only if all of these hold:
   - exactly one 1d bar;
   - 96 contiguous 15m bars;
   - the 1d OHLC equals the 15m aggregate;
   - a full funding schedule with finite rates. The interval h (1, 2, 4 or 8 h) is read from the day's own events and
     recorded as `funding_interval_h`. The first event is at 00:00, and all 24/h events are ≤ 1 s after their hour.

   Otherwise an INCOMPLETE record with the reasons is appended to `days.jsonl`. Nothing is filled, and the day is
   retried on the next run.
3. **Revisions.** The last 3 COMPLETE days are fetched again. Any difference is appended as a `revision` record. The
   first COMPLETE record stays the one used.
4. **Paper ledger** (`research/article16/output/forward_paper.csv`):
   - Rewritten each run from the raw records and labelled `SIMULATED PAPER - NOT A TRADE`.
   - Contains the H1-R weight (preregistered rule) and the 0.79 benchmark, run through `lab.backtest.daily.run_daily`:
     fee 0.05 %, slippage 0.01 %, real funding events paid by the position held at fundingTime.
   - It stops at the first day that is not COMPLETE and resumes when that day becomes COMPLETE.

## Safety properties (tested)

| property | how | test |
|---|---|---|
| idempotent, no duplicate day | skips days with a COMPLETE record | `test_collects_closed_utc_days_only_and_is_idempotent` |
| UTC day boundary | only days ended before `now` (UTC) | `test_utc_boundary_day_ends_at_midnight_utc` |
| missing data not filled | INCOMPLETE + retry | `test_missing_15m_bar_is_incomplete_not_filled_and_retried` |
| funding schedule / NaN rate | INCOMPLETE | `test_funding_events_must_match_the_8h_schedule` |
| interval not hard-coded | 4 h day accepted, gaps rejected | `test_funding_interval_is_read_from_the_events_not_hard_coded` |
| API failure | error response saved, run stops, exit code 1 | `test_api_failure_records_the_error_and_resumes_after_restart` |
| restart-safe | state is only the append-only files; a cut last line is ignored and closed before the next write | same + `test_a_truncated_last_line_is_ignored`, `test_a_record_after_a_truncated_line_is_not_lost` |
| no two runs at once | exclusive lock file, cleared if older than 2 h | `test_a_running_lock_blocks_and_a_stale_lock_is_cleared` |
| revisions kept | appended, original kept | `test_revision_is_appended_and_the_original_kept` |
| paper halts at a gap | ledger stops at the first non-COMPLETE day | `test_paper_ledger_uses_complete_days_and_halts_at_a_gap` |

## Known limits

- If Binance changes BTCUSDT's funding interval, the day of the change is INCOMPLETE (two intervals in one day),
  and the paper ledger halts there. Later days with the new interval are COMPLETE. Resuming the ledger past the
  change day needs a dated owner note here (preregistration §5).
- 1d bars and 15m bars use the last price. The mark price is not used (H1-R has no stop or liquidation path).
- The EWMA history before 2026-12-03 comes from the processed files and includes the holdout period (E3), as a seed
  only. This is stated in the preregistration.
- No E4 statistic is computed before 52 complete weeks (preregistration §5).

## How to run and resume

- Once, by hand: `research\article16\run_forward.cmd` (appends to `research\article16\output\forward_run.log`).
- Daily (suggested; not registered automatically):
  `schtasks /Create /TN "H1R forward" /SC DAILY /ST 08:15 /TR "\"C:\Users\THINKPAD\Documents\Quant trading\research\article16\run_forward.cmd\""`
  This is 01:15 UTC on a Vietnam clock (UTC+7), after the day's close and the 00:00 funding.
- **Resume after any stop** (crash, PC off, network down): run it again. Missed days are fetched in order, up to 60
  per run.
