# Data source matrix: BTC, NQ, ES, GOLD (2026-12-08 17:40 → 18:10 UTC)

Builds on `research/notes/data_readiness_20261209.md` and `research/asset_data_model_review.md` (A.0–A.2, B, C.2/C.2b, C.5,
K–R). Earlier results are not repeated unless a new number was measured here. Research only: no orders, no paid data, no
commit. Nothing in `data/raw/` was changed. New raw files went to new paths only:
`data/raw/yahoo/agent1_20261209/` (NQ=F, ES=F, MNQ=F, MES=F, ^NDX, ^GSPC, GC=F, GLD daily since 1999; NQ=F/ES=F/GC=F
60d 15m and 730d 1h) and `data/raw/binance_api/agent1_20261209/` (XAUUSDT 1d full history, exchangeInfo, fundingInfo,
XAUUSDT funding history). New latency snapshot: `research/article15/output/latency_snapshot_20261208_1757_agent1.json`.
The scratch scripts are in the session scratchpad (`btc_check.py`, `btc_detail.py`, `nq.py`, `gold.py`, `extra.py`). They
are not part of the repository. Each one prints the numbers quoted below.

## 1. Matrix: instrument actually used

| asset | research (articles, model choice) | dashboard `lab/live/presession.py` | what is NOT used |
|---|---|---|---|
| **BTC** | BTCUSDT USD-M perpetual, Binance. `data/processed/BTCUSDT_{last,mark}_{15m,1h,4h,1d}` + `BTCUSDT_funding`. Source: data.binance.vision archive (CHECKSUM) with REST fill. | Same contract: REST `fapi/v1/klines` 1d (now − 1100 d) and 15m (now − 10 d), last price (`presession.py:8,32,560-566,571-576`) | spot BTCUSDT, other venues (cross-check only) |
| **NQ** | **^NDX Nasdaq-100 cash index** (Yahoo daily, `NDX_1d`), QQQ ETF. Never NQ futures. | Momentum and σ: **^NDX cash index** daily since 1999 (`:9,33,581`). Price, ATR, PDH/PDL/PWH/PWL, Asia/London H/L, H4: **one Micro E-mini contract**, MNQZ26.CME now (Yahoo 15m 60d + 1d 6mo), chosen by a 15m volume crossover (`:10,584-603`) | NQ=F / MNQ=F continuous series (not used anywhere) |
| **ES** | **^GSPC S&P 500 cash index** (Yahoo daily, `SPX_1d`) | Momentum and σ: ^GSPC. Levels: MESZ26.CME (same rule as NQ) | ES=F / MES=F continuous |
| **GOLD** | Volatility-model choice and tail calibration: **GLD ETF** (proxy, Yahoo daily). No research on XAUUSDT itself, apart from the weekend study (review E.3). | **XAUUSDT USD-M perpetual**, Binance (`contractType TRADIFI_PERPETUAL`, `onboardDate` 2025-12-11 08:05 UTC), same endpoints as BTC (`:32`) | spot XAU/USD, GC=F, PAXG (cross-check only) |

^NDX and ^GSPC are cash indices. They have no carry, no roll and no overnight (Globex) prices, and they are **not** NQ/ES
futures. A conclusion from ^NDX research applies to NQ futures only up to the basis and the trading-hours difference
(section 3).

## 2. The 10 criteria per asset

| # | criterion | BTC (BTCUSDT perp) | NQ / ES cash (^NDX, ^GSPC) | NQ / ES futures (MNQ/MES single contract; NQ=F/ES=F continuous) | GOLD (XAUUSDT perp) |
|---|---|---|---|---|---|
| 1 | reliability / provenance | Exchange of execution. Official archive with SHA256 CHECKSUM, REST = archive (C.5). Bybit/OKX < 1 bp median. | Yahoo, unofficial, no SLA. Checked against Nasdaq official data 1999–2012 and FRED (review B, L). | Yahoo only. No independent CME source (paid). | Exchange of execution (archive = REST). Price is marked to a composite index (dxfeed/Kaiko/Pyth/…), **not spot gold**. |
| 2 | timeframe / span | 1d, 15m, 1h, 4h from 2021-01-01 (pre-2021 in `h1r_pre2021`). 1,797 days / 172,512 15m bars to 2025-12-02. | 1d from 1999-01-04 (7,026 rows). Pre-1999 raw in `yahoo/pre1999`. | Contracts: 15m ≤ 60 days (`range=1y&interval=15m` → **HTTP 422**), 1h ≤ 730 days (from 2024-07-18), 1d 6 months. NQ=F/ES=F 1d from **2000-09-18** (6,664 rows). MNQ=F/MES=F from 2019-05-03. | 1d/15m from **2025-12-11** only: **363 days**, and the first day is partial (listed 08:05 UTC, first-day volume 1,235 vs median 234,248). |
| 3 | timezone / session / closed-candle rule | UTC day, open-time stamps. Closed when open + interval ≤ now. | Bar stamped 09:30 NY (all 7,026 rows). Session date = NY + 6 h. The running bar is dropped (`closed_daily`). | 15m open time. Daily stamped 00:00 NY (6,620 of 6,664), but also **09:30 NY (40) and 07:20 NY (4)**. The running bar carries the data time. Session = 18:00 → 17:00 NY. | UTC day (00:00 UTC close = 19:00 NY winter), **not** the gold trading day (CME 18:00 NY, LBMA, NYSE GLD 16:00). |
| 4 | missing / duplicate | 2021-01-01 → 2025-12-02: last 1d and 15m: **0 missing, 0 duplicate, 0 NaN**. Mark 15m: **1 missing bar (2023-11-10 03:45)**. | 0 duplicate dates. The NYSE holiday table covers 2026–2027 only. | NQ=F/ES=F 1d: **43 NaN-close rows**, 0 duplicates, 11 zero/NaN-volume days, 28 days on NYSE holidays. Contract daily volume duplicated across sessions (readiness §4). NaN bars inside trading hours (C.4). | 0 missing, 0 duplicate days (363). Funding: **1 missing event** (gap 8 h at 2026-06-24 08:00 on a 4 h schedule; 2,174 events). |
| 5 | revisions | 0 revisions in the live probe (41 candles seen twice or more, 0 changed). | 0 (15 / 16 candles seen twice or more). | Closed 15m bars alternate between two versions (MNQZ26: 10 of 59, max 0.75 pt; MESZ26: 6 of 59). Back-filled bars appear hours later (readiness §3). | Not probed. |
| 6 | daily–intraday reconciliation | **last: O/H/L/C of 1d = 15m aggregate on all 1,797 days.** Volume differs on 4 days (2022-07-16, 2023-08-16, 2023-11-10 −10.8 %, 2025-01-29). **mark: 6 days differ** in open/high/low (2021-02-22 open −4.2 %, 2021-02-24, 2022-07-12/13, 2023-07-31, 2023-11-10); the close matches on all days. | n/a (no intraday stored for research) | Contract daily close ≠ last 15m close in 24 of 30 sessions; high/low differ in 3 of 30 (readiness §3, C.5). | 15m vs 1d REST = archive (C.5). UTC-day aggregation not re-run here. |
| 7 | holiday / DST / rollover | 24/7, no roll. Funding interval measured, see §3.1. | DST is handled by the tz-aware NY stamp. | CME calendar read for 2025-12-30 → 2028-01-02 (entries after 2026-12-22 PROVISIONAL). Roll of the single contract: volume crossover. **Continuous NQ=F/ES=F roll at expiry, not on volume** (§3.2). | Underlying closes at weekends: weekend UTC days carry **4.8 %** of Σr² on 29 % of days. Funding every **4 h** (8 h for BTC). |
| 8 | latency (new snapshot 17:57 UTC) | 37 weekday candles: upper median **3.17 s**, max **8.17 s**, 0 errors in 555 polls. **PROVISIONAL (n < 100)**. | US cash session, 13 candles each: ^NDX upper median 0.02 min, max 1.02; ^GSPC 0.03 / 0.03. **PROVISIONAL**. | MNQZ26 cash session 13: upper median 10.0 min, max 10.01. MNQH27 10.02 / 11.01. MESZ26 10.01 / 10.01. MESH27 11.02 / 11.02; pre-open 23: max 15.02 (1 of 23 > 15 min). **PROVISIONAL** everywhere. | **Not measured** (no probe on XAUUSDT). Assumed like BTC, not proven. |
| 9 | reproducibility from raw | Archive zips + CHECKSUM → `lab.data.download`. REST pages saved once. | `data/raw/yahoo/*_chart_*.json` (SHA256 in `article15/output/data_audit.json`). The live history equals `NDX_1d`/`SPX_1d` on 7,024 dates. | Raw saved per dashboard run. **Not rebuildable later**: Yahoo serves only 60 d of 15m and changes or back-fills bars. | REST/archive raw saved. Only 1 year exists. |
| 10 | conditions for research / paper trading | See verdicts (§4). | | | |

## 3. Numbers behind the matrix

### 3.1 BTC (processed data 2021-01-01 → 2025-12-02, read via `lab.data.store.load`)

- **Daily vs 15m aggregation (last price): 0 mismatches** in open, high, low or close over **1,797 days**, and every
  day has 96 bars. Volume differs on 4 days, max 32,205 BTC (10.8 %, 2023-11-10). Volume is not used by any
  return or cost.
- Mark price: the close matches on every day. Open/high/low differ on 6 days, max 2,312 (4.2 %, 2021-02-22 open:
  the 1d mark bar from the archive differs from the 15m mark bars). One 15m mark bar is missing (2023-11-10 03:45).
  Several 15m mark days were filled from the API because the archive lacked them (`research/data_quality/data_quality.md`).
  A mark-triggered stop rule should take its mark from 15m bars and not from the 1d mark bar.
- **Funding**: 5,391 events from 2021-01-01 00:00:00.002 to 2025-12-02 16:00. **All 5,390 spacings are 8 h**
  (rounded to the minute), and `interval_hours` = 8 on every row. It comes from the archive column
  `funding_interval_hours` (`lab/data/binance.py:91-94`), not from a constant. Events fall only at hours 0, 8 and 16 UTC,
  with an offset of at most 47 ms after the hour. **0 missing slots** on the 8 h grid (5,391 of 5,391), **0 duplicates,
  0 NaN**. Rate min −0.119 % (2022-11-10 00:00), max +0.249 % (2021-02-08 16:00), median +0.0095 %, mean +0.0110 %.
  12.2 % of events are negative, 76 have |rate| > 0.1 %, and none is at a cap. Today's `fundingInfo` gives BTCUSDT
  8 h with cap ±0.3 %.
- **Engine**: `lab/backtest/daily.py:19-47` uses the real `funding_time` index. Each event is put on its UTC day and
  paid by the weight held at that moment: the new weight when the event time ≥ open + `exec_delay` (1 min), otherwise
  the previous day's weight. The engine raises on a non-UTC index, duplicates or a NaN rate. No 8 h constant is
  used. Tests: `tests/test_daily_funding.py` (H1-R audit).

### 3.2 NQ / ES: cash index vs Yahoo continuous futures

- NQ=F, ES=F (Yahoo `instrumentType FUTURE`, CME) are **front-month continuous, not back-adjusted**. The log basis
  NQ=F/^NDX stays bounded over 26 years: median +8 bp, p1 −68 bp, p99 +135 bp, first-year median 61 bp. The sum of the
  roll jumps is +2,715 bp. A difference-adjusted series would carry that drift into its early history, and this one
  does not. ES=F: basis median −1 bp, p1 −64, p99 +107.
- **Roll behaviour** (largest basis change in the 16 days before → 3 days after the third Friday of each quarter,
  103 quarters 2001–2026): NQ=F has a jump at > 3× noise in 67 % of quarters, ES=F in 73 %. The jumps fall on the
  **expiry Friday (20 NQ / 21 ES) or the next business day (46 / 54)**, never on the volume-roll week (≈ 8 days
  before). The median jump is 97 bp (NQ) and 46 bp (ES); recent ones are 105–277 bp (e.g. 2024-12-23 +277 bp NQ). The
  jumps combine carry with the expiry-day SOQ vs 16:00 close timing. Quarters with low rates (2009–2021) show small
  jumps. So **NQ=F switches contracts on expiry, while the dashboard (volume crossover) and real traders roll about a
  week earlier.** In the last week before expiry, NQ=F is an illiquid contract.
- CME last-trade dates: `lab/data/cme_calendar.py` lists Z26 (2026-12-18) onward only, so no past Yahoo roll can be
  checked against a CME-published date. The past expiries above use the third-Friday rule, so holiday shifts
  (e.g. 2026-06-18 because of Juneteenth) are approximate. The next roll to watch is Z26 → H27 (2026-12-14 → 12-18).
- Daily return correlation with the cash index since 2010: NQ=F 0.9767 overall and **0.9940 without 181 roll-like
  days**; ES=F 0.9746 / 0.9934 (132 days). With the next day: −0.10 / −0.11. The futures daily close is not the 16:00
  close (settlement-type, readiness §3), so same-day returns are mis-timed.
- MNQ=F equals NQ=F on 1,913 of 1,914 days (|diff| ≤ 10 bp) and MES=F equals ES=F likewise. The micro contracts add
  nothing for history.
- Intraday: 15m is limited to 60 days (`1y` → HTTP 422) and 1h to 730 days. Today's 15m files start 2026-09-29, so
  **no intraday futures history for research exists from free sources.**
- Conclusion: **^NDX/^GSPC daily are research-grade for cash-index questions** (verified against official/FRED data).
  **NQ=F/ES=F daily are not research-grade for futures P&L**: there is no back-adjustment, the roll on expiry gives
  1–3 % jumps, the stamps are mixed, 43 NaN closes exist, and the close is settlement-type. They could serve as a
  basis estimate only after roll days are removed. Single-contract Yahoo data (dashboard) are REFERENCE-ONLY.

### 3.3 GOLD: XAUUSDT vs independent series (UTC days 2025-12-12 → 2026-12-07; the listing day is dropped)

| comparison | n days | corr daily returns (same day) | corr with the next day | level basis (median, p5, p95) | sd of return difference | weekly corr (n 52) |
|---|---|---|---|---|---|---|
| Kraken PAXG/USD (UTC days, same clock) | 361 | **0.9912** | 0.014 | +20 bp (−39, +49) | 21 bp | 0.9976 |
| GLD ETF (NYSE 16:00 ET close) | 247 | **0.921** | 0.064 | XAUUSDT ≈ 10.91 × GLD (ratio p5–p95 ±0.7 %) | 76 bp | 0.9953 |
| GC=F COMEX front month (NY trade date) | 247 | **0.836** | 0.134 | −34 bp (−144, +93) | 109 bp | 0.9740 |

- The daily correlation with GLD is only 0.92 because the clocks differ: the XAUUSDT day closes 3 h after GLD (00:00
  UTC vs 16:00 ET), and weekly correlation recovers to 0.995. Annualised volatility is almost the same (XAUUSDT 30.4 %
  calendar-365, GLD 30.2 % on 252 days).
- GC=F is a poor reference. Yahoo's continuous GC=F shows roll jumps vs GLD on 2026-01-27 (−242 bp), 03-20 (+243) and
  **06-11, 06-12, 06-17, 06-18 (−355, +293, +292, −276 bp): the contract flips back and forth around the June roll.**
  Correlation with GLD since 2025-12-11 is 0.920 and 0.946 without those days. Yahoo `XAUUSD=X` returned no data (download failed).
- XAUUSDT funding: every **4 h** (2,172 of 2,173 spacings; one 8 h gap at 2026-06-24 08:00 = one missing event),
  cap ±0.5 % (hit once), and 46 % of events are exactly 0. A cost model must read `fundingInfo` and the real
  `fundingTime`. It must not assume BTC's 8 h.
- **Can the model choice made on GLD transfer?** On returns at the same horizon (weekly correlation 0.995, volatility
  ratio 0.977), the two series behave almost the same. Daily returns of a UTC-day series and a NYSE-close series
  differ by 76 bp sd, about 40 % of the daily sd of either. The weekend structure (weekend days ≈ flat) also differs
  from GLD's 5-day week. The *level* of σ transfers. The *ranking* of daily models (EWMA vs GARCH-type, which turns on
  daily dynamics) is **not shown** to transfer. The status stays NOT_VALIDATED for XAUUSDT until a comparison runs on
  XAUUSDT or on a UTC-day gold series (PAXG has 721 free days: 2024-12-17 →).

## 4. Verdicts per asset and use

| asset / series | daily research | intraday research | dashboard | paper trading |
|---|---|---|---|---|
| BTC: BTCUSDT perp (last, funding) | **RESEARCH-READY** | **RESEARCH-READY** (15m, last). Mark: use 15m, not 1d. | **RESEARCH-READY** values. Live latency PROVISIONAL. | **REFERENCE-ONLY** until the latency tail is measured (n ≥ 100 + weekend). Data are otherwise adequate. |
| NQ: ^NDX cash | **RESEARCH-READY** (cash-index questions only) | NOT-USABLE (no intraday stored; Yahoo 60 d) | **RESEARCH-READY** for momentum/σ | NOT-USABLE (not tradable) |
| NQ: MNQ/NQ single contract, Yahoo | NOT-USABLE (6 months daily, unverified) | NOT-USABLE (60 d, revisions, back-fill) | **REFERENCE-ONLY** | NOT-USABLE |
| NQ: NQ=F continuous, Yahoo | **REFERENCE-ONLY** (basis estimate excluding roll days) | NOT-USABLE | not used (keep it so) | NOT-USABLE |
| ES: ^GSPC / MES / ES=F | same as NQ row by row | same | same | same |
| GOLD: XAUUSDT perp | **REFERENCE-ONLY** (363 days) | **REFERENCE-ONLY** (1 year of 15m) | **REFERENCE-ONLY** (σ model NOT_VALIDATED on XAUUSDT, percentile hidden < 250, latency not measured) | NOT-USABLE until the blockers below are cleared |
| GOLD: GLD | **RESEARCH-READY** as a proxy for gold daily dynamics (2004 →) | NOT-USABLE | proxy only | not traded |
| GOLD: GC=F continuous | NOT-USABLE (roll flip-flops) | NOT-USABLE | not used | NOT-USABLE |

## 5. Blockers and the minimum condition to clear each

| # | blocker | asset / use | minimum condition |
|---|---|---|---|
| 1 | Latency tail unknown (n = 37 Binance; 13 per cash-session ticker) | BTC paper; all dashboards | ≥ 100 candles per window (Binance ≈ 2026-12-09 09:00 UTC), plus one weekend (12-12/13). ≥ 200 for P95. |
| 2 | No independent futures price source | NQ/ES futures, all uses | Free CME settlement source with allowed automated use (none known) or paid CME data. Until then: REFERENCE-ONLY. |
| 3 | No free futures intraday history beyond 60 days | NQ/ES intraday research | Record it ourselves from 2026-12 on (raw per run, never overwritten), then treat the first ≥ 6–12 months as the only sample. Or buy data. |
| 4 | NQ=F/ES=F roll on expiry, not back-adjusted | any futures daily research | Build the series from single contracts with an explicit volume-roll rule and back-adjustment. Needs contract-level daily history (Yahoo keeps expired contracts? not verified) or paid data. |
| 5 | XAUUSDT history 363 days; first day partial | GOLD research, percentile | ≥ 250 forecasts (≈ late Dec 2026) for the percentile. ≥ 3 years for model validation (review L #7). Interim: re-run the article 15 comparison on PAXG UTC days (721 days) as a same-clock proxy, declared first. |
| 6 | GOLD σ model chosen on GLD (different clock) | GOLD dashboard / paper | One declared comparison on a UTC-day gold series (XAUUSDT and/or PAXG). Count it in trials. |
| 7 | XAUUSDT latency not probed | GOLD dashboard / paper | Add XAUUSDT to the Binance probe (new run, new raw file) and collect ≥ 100 candles plus a weekend. |
| 8 | XAUUSDT funding 4 h, 1 missing event, rate cap ±0.5 % | GOLD paper / backtest | The cost model reads the real `fundingTime`/rate (as `daily.py` does). The missing 2026-06-24 04:00 event is left missing (not filled), with its effect stated. |
| 9 | BTC mark 1d disagrees with 15m on 6 days; 1 missing 15m mark bar | BTC stops on mark | Take stop triggers from 15m mark bars. Report 2023-11-10 03:45 as missing (no fill). |
| 10 | NYSE holiday table 2026–2027 only; CME table to 2028-01-02, PROVISIONAL after 2026-12-22 | NQ/ES dashboard gap checks | Re-read the CME schedule after 2026-12-22 and extend `us_calendar.py` before 2028. |

## 6. Bugs

None found in the code paths checked (`daily.py` funding, `presession.fetch`/`closed_daily`/calendar, `checks.py`). No
code was changed. Tests: `pytest -q tests/test_presession.py tests/test_checks.py` gives **31 passed, 0 failed**
(2026-12-08 ≈ 18:05 UTC).
