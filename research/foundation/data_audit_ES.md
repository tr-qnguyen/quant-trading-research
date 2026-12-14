# Data audit: ES (2026-12-09, written 02:55 → 03:50 UTC)

Numbers come from `python -m research.foundation.data_audit --section es` (plus `fred`, `contracts` and `loader`;
full output in `research/foundation/output/data_audit_output.txt`) and from
`research/foundation/output/latency_snapshot_20261209.json`. Holdout cutoff 2025-12-03 00:00 UTC (opened once on
2026-12-07, no longer clean). Post-cutoff rows are counted separately and were used for quality counts only.

## 1. Instrument identity

| series | what it is | provider / doc | used where | can validate futures execution? |
|---|---|---|---|---|
| **MES single contract** (MESZ26.CME now, MESH27.CME next) | CME Micro E-mini S&P 500 futures, one expiry. **This is the traded instrument.** | Yahoo chart API (unofficial, 10-min delayed CME feed). Specs from cmegroup.com (`data/raw/cme/`). | dashboard price, ATR, levels | only partly (single source) |
| **ES=F / MES=F** | Yahoo front-month continuous, not back-adjusted, rolls on expiry | Yahoo | `LOADERS["ES_FUT"]` | no (stitched series) |
| **^GSPC** | S&P 500 **cash index** | Yahoo; checked against FRED SP500 | research, dashboard momentum/σ, `LOADERS["ES_CASH"]` | **never** |

## 2. Clock and candle conventions

Same as NQ (`data_audit_NQ.md` §2). ES=F daily stamps: 00:00 NY on 6,620 rows, 09:30 NY on 40 and 07:20 NY on 4, on the
same early-close dates as NQ=F. ^GSPC `close_time` = 16:00 NY. The CME session runs 18:00 → 17:00 NY. Intraday stamps
are bar open times in UTC.

## 3. Coverage

| series | first → last | rows | pre-cutoff | post-cutoff |
|---|---|---|---|---|
| ^GSPC 1d (processed) | 1999-01-04 → 2026-12-04 | 7,024 | 6,771 | 253 |
| ES=F 1d | 2000-09-18 → 2026-12-08 (running bar, defect D1) | 6,664 (43 NaN) | 6,409 | 255 |
| ES=F 1h | 2024-07-18 → 2026-12-08 17:00 | 13,719 non-NaN | 7,904 | 5,815 |
| ES=F 15m | 2026-09-29 → 2026-12-08 17:45 | 4,508 | 0 | 4,508 |
| ES=F 5m (new, `data/raw/yahoo/reset_20261209/`) | 2026-09-29 → 2026-12-09 02:45 | 13,537 | 0 | 13,537 |
| MES single contract | 6 months daily and 60 days 15m per dashboard run | — | 0 | all |
| expired contracts ESZ25.CME, MESZ25.CME | **HTTP 404** (2026-12-09 02:55 UTC) | 0 | — | — |

## 4. Validation results

**^GSPC (cash)**
- vs FRED SP500 (only 2016-12-05 → is available): 2,513 common dates, \|rel diff\| > 1e-4 on **2**, max 0.12 %
  (2021-08-11). There is no second source before 2016-12 in `data/raw`, so 1999–2016 is **single-source**.
- 0 duplicates, 0 NaN, 0 invalid OHLC.
- Outliers > 8σ: 2018-02-05 (−4.2 %, z −9.1), 2020-03-09 (−7.9 %), 2020-03-12 (−10.0 %), 2020-03-16 (−12.8 %),
  2025-04-09 (+9.1 %). ES=F confirms every one of them on the same date (−5.6 %, −7.6 %, −10.4 %, −11.0 %, +9.0 %).

**ES=F daily**
- 43 NaN-close rows and 54 zero/NaN-volume rows.
- **Invalid OHLC: 8 rows with high < max(open, close), 2 with low > min(open, close).** Examples 2002-01-31,
  2005-06-17 and 2006-03-17 (high); 2004-03-19 and 2004-12-17 (low). Mostly expiry Fridays, consistent with a
  settlement/SOQ value written as the close.
- Calendar vs ^GSPC: 2 cash sessions missing (2016-10-10, 2016-11-11). 28 futures dates are not cash sessions.
- Outliers > 8σ (loader returns): 2011-08-08 (−7.5 %; ^GSPC −6.9 %), **2018-02-05 (−5.56 %, z −12.5; ^GSPC −4.18 %:
  the futures close is later than 16:00 and caught the post-close fall)**, 2020-03-12, 2025-04-09.
- MES=F vs ES=F 5m close: 13,532 common bars, equal on 8,115, max \|diff\| 13.0 pt (2026-10-23 20:55 UTC).

**Intraday ES=F**
- 1h: 572 of 14,291 expected (4.00 %) missing. 337 are on non-NYSE trade dates. The other 235 form 33 runs, with the
  **same 6-hour cash-session holes on expiry days** as NQ (2024-09-20 14:00, 2024-12-20 15:00, 2025-03-21 14:00,
  2025-06-20 14:00 UTC) and Thanksgiving runs of 19 bars.
- 15m: 119 of 4,627 (2.57 %): 2026-11-05 17:15 (5 bars) and 2026-11-26 23:00 (62 bars). Yahoo and `cme_calendar`
  disagree on the second run, and it is unresolved.
- 5m: 425 of 13,962 (3.04 %). The 00:00 NY bar is missing almost daily. There is also a 19-bar run on 2026-11-05 17:05.
- 15m vs 5m aggregate (two fetches 9 h apart): **4,445 of 4,445** common complete bars agree.

**MES single contract (dashboard run `20261208_1800`)**
- Daily vs the 15m session, last 30 complete sessions: close differs in **24 of 30** (median \|diff\| 5.875 pt;
  2026-10-28: 15m 7760.75 vs daily 7783.25). High differs in 1, low in 2.
- Daily volume repeated on different dates: 1,768,163 on 2026-12-04 and 12-07; 3,194 on 2026-07-30 and 09-02.
- Live probe revisions: MESZ26 **6 of 71** candles with more than one version (max close change 0.25 pt). MESH27 1 of 61.

## 5. Latency and closed candles

The Yahoo probe is not running (last poll 2026-12-08 21:02 UTC). Upper-bound delay in minutes: ^GSPC cash session 26
candles, median 0.03, max 1.03. MESZ26: cash 10.01 / 10.01, pre-open 10.01 / 10.01, other hours 10.01 / 10.04.
MESH27: cash 11.02 / 11.02, **pre-open 11.02 / 15.02 (1 of 23 candles > 15 min)**, other 11.02 / 13.02. P90 is
withheld everywhere (< 100 candles).

## 6. Roll and adjustment

- ES=F basis change vs ^GSPC on the 204 flagged roll sessions: median \|·\| 50.4 bp, max 637 bp. Other 6,386 sessions:
  median 6.9 bp, p99 78.5 bp, 32 sessions > 100 bp (2008 and 2020 crisis days, e.g. 2020-03-17 −260 bp).
- **Unflagged rolls** (defect D2): 2008-03-21 Good Friday (−205 bp on 03-20, +216 bp on 03-24, before the cutoff, so
  inside the research sample) and 2026-06-19 Juneteenth (+81 bp on 2026-06-22).
- MES contract roll Z26 → H27 by volume crossover expected 2026-12-14 → 12-18. Not observed yet. No back-adjusted or
  contract-level history is free (expired contracts 404).

## 7. Verdicts per use

| use | status | precise reason |
|---|---|---|
| (a) daily analysis, tier 1/1b signal on ^GSPC | **PASS** (cash-index signal only) | 6,771 pre-cutoff sessions, 0 invalid rows, 2 of 2,513 dates differ from FRED. 1999–2016 has no second source. Signal input only, not a futures result. |
| (a′) daily analysis of the traded futures | **PARTIAL** | ES=F is not back-adjusted, rolls on expiry, has 43 NaN closes and 10 invalid OHLC rows, and 2 rolls are unflagged by the loader. Usable as roll-excluded returns only. |
| (b) intraday signals | **BLOCKED** | 5m and 15m cover 60 days, all after the cutoff. 1h from 2024-07-18 has 4 % missing, including 6 h expiry-day cash-session holes. No trade-side data. Expired contracts 404. |
| (c) entries | **BLOCKED** | Same as (b), plus a single delayed source with alternating versions. |
| (d) stops / execution on MES | **BLOCKED** | No independent price for the contract. Daily vs 15m close disagree in 24 of 30 sessions. 10–15 min delay. |
| (e) order book / L2, trades | **BLOCKED** | No free CME depth or trades. Paid sources need a card. |
| **overall** | **BLOCKED** | Tiers 2 and 3 cannot be researched on the traded instrument. Only tier 1 on the cash index passes. |
