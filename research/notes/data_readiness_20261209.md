# Data readiness, 2026-12-09 (written 2026-12-08 17:15 → 17:35 UTC, during the US cash session)

Scope: data integrity of the live dashboard (`lab/live/presession.py`) and the data each asset depends on. Research
only: no orders, no paid data, no commit. Nothing in `data/raw/` or in older reports, trials or outputs was changed.
Earlier state: `research/asset_data_model_review.md` A.0–A.2, C.2, C.2b. The status words below are this report's
own. "VERIFIED" is used only where an independent source exists.

## 1. Status per asset

| asset (source) | status | evidence | remaining blockers |
|---|---|---|---|
| **BTC** (Binance USD-M BTCUSDT, 1d + 15m) | **RESEARCH-READY** (daily and 15m research). Live latency: **NOT_VALIDATED** | Earlier checks still hold: REST matches the official archive, and Bybit/OKX differ by < 1 bp (review C.5). Probe at 17:15 UTC: 521 polls, all HTTP 200, 0 errors, **35** bounded candles. Upper-bound median 3.17 s, max 8.17 s. 0 revisions (39 candles seen twice or more). Clock offset median 3.31 s, round trip median 0.17 s. Dashboard run 1723: UTC day 12-08 excluded (last daily 12-07), running 15m bar 17:15 excluded. All values match the verifier. | **P90+ withheld: 35 < 100 candles.** Condition: ≥ 100 bounded candles (≈ 2026-12-09 09:00 UTC), then the weekend 2026-12-12/13 (the probe runs until ≈ 12-13 20:56 UTC). |
| **GOLD** (Binance XAUUSDT perp) | **REFERENCE-ONLY** | Bars match the Binance archive (review C.5). Dashboard run 1723: day 12-08 excluded, all values match the verifier. The percentile is hidden by rule (228 < 250 forecasts). | The volatility model was chosen on GLD, not on XAUUSDT. XAUUSDT is a USDT perp marked to a composite index, not spot gold. There is < 1 year of history. Condition: ≥ 250 forecasts (percentile), plus a comparison run on XAUUSDT itself. |
| **NQ**: ^NDX daily (momentum, σ) | **RESEARCH-READY** (daily cash index) | Checked against Nasdaq official data 1999–2012 (review B). Run 1723: the open 12-08 cash bar (stamped 14:30 UTC, partial volume 5.8e8) is excluded and the last daily bar is 12-07. The verifier recomputes the same sigma, z and ROC. Cash-session latency so far: 11 candles, upper median 0.02 min, max 1.02 min. | P90+ needs ≥ 100 cash-session candles, which means several sessions. It is a cash index, not the futures contract. |
| **NQ**: MNQ futures via Yahoo (price, ATR, levels) | **REFERENCE-ONLY** (display with warnings, not for stops or entries) | 15m delay 9–11 min (US cash session: 10 candles, upper median 10.0, max 10.0). Closed-bar versions alternate (MNQZ26: 10 of 56 candles had > 1 version, close diff ≤ 0.75). The daily bar disagrees with Yahoo's own 15m bars (section 3). The daily volume is duplicated (12-04 = 12-07 = 4,133,191). | There is no independent CME source (paid, not bought). Group C conditions are in section 5. |
| **ES**: ^GSPC daily | **RESEARCH-READY** (daily cash index) | Checked against FRED 2016–2026 (review B). Run 1723: the open 12-08 bar is excluded. All values match the verifier. | Same as ^NDX. |
| **ES**: MES futures via Yahoo | **REFERENCE-ONLY** | Same facts as MNQ (MESZ26: 6 of 56 candles with > 1 version, ≤ 0.25 pt). The daily volume is duplicated (1,768,163 on 12-04 and 12-07). | Same as MNQ. |
| **ETH / SOL** | **not assessed in this pass** | ETHUSDT processed files exist and older articles 3–9 use them. They are not on the dashboard. | They need their own archive and gap check before any new use. |

No asset is marked VERIFIED for live latency. Futures prices have no independent source.

## 2. Processes and latency (task 1–2)

- At 17:15 UTC, `Get-CimInstance Win32_Process` shows the Yahoo probe as PID 11696 + child 22664
  (`candle_latency --hours 24 --every 60`, started 06:19 UTC) and the Binance probe as PID 10084 + child 17484
  (`--binance BTCUSDT --hours 132`, started 08:56 UTC). Both are alive. Neither was touched.
- Snapshot: `research/article15/output/latency_snapshot_20261208_1715.json` (new file). Yahoo: 4,430 polls, all
  HTTP 200, 0 errors, 0 candles not observed.

| ticker, window | candles | lower median | upper median / max (min) | > 15 min |
|---|---|---|---|---|
| ^NDX, US cash session | 11 (closes 14:45 → 17:15 UTC) | 0.00 | 0.02 / 1.02 | 0 |
| ^GSPC, US cash session | 11 | 0.00 | 0.03 / 0.03 | 0 |
| MNQZ26 / MESZ26, US cash session | 10 each (closes 14:45 → 17:00) | 9.0 | 10.0 / 10.0 | 0 |
| MNQH27 / MESH27, US cash session | 10 each | 9.5 | 10.5 / 11.0 | 0 |
| MESH27, US pre-open | 23 | 10.0 | 11.0 / 15.0 | 1 of 23 (4.3 %) |
| BINANCE:BTCUSDT, weekday | 35 (08:45 → 17:15) | 2.17 s | 3.17 s / 8.17 s | 0 |

What this shows: Yahoo's cash-index 15m candles arrive within about 1 minute of the close, while the futures candles
carry the 10-minute delayed CME feed. One thin-contract candle (MESH27, pre-open) arrived 15 min after its close,
which is exactly the WARNING threshold. P90/P95/P99 are not claimed, because every window has fewer than 100 candles.
The cash session is only partly observed: at the time of the snapshot it was still open until 21:00 UTC.

## 3. Dashboard during the US session (task 3)

Runs: `data/raw/live/presession/20261208_1715` (code before the fixes), `_1720` (after the DST and week fixes) and
`_1723` (after all fixes). In each run the verifier `research.article15.verify_dashboard` agrees on every value it
compares: 80 of 80 match (1715, 1720) and 79 of 79 (1723). The one row left over in 1723 is NQ PWL, which is now
WARNING (see below). The verifier compares VALID rows only, so it lists that row as "only verifier has a value".

Closed-candle checks, each confirmed in the raw files of run 1715:
- ^NDX / ^GSPC daily: the 12-08 bar stamped 09:30 New York is still trading (partial volume). `closed_daily` drops it
  and the last daily bar is 12-07. Momentum, σ and percentile come from bars up to 12-07 only. The verifier uses its
  own date rule and gets identical numbers.
- MNQZ26 / MESZ26 daily: the running 12-08 session bar (00:00 New York stamp) is dropped, so PDH/PDL come from 12-07.
  The Yahoo live row (17:05:37, off-grid) is removed. The 17:00 UTC 15m bar was not closed at the data time and is
  excluded, so the last bar used is 16:45.
- BTC / GOLD: the UTC day 12-08 is excluded (last daily 12-07) and the 17:15 UTC 15m bar is excluded.
- Session H/L: London = 12-08 02:00–05:00 New York, finished. Asia = 12-07 20:00–00:00, finished. H4 swings need the
  confirming bar to have ended. None of these uses the open session.
- **The NaN bars of 2026-12-08 04:15–04:45 UTC have now been filled by Yahoo.** In run 1715, the MNQZ26 and MESZ26
  60d and 5d responses carry complete OHLCV for 04:15, 04:30 and 04:45 (e.g. MNQZ26 04:15 close 26632.25, volume
  14,367). NQ/ES Asia H/L and NQ H4 swing L are therefore shown again (VALID), where they were withheld at 08:21.
  This means **Yahoo back-fills bars after the fact**: a level withheld at one time can appear later with a value.
  That is the correct fail-closed behaviour, but the history the page saw at 08:21 cannot be rebuilt from today's
  responses (the raw 0821 files keep it).

Daily vs intraday consistency (Yahoo, the last 30 complete CME sessions of MNQZ26 and MESZ26; scratch script, raw
files of run 1720):
- Daily high/low vs max/min of the same session's 15m bars: equal in 27 of 30 sessions for each contract. The
  differences are 2026-10-30 (MNQ daily high 381 pt below the 15m high), 2026-11-23 and 2026-11-30 (MNQ daily low 35.5
  and 11.75 pt below), and for MES 2026-10-30, 11-09 and 11-30.
- Daily close vs the last 15m close of the session: different in 24 of 30 sessions (MNQ median |diff| 23.5 pt). The
  daily close also differs from the 15:45–16:00 New York bar in 28 of 30 sessions (median 5.9 pt). The daily close
  is probably a settlement price, but that is not proven without CME data. No dashboard number uses the daily close
  except ATR (true range) and the basis check (WARNING only).

## 4. Bugs found and fixed (test first; failing output logged before each fix)

| # | bug | where | test (`tests/test_presession.py`) | log before fix |
|---|---|---|---|---|
| 1 | **Crash on the US DST start day.** `_session_windows` localises 02:00 New York (London session start) with `tz_localize(NY)`. On 2027-03-14 that time does not exist, so `levels()` raises a ValueError for every market. The whole page fails for 8 days (the function looks back 8 days). Fix: `nonexistent="shift_forward"`, so the session starts 03:00 EDT, the same bars as the research rule `liquidity.session_levels`. | `lab/live/presession.py:366-369` | `test_levels_on_us_dst_start_day`, `test_previous_week_futures_across_dst_start` | `research/logs/presession_dst_week_before_fix_20261209.txt` |
| 2 | **PWH/PWL completeness counted bars instead of sessions.** The check was `len(pw) >= expected`, so a bar on a holiday (or any extra bar) could stand in for a missing session and the week would show VALID. Fix: every expected session date (NYSE calendar for NQ/ES, 7 UTC days for Binance) must be present. The INSUFFICIENT note now lists the missing dates. | `lab/live/presession.py:414-436` | `test_previous_week_missing_session_is_not_hidden_by_a_holiday_bar`; regression guard `test_previous_week_with_holiday_is_complete_with_four_sessions` (Thanksgiving week as Yahoo served it: no Thursday bar, Friday stamped 09:30 New York; passes before and after) | same log as #1 |
| 3 | **PWH/PWL were not cross-checked against the 15m bars** (only PDH/PDL were). Live effect: run 1715 showed **NQ PWL 26768.25 as VALID**, but that value is the 2026-11-30 daily low, and Yahoo's own complete 15m session gives 26780.00. Fix: `daily_intraday_check` now applies the same rule to PWH/PWL over all sessions of the previous week (all must be complete; a difference becomes WARNING with both values; the value shown is never replaced). It takes `now` so it picks the same week as `levels`. Run 1723: NQ PWL is WARNING; ES PWH/PWL and NQ PWH are VALID. | `lab/live/presession.py:494-525`, caller `:697` | `test_previous_week_daily_vs_15m_disagreement_is_flagged` | `research/logs/presession_pw_crosscheck_before_fix_20261209.txt` |
| 4 | Deprecated `DatetimeIndex.dayofweek` replaced by `day_of_week`. No change in behaviour. | `lab/signals/entry.py:17` | existing `test_previous_week_on_monday_is_the_week_just_finished`, `tests/test_entry.py` | (warning only) |

Tests: `pytest -q -W error::DeprecationWarning tests/test_presession.py tests/test_entry.py tests/test_checks.py`
gives **35 passed, 0 failed**. The full suite was not run (another worker owns it). Backups of the three edited files
from before the edits are in the session scratchpad. `presession.py`, `entry.py` and `test_presession.py` are
untracked in git.

Found, not fixed (recorded):
- `research/article15/verify_dashboard.py:170-171` has the same DST localisation as bug #1. It will raise (loudly, not
  silently) between 2027-03-14 and 03-21. Fix it before then, with its own test.
- The verifier does not check week completeness or the daily-vs-15m disagreement. It recomputes values and compares
  only VALID rows.
- Duplicate daily timestamps: `frame_problems` marks the ATR block INSUFFICIENT, but `levels()` does not check
  duplicates itself. A duplicated daily row does not change a max or min, so the risk is low.
- Yahoo daily futures volume is still duplicated across sessions. It is not used: the roll rule takes its volume from
  15m bars.

## 5. What the dashboard can be trusted for now

- **Trust:** BTC and GOLD momentum, σ, PDH/PDL/PWH/PWL and session levels (Binance REST = archive; closed bars only;
  independently recomputed). Also NQ/ES momentum, σ and percentile from the cash index (closed sessions only;
  independently recomputed; GJR refit within 9e-5 relative).
- **Reference only:** every NQ/ES futures number (price, ATR, PDH/PDL, PWH/PWL, Asia/London H/L, H4 swings). These
  come from a single Yahoo source with a 10-minute delay, alternating bar versions, back-filled bars and
  daily-vs-15m disagreements. The page flags what it can detect. It cannot detect a wrong but complete Yahoo bar.
- **Never:** σ as a loss bound (tail calibration FAILED, review I). Anything as an order trigger (the page is
  descriptive).

Remaining group C conditions (unchanged unless noted):

| item | condition |
|---|---|
| Yahoo cash-session latency, P90+ | ≥ 100 US-session candles per ticker (≈ 4 more full sessions); rerun the report after 21:00 UTC each day |
| Binance P90+ / weekend | ≥ 100 candles (≈ 2026-12-09 09:00 UTC); weekend 2026-12-12 00:00 → 12-13 23:59 UTC |
| CME delayed-data policy change | 2026-12-12 |
| Roll Z26 → H27 (volume crossover, `choose_contract`) | 2026-12-14 → 12-18 (Z26 last trade day 12-18) |
| Christmas Eve early close | 2026-12-24 18:15 UTC; reopen 2026-12-27 23:00 UTC; CME entries after 2026-12-22 are PROVISIONAL until re-read |
| US DST start (fixes #1, #2 live) | 2027-03-14; the verifier must be fixed first |
| Yahoo back-fill of NaN bars | **resolved for 2026-12-08 04:15–04:45 UTC: filled by 17:15 UTC** |
| Futures price truth (versions, daily vs 15m, settlement close) | needs CME data (paid, not bought) |
| EGARCH-N vs GJR-N re-test | months of data after 2026-12-02 |
