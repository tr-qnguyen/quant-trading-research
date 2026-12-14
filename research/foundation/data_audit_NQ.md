# Data audit: NQ (2026-12-09, written 02:55 → 03:45 UTC)

Numbers come from `python -m research.foundation.data_audit --section nq` (plus sections `fred`, `contracts` and
`loader`; full output in `research/foundation/output/data_audit_output.txt`) and from the latency snapshot
`research/foundation/output/latency_snapshot_20261209.json`. Holdout cutoff 2025-12-03 00:00 UTC (opened once on
2026-12-07, no longer clean). Post-cutoff rows are counted separately and were used for quality counts only.

## 1. Instrument identity: four different things

| series | what it is | provider / doc | used where | can validate futures execution? |
|---|---|---|---|---|
| **MNQ single contract** (MNQZ26.CME now, MNQH27.CME next) | CME Micro E-mini Nasdaq-100 futures, one expiry. **This is the traded instrument.** | Yahoo chart API `query1.finance.yahoo.com/v8/finance/chart/MNQZ26.CME` (unofficial, no SLA, 10-min delayed CME feed). Contract specs read from cmegroup.com (`data/raw/cme/`). | dashboard price, ATR, levels (`presession.py`) | only partly (single source, see §4) |
| **NQ=F / MNQ=F** | Yahoo front-month continuous, **not back-adjusted**, switches contract on expiry (§6) | Yahoo, `instrumentType FUTURE` | `series.LOADERS["NQ_FUT"]`, nothing on the dashboard | no: it is a stitched series, not one tradable contract |
| **^NDX** | Nasdaq-100 **cash index**: no carry, no roll, no Globex hours | Yahoo; checked against Nasdaq official HistoryData and FRED | research articles, dashboard momentum/σ, `LOADERS["NQ_CASH"]` | **never** |
| QQQ ETF | ETF on the index | Yahoo | earlier articles only | never |

^NDX results apply to NQ futures only up to the basis and the trading-hours difference. Nothing below transfers a cash
result to the futures contract.

## 2. Clock and candle conventions

- ^NDX daily: stamped 09:30 New York. Processed `close_time` = 16:00 NY → UTC (`lab/data/qqq._close_time`). NYSE
  calendar.
- NQ=F daily: Yahoo stamp 00:00 NY on 6,620 rows, **09:30 NY on 40 rows and 07:20 NY on 4 rows**. All 44 are early-close
  or holiday-adjacent sessions (e.g. 2004-11-26, every 07-03, 11-24/29, 12-24 from 2006 to 2026-11-27). The session date
  is the NY date in every case. The loader sets `close_time` = 17:00 NY of that date. CME session = 18:00 NY of the
  previous day → 17:00 NY, with a daily halt 17:00–18:00 NY.
- Intraday: Yahoo stamps are bar **open** times in UTC. The live row (off-grid, at the data time) is removed before any
  count.
- Closed-candle rule: a daily futures bar is closed only after 17:00 NY of its session. A 15m bar is closed at
  open + 15 min. Yahoo then delivers it ≈ 10 min later (§5).

## 3. Coverage

| series | first → last | rows | pre-cutoff | post-cutoff |
|---|---|---|---|---|
| ^NDX 1d (processed) | 1999-01-04 → 2026-12-04 | 7,024 | 6,771 | 253 |
| NQ=F 1d (raw `agent1_20261209`) | 2000-09-18 → 2026-12-08 (running bar, see defect D1) | 6,664 (43 NaN) | 6,409 | 255 |
| NQ=F 1h | 2024-07-18 → 2026-12-08 17:00 | 13,717 non-NaN (3,655 NaN placeholders) | 7,903 | 5,814 |
| NQ=F 15m | 2026-09-29 → 2026-12-08 17:30 | 4,504 non-NaN | 0 | 4,504 |
| NQ=F 5m (new, `data/raw/yahoo/reset_20261209/`) | 2026-09-29 → 2026-12-09 02:45 | 13,534 non-NaN | 0 | 13,534 |
| MNQ single contract | daily 6 months and 15m 60 days per dashboard run (`data/raw/live/presession/<run>/`) | — | 0 | all |
| expired contracts (NQZ25, NQH26, NQU26, NQZ24, MNQZ25, MNQU26 `.CME`) | **HTTP 404 "No data found, symbol may be delisted"** (fetched 2026-12-09 02:55 UTC) | 0 | — | — |

So no free source gives contract-level history. All 5m/15m futures data and all single-contract data lie after the
cutoff.

## 4. Validation results

**^NDX (cash)**
- vs Nasdaq official HistoryData (indexes.nasdaqomx.com, raw `data/raw/nasdaq/`): 3,521 common dates 1999–2012,
  \|rel diff\| > 1e-4 on **10**, max 0.25 %. 1 official date is missing in Yahoo.
- vs FRED NASDAQ100: 7,023 dates, \|rel diff\| > 1e-4 on 511, all but 2 before 2010. Max 2.4 % on 2001-09-26. FRED is
  the wrong side for 2001–2005 (review section L). Since 2010 only 2 dates differ.
- Revisions: `NDX_chart_2026-12-03.json` vs `NDX_since1999_1d.json` (fetched 2026-12-08): 7,021 dates, **0 changed**.
- Outliers > 8σ: 2020-03-16 (−13.0 %, z −8.2; NQ=F −11.5 %) and 2025-04-09 (+11.4 %, z +8.3; NQ=F +11.2 %). Both are real
  market events, confirmed by the futures series.
- 0 duplicates, 0 NaN, 0 invalid OHLC in the processed file.

**NQ=F daily (Yahoo continuous)**
- 43 NaN rows (e.g. 2000-11-23, 2000-12-25, 2001-01-01: holidays) and 54 zero/NaN-volume rows.
- **Invalid OHLC: 16 rows with high < max(open, close), 8 rows with low > min(open, close)**, all 2000–2011. Examples:
  2003-06-20 high 1238.0 < close 1238.08; 2010-03-19 high 1952.0 < close 1955.83; 2008-03-18 high 1707.25 < close
  1764.75; 2001-09-21 low 1104.0 > close 1092.52. Many fall on expiry Fridays, and their closes are off the 0.25 tick
  (e.g. 1238.08, 1955.83). That fits a settlement/SOQ value written into the close field. It is not proven without CME
  data.
- Calendar vs ^NDX (2000-09-18 → 2026-12-04): cash sessions missing in futures: **2** (2016-10-10, 2016-11-11). Futures
  dates that are not cash sessions: 28.
- Outliers > 8σ on the loader returns: 0.
- MNQ=F vs NQ=F 5m close (60 d): 13,532 common bars, equal on 2,651, max \|diff\| 9.75 pt (2026-11-10 13:25 UTC). These
  are two separately traded order books, so the micro needs its own data.

**Intraday NQ=F (missing bars vs the CME schedule in `lab.live.checks`)**
- 1h: 572 of 14,289 expected (4.00 %) missing. 337 fall on non-NYSE trade dates. The other 235 form 33 runs, among
  them **6-hour holes in the US cash session on quarterly expiry days**: 2024-09-20 14:00, 2024-12-20 15:00, 2025-03-21
  14:00 and 2025-06-20 14:00 UTC (6 bars each). After the expiring contract stops at 09:30 NY, the continuous series
  prints nothing until the next session. There are also Sunday-open holes (2025-07-13, 2025-09-21, 2025-10-05 22:00 UTC,
  6 bars each) and 19-bar Thanksgiving holes (2024-11-28, 2025-11-27, 2026-11-26 23:00 UTC). Before 2025-12-30 the CME
  holiday table is not loaded, so holiday half-days there count as missing.
- 15m: 119 of 4,623 (2.57 %). Outside holidays: 2026-11-05 17:15 UTC (5 bars, cash session) and 2026-11-26 23:00 UTC
  (62 bars, Thanksgiving evening → Friday 14:30 UTC). For the second run, `cme_calendar` says Globex reopened 17:00 CT
  Thursday. Yahoo has no bars until 14:30 UTC Friday. Which side is wrong is **unresolved** (no CME data).
- 5m: 425 of 13,959 (3.04 %). The 00:00 New York bar is missing on almost every day (e.g. 2026-09-30, 10-01 … 04:00
  UTC; 05:00 UTC after the DST change): a Yahoo 5m artefact.
- Consistency: the 15m file (fetched 2026-12-08 17:54 UTC) and the 5m file aggregated to 15m (fetched 2026-12-09 02:55
  UTC) agree on **all 4,444** common complete bars.
- 0 invalid OHLC and 0 duplicates in the intraday files.

**MNQ single contract (dashboard, run `20261208_1800`)**
- Daily bar vs the same session rebuilt from 15m, last 30 complete sessions: close differs in **24 of 30** (median
  \|diff\| 23.5 pt). 2026-10-28: 15m close 29755.0 vs daily 29979.5. High differs in 1 and low in 3.
- Daily volume repeated on different dates: 4,133,191 on both 2026-12-04 and 2026-12-07.
- Revisions in the live probe: MNQZ26 **10 of 71** candles seen twice or more had more than one version, 9 of them
  flipping back to an earlier version. Max close change 0.75 pt. MNQH27: 0 of 61.

## 5. Latency and closed candles

The Yahoo probe (PID 11696, `candle_latency --hours 24`) is **not running**. Its last poll was 2026-12-08 21:02:01 UTC
(planned end 12-09 06:19 UTC). 5,792 polls, 1 HTTP 404, 0 candles not observed. Delay upper bounds in minutes:

| ticker / window | candles | upper median | upper max |
|---|---|---|---|
| ^NDX, US cash session | 26 | 0.02 | 1.02 |
| MNQZ26, US cash session / pre-open / other CME hours | 25 / 23 / 19 | 10.00 / 10.00 / 10.01 | 10.01 / 10.01 / 10.02 |
| MNQH27, same windows | 25 / 23 / 11 | 10.02 / 11.01 / 11.01 | 11.01 / 13.01 / 12.06 |

P90 is withheld everywhere (< 100 candles). Futures bars arrive about 10 minutes after the close because of the
delayed CME feed. A "closed" Yahoo futures bar can still change version (above) or be back-filled hours later
(04:15–04:45 UTC bars of 2026-12-08 were filled by 17:15 UTC; readiness report §3).

## 6. Roll and adjustment

- **NQ=F** rolls on the expiry Friday or the next session. The dashboard (and real traders) roll on volume crossover
  about a week earlier (`presession.choose_contract`). Basis change NQ=F/^NDX on the 204 sessions flagged by
  `series.roll_flags`: median \|·\| 58.8 bp, max 620 bp. On the other 6,386 sessions: median 9.1 bp, p99 127 bp, 122
  sessions > 100 bp (mostly 2000–2002 and 2008: the settlement-type close and the 16:00 cash close are set at different
  times).
- **Roll flags miss expiries that are not sessions** (defect D2 in the summary): 2008-03-21 (Good Friday; basis jump
  −184 bp on 03-20 and +194 bp on 03-24, both kept in `ret`) and 2026-06-19 (Juneteenth; +148 bp on 2026-06-22 kept,
  loader ret 06-18 +1.92 % and 06-22 +1.28 %).
- MNQ single contract: roll Z26 → H27 by 15m volume crossover. The Z26 last trade is 2026-12-18 (CME calendar), so the
  first live crossover will happen 2026-12-14 → 12-18. **It has not been observed yet.**
- No back-adjusted futures series exists, and none can be built for free, because expired contracts return 404.

## 7. Verdicts per use

| use | status | precise reason |
|---|---|---|
| (a) daily analysis, tier 1/1b signal computed on ^NDX (cash index) | **PASS** (cash-index signal only) | 6,771 pre-cutoff sessions since 1999. 10 of 3,521 dates differ from official Nasdaq data by > 1e-4. 0 revisions. This is a signal input, not a futures result. |
| (a′) daily analysis of the traded futures (P&L, futures-based momentum/σ) | **PARTIAL** | NQ=F is not back-adjusted, rolls on expiry, has 43 NaN closes and 24 invalid OHLC rows, and 2 rolls are unflagged by the loader. Usable only as returns with roll days removed, not as levels. |
| (b) intraday signals (M5/M15/H1, NY session) | **BLOCKED** | 5m and 15m exist for 60 days only (2026-09-29 →, all after the cutoff). 1h exists from 2024-07-18 with 4 % missing, including 6 h cash-session holes on every expiry day. No trades with aggressor side. Expired contracts 404. Missing evidence: a free intraday futures history of ≥ 1 year at 5m/15m, or ≥ 6–12 months of self-recorded bars. |
| (c) entries | **BLOCKED** | Same as (b). Only one source (Yahoo), 10-min delay, alternating bar versions. |
| (d) stops / execution on MNQ | **BLOCKED** | No independent price for the traded contract. Daily vs 15m close disagree in 24 of 30 sessions. 10 of 71 MNQZ26 bars changed version. The delay is ≈ 10 min, so a stop cannot be checked against a final price. Missing evidence: a second source for CME MNQ prices (CME DataMine or a broker feed, paid or account-bound). |
| (e) order book / L2, trades | **BLOCKED** | No free CME depth or trade data. Databento needs a card (SPEC §11, 2026-12-07). |
| **overall (intended 3-tier strategy)** | **BLOCKED** | Tier 2 (the main part) and tier 3 cannot be researched on the traded instrument. Only tier 1 on the cash index passes. |
