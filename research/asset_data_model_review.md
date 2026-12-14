# Asset data & volatility-model review — BTC, GOLD, NQ, ES

---

# CURRENT STATE — final hardening 2026-12-08 (sections A–L below supersede older text where they differ)

Work 2026-12-08 02:30 → 03:40 UTC (09:30 → 10:40 Asia/Ho_Chi_Minh). Older sections (first run, K–R) follow under
"History" and are kept unchanged as the record of how each finding was reached.

## A. Executive summary

### A.2 Data-audit close for this phase (2026-12-08 11:40 UTC, 18:40 Asia/Ho_Chi_Minh) — overall status: PARTIAL

Checked at this time, not taken from the previous session: Yahoo probe PID 11696 (child 22664) and Binance probe
PID 10084 (child 17484) running (each pair = the venv launcher and its interpreter, not duplicates); raw files
appended only, 0834 file SHA256 `b3e7e09d…` unchanged; Binance HTTP 200 on 179/179 polls, Yahoo 2,414/2,414.
No new data-integrity issue found in this pass (Yahoo snapshot shows the already known MNQZ26/MESZ26 alternating
closes, C.3, and the ≈ 10–11 min delay, C.2; nothing new).

| asset | usable for | status | why / boundary |
|---|---|---|---|
| BTC (Binance USD-M BTCUSDT) | daily and 15m research; dashboard levels | **USABLE for research** (archive MATCH, cross-venue < 1 bp); live latency **NOT_VALIDATED** (12 of ≥ 100 candles, weekday only) | latency evidence pending (C.2b); 0 revisions within 1 h of close; known data limits unchanged (aggTrades gaps 2022, C.4 / SPEC) |
| NQ / ES (^NDX / ^GSPC daily) | daily index research | **USABLE** (Nasdaq official / FRED checks) | cash index, not the futures contract |
| NQ / ES (Yahoo MNQ/MES intraday) | display with warnings only | **NOT_VALIDATED** | no independent source; alternating bar versions; NaN bars; daily ≠ own 15m. Not for precise futures entries, stops or levels |
| GOLD (XAUUSDT) | exploratory | **NOT_VALIDATED** | < 1 year of data; volatility model chosen on GLD, not on XAUUSDT; validation is not transferred |
| all volatility forecasts | ranking of days by risk, position scaling | tail calibration **FAILED** (I) | σ̂ under-predicts the 1 % / 0.1 % tails: never a maximum-loss limit |

Not re-opened: resolved items in A.1 / L (no new contradicting evidence). Remaining evidence: group C table in A.1
(Binance ≥ 100 candles ≈ 2026-12-09 09:00 UTC; Binance weekend 2026-12-12/13; the CME items).

### A.1 Closeout of this audit (2026-12-08 08:20 → 08:50 UTC, 15:20 → 15:50 Asia/Ho_Chi_Minh) — status: PARTIAL

**Answers to the closeout questions** (each with its evidence):

1. *Which data can the system use now?* BTCUSDT and XAUUSDT perp 15m/1d from Binance (REST = official archive, C.5);
   ^NDX/^GSPC daily from Yahoo (checked against Nasdaq official and FRED, B); MNQ/MES 15m/1d from Yahoo for levels
   and price **with warnings** (no independent check; the page withholds incomplete sessions and flags daily/15m
   disagreements, C.5). Live run `data/raw/live/presession/20261208_0821/`.
2. *Verified sources:* Binance BTCUSDT/XAUUSDT bars vs the official archive (MATCH, all prices; BTC 1d volume differs on
   3 days); Binance vs Bybit/OKX BTC perps (< 1 bp median, other venues); ^NDX vs Nasdaq official 1999–2012; ^GSPC vs
   FRED 2016–2026 (B, C.5, `research/article15/output/cross_source/`, `output/data_audit.json`).
3. *Not verified:* MNQ/MES prices (no free CME source; Yahoo daily ≠ own 15m bars; two alternating bar versions;
   NaN bars inside trading hours); Yahoo latency outside CME overnight hours; Binance latency (never probed at closeout;
   probe since 08:34 UTC, 12 candles at 11:40 UTC, C.2b / A.2); XAUUSDT
   as "gold" (it is a USDT perp marked against a composite index, not spot gold: B.1).
4. *Model per asset and why:* BTC EWMA94 (no challenger significant, Holm p 1); GOLD EWMA94 (no challenger significant
   on GLD, Holm p 0.24; NOT_VALIDATED for XAUUSDT); NQ and ES GJR-N (beats EWMA94, Holm p 2.9e−6 / 1.9e−4 in v3;
   EGARCH-N tied, owner keeps GJR-N). The page model equals `research/article15/model_decision.json`; a mismatch turns
   the page's "Model comparison" line NOT VALIDATED (test `test_model_evidence_states_the_challenger_and_the_owner_decision`).
5. *Rejected models:* RW30 (worst everywhere); EWMA-opt (λ fitted on the training period loses to λ 0.94); GARCH-N /
   GARCH-t (smaller gains than GJR on NQ/ES, not significant on BTC/GOLD; GARCH-t ν at the grid end on BTC); GJR-t
   (never better than GJR-N; tails not fixed); HAR-RV (best BTC QLIKE but Holm p 1; BTC only); EGARCH-N (challenger:
   tied with GJR-N, selection bias). G, G.v3, H.
6. *Does the page stop wrong or missing data?* Yes for the cases tested: incomplete candle excluded; Yahoo live row
   removed; NaN bars → session level INSUFFICIENT DATA (live 07:32 and 08:21); unfinished session → the previous
   complete one is used (London 08:21); stale data / missing daily session / short history / failed GJR fit →
   STALE / INSUFFICIENT / labelled fallback (C.1, tests); daily-vs-15m PDH/PDL disagreement → WARNING; roll needs a
   complete front session. The independent verifier now checks bar completeness itself and agreed with the page on
   every value and every withheld level of runs 03:28, 07:32, 08:21 (J). Not covered: it cannot detect a wrong but
   complete Yahoo bar.
7. *Open problems:* L (rows 1–4, 6, 7, 11, 12, 14–18).
8. *Evidence still needed and when:* group C below.
9. *How far can strategy research go on this system?* BTC: daily and 15m research on Binance data is sound (archive
   checksums, cross-venue agreement). NQ/ES: research on daily cash-index data is sound; anything that depends on exact
   intraday futures prices, highs/lows or session levels (e.g. stops, liquidity levels, H4 swings) is NOT_VALIDATED
   until a CME-grade source is used. GOLD: < 1 year of XAUUSDT, model chosen on a proxy: exploratory only. All:
   volatility forecasts under-predict the 1 % / 0.1 % tails (FAIL), so σ̂ must not be used as a loss bound; the
   2025-12 → 2026-12 holdout is already opened, so new strategy claims need data after 2026-12-02 (SPEC holdout rules).

**A. Can be done now with existing data:** nothing left that changes a result. Small follow-ups (optional): label
GOLD's hidden percentile as "hidden by rule" in the verifier output (now "information").

**B. Done, with evidence:**

| item | evidence |
|---|---|
| Estimator grid+pattern-v2 everywhere live/research v2–v3 | F.3, `ESTIMATOR_VERSION` callers; v3 forecasts of v2 models byte-identical to v2 (check 2026-12-08 08:30) |
| Benchmark v3 (8–9 models, same data/window) + pairwise EGARCH vs GJR-N | `output/v3/`, `pairwise_v3.py`, trials T00287–T00294 |
| EGARCH estimator independently checked | `egarch_audit.py` (F) |
| DM ties → IDENTICAL_FORECAST | `test_diebold_mariano_identical_forecasts_is_a_tie_not_a_p_value` |
| Cross-source validation | `cross_source.py`, `output/cross_source/cross_source_20261208_0328.json`, raw `data/raw/crosscheck/20261208_0328/` |
| Dashboard: daily-vs-15m check, model-comparison line, owner decision record | `presession.daily_intraday_check`, `model_evidence`, `research/article15/model_decision.json`; tests in `test_roll.py`, `test_tail_and_fit.py` |
| Independent verification incl. completeness | `verify_dashboard.py` (agreement column), runs 0328 / 0732 / 0821 |
| No overwrite | v1 outputs unchanged (no v1 file modified today), probe raw 0157 SHA256 `17cf63b9…` unchanged, trials appended only (T00269–T00294 new) |
| Tests | K |

**C. Waiting for real conditions (not simulated):**

| evidence | earliest (UTC) | Asia/Ho_Chi_Minh |
|---|---|---|
| US open / cash-session latency (probe running) | 2026-12-08 14:30 → 21:00 | 21:30 → 04:00 (12-09) |
| Weekend | 2026-12-11 22:00 → 12-13 23:00 | 12-12 05:00 → 12-14 06:00 |
| CME delayed-data policy change | 2026-12-12 | 2026-12-12 |
| Roll week MNQ/MES Z26 → H27 | 2026-12-14 → 12-18 | |
| Shortened session (Christmas Eve) | 2026-12-24 18:15 | 2026-12-25 01:15 |
| Reopen after the holiday | 2026-12-27 23:00 | 2026-12-28 06:00 |
| Whether Yahoo fills the NaN bars 04:15–04:45 UTC 12-08 | next dashboard runs | |
| CME data to settle Yahoo version / daily-vs-15m questions | requires paid data (not bought) | |
| Binance latency ≥ 100 candles, weekend | probe running → ≈ 2026-12-09 09:00 (100 candles), weekend 12-12/13 | |
| Out-of-sample re-test EGARCH-N vs GJR-N | months of data after 2026-12-02 | |

Changes in this closeout: owner decision recorded (G.v3, `model_decision.json`, page evidence line); verifier
completeness rule and agreement column (J); latency snapshot `output/latency_snapshot_20261208_0840.json` (C.2);
SPEC status line. `independent_check.csv` in the run folders 0328 / 0732 / 0821 is a derived file the verifier
rewrites on each run (raw responses in those folders are untouched).

### A.0 P0 pass 2026-12-08 07:20 → 08:05 UTC (14:20 → 15:05 Asia/Ho_Chi_Minh): status per acceptance item

| item | status | evidence |
|---|---|---|
| Probe and latency report | **PARTIAL** (running; overnight CME hours only) | C.2; probe PID 11696 until ≈ 2026-12-09 06:19 UTC |
| Data provenance per asset | **PASS** | B, B.1 (incl. XAUUSDT index constituents) |
| Cross-source validation — BTC | **PASS** (REST = archive; other venues < 1 bp median) | C.5 |
| — GOLD (XAUUSDT) | **PARTIAL** (REST = archive; vs its index 4.6 bp median; no independent spot-gold check of the same instrument possible: it is a different product) | B.1, C.5 |
| — NQ/ES cash index | **PASS** (Yahoo vs Nasdaq official / FRED; earlier pass) | B, L.1 (history) |
| — MNQ/MES futures | **NOT_VALIDATED** (no independent source without payment; Yahoo daily vs 15m DISAGREEMENT) | B.1, C.5 |
| Estimator grid+pattern-v2 used consistently | **PASS** (dashboard, article 15 v2/v3, NQ sensitivity v2 call `ESTIMATOR_VERSION`; articles 8, 9, 12 outputs are v1 → OUT_OF_SCOPE, L#9) | F, G |
| Benchmark on same data and window (8 models; BTC 9 with HAR-RV; incl. GJR-t, EGARCH-N) | **PASS** | G.v3 |
| Model selection | BTC **NO CLEAR WINNER → EWMA94**; GOLD **NO CLEAR WINNER → EWMA94 (NOT_VALIDATED for XAUUSDT)**; NQ/ES **GJR-N kept (owner decision 2026-12-08); EGARCH-N challenger, tied (p 0.78 / 0.81), PENDING OWNER APPROVAL** | G.v3, H |
| Tail calibration | **FAIL** for every model (shown as such on the page) | I, G.v3 |
| Dashboard fail-closed and model status lines | **PASS** (live run 07:32: Yahoo NaN bars → Asia levels INSUFFICIENT DATA; new model-comparison line; new daily-vs-15m check) | C.5, J |
| Independent verification | **PASS** with one gap (verifier does not re-check bar completeness) | J |
| Full test suite | **PASS** 297 / 297 | K |
| Weekend, CME 12-12 change, roll week, 12-24, 12-28, which Yahoo version is right | **NOT_VALIDATED** (future dates / paid data) | C.2, L |

Reproduce (all read raw files saved under `data/raw/`; network calls only where a raw file does not exist yet):
```
python -m research.article15.benchmark_v3            # G.v3 (≈ 30 min), writes output/v3, logs trials
python -m research.article15.pairwise_v3             # EGARCH vs GJR-N
python -m research.article15.egarch_audit            # independent EGARCH fit check
python -m research.article15.cross_source --run 20261208_0328
python -m research.article15.candle_latency_report --json <out.json>
python -m research.article15.verify_dashboard data/raw/live/presession/<run>
python -m pytest -q
```

**Overall (before this pass): PARTIAL.** Status per asset (data and model are judged separately; no common verdict):

| asset | DATA status | MODEL status | model on the dashboard (latest forecast 2026-12-08 run 03:28 UTC) |
|---|---|---|---|
| BTC | **PARTIAL**: source, closed-bar rules, metrics VERIFIED (independent re-computation, max rel. diff 6e−15); Binance latency not probed (bar age only) | **VALIDATED as incumbent**: EWMA94 kept, no model significantly better (Holm p = 1 vs EWMA94); tail calibration FAILED | EWMA λ 0.94, σ̂ 4.99 % per UTC day |
| GOLD | **PARTIAL**: XAUUSDT perp, metrics VERIFIED; < 1 year of history (percentile hidden, 228 < 250 forecasts) | **NOT_VALIDATED for XAUUSDT**: EWMA94 chosen on GLD (proxy, Holm p 0.16 for the best challenger); session clock from the XAUUSDT weekend study; tail calibration only on GLD (proxy) | EWMA λ 0.94 on the session clock, σ̂ 1.77 % per session |
| NQ | **PARTIAL**: ^NDX history VERIFIED vs Nasdaq official; MNQ contract, roll and CME calendar VERIFIED (2026) / PROVISIONAL (2027); Yahoo latency and closed-bar versions NOT_VALIDATED | **VALIDATED (point forecast)**: GJR-N beats EWMA94 on 2010–2025 validation (Holm p 2.3e−6) and on the test year with both estimators; tail calibration FAILED (1 %: 1.67×, 0.1 %: 5.0×) | GJR-GARCH(1,1) normal, estimator grid+pattern-v2, α 0.0224, β 0.8989, γ 0.1368, σ̂ 2.47 % per NYSE session |
| ES | as NQ | **VALIDATED (point forecast)** with a documented limit: α at its bound 0 in 267/300 refits, the bound is binding (LR median 8.5); tail FAILED (1.65×, 5.24×) | GJR-GARCH(1,1) normal, α 0.0000 (bound), β 0.8879, γ 0.1911, σ̂ 1.55 % per NYSE session |

Fixed in this pass (each with a test written first and failing before the fix):
1. **GARCH estimator did not reach the likelihood maximum** (grid-v1): up to 6.3 log-likelihood points short, next-day
   σ̂ off by up to 16 % (NQ, GJR) and 11.4 points (NQ, GARCH-N). New estimator grid+pattern-v2 (F, F.3); article 15
   re-run (trials T00244–T00268): every asset's decision unchanged. Fitting the likelihood correctly did NOT improve
   out-of-sample QLIKE (slightly worse for GARCH-t and GJR-N), which shows the old ranking did not come from estimation
   luck in favour of GJR.
2. **Roll could be triggered by an incomplete front-contract session**: only sessions where the front contract has
   every expected bar may decide now; an unconfirmed crossover gives INSUFFICIENT DATA, never an automatic roll (D).
3. **Tail warning was a hard-coded number**: now read from a versioned artifact
   (`research/article15/output/v2/tail_calibration.json`) and shown NOT VALIDATED when model, estimator or series do not
   match or the artifact is missing (I).
4. **Failed GJR fit**: never replaced by old parameters; a labelled EWMA94 fallback with WARNING (C.1).
5. **Yahoo serves two versions of closed bars**: found and measured (C.3); the dashboard re-checks the displayed session
   levels and last close against a second response.
6. **Misleading label** "z (vol-norm.)" renamed "ln(1+ROC)/(σ√k)" with its definition (E).
7. Final settlement of MNQ/MES read from CME (VERIFIED: cash, Special Opening Quotation on the third Friday or the first
   earlier day the index is published; raw `data/raw/cme/settlement_procedures_*`).

Not done / not verifiable now: latency in US hours, weekend, holiday, shortened session, roll week and after the
2026-12-12 CME change (C.2 schedule); which Yahoo version is correct; GJR with Student-t was never run; articles 8, 9,
12 still use grid-v1 (the NQ sensitivity A/B/C was re-run with v2 on 2026-12-08 06:40 UTC, row L#10: choice unchanged).

## B. Data source registry (current, per asset and metric group)

Every raw response is stored unchanged under `data/raw/` and never overwritten (`qqq.fetch_raw`, `binance._api_json` save
once, then read). One dashboard run = one folder `data/raw/live/presession/<YYYYMMDD_HHMM UTC>/`, which also holds
`results.json` (every displayed number), `gjr_fits_<NQ|ES>.json` (fit log) and, after verification,
`independent_check.csv`.

| asset | metric group | provider / endpoint | symbol | instrument | bar stamp | window fetched | timezone / session date |
|---|---|---|---|---|---|---|---|
| BTC | momentum, σ, ATR, PDH/PWH | Binance USD-M `GET /fapi/v1/klines` interval 1d | BTCUSDT | perpetual, last price | open time, UTC | now − 1100 days → now | UTC calendar day; bar closed when open + 1 d ≤ now |
| BTC | price, Asia/London, H4 swings | same, interval 15m | BTCUSDT | perpetual, last price | open time | now − 10 days → now | closed when open + 15 min ≤ now |
| GOLD | as BTC | same endpoints | XAUUSDT | perpetual, last price (listed 2025-12-11) | open time | as BTC | UTC day; σ on the **session clock** (Sat + Sun added to Monday) |
| NQ | momentum, σ | Yahoo `v8/finance/chart/%5ENDX?period1=915148800&period2=<now>&interval=1d` (same URL as `lab.data.qqq.YAHOO`) | ^NDX | Nasdaq-100 cash index | 09:30 New York (session open) | 1999-01-04 → now | NYSE session date = New York time + 6 h; the running bar is dropped |
| NQ | price, levels, Asia/London, H4 | Yahoo `…/MNQZ26.CME?range=60d&interval=15m` and a second `range=5d` response | MNQZ26 (front, K.1) | one Micro E-mini contract, never a continuous series | open time | 60 days | CME session = New York + 6 h (18:00 → 17:00) |
| NQ | ATR, PDH/PDL, PWH/PWL | Yahoo `…/MNQZ26.CME?range=6mo&interval=1d` | MNQZ26 | same contract | 00:00 New York; running bar stamped with data time | 6 months | CME session date |
| NQ | roll volume | Yahoo 15m of MNQZ26 and MNQH27 (closed bars, sessions that ended) | | | | 60 days | |
| ES | as NQ | as NQ | ^GSPC; MESZ26 / MESH27 | S&P 500 cash index; Micro E-mini S&P | as NQ | as NQ | as NQ |

Research data (article 15, fixed cut 2026-12-02): `data/processed/NDX_1d`, `SPX_1d` (Yahoo, raw
`data/raw/yahoo/NDX_chart_2026-12-05.json`, `SPX_…`), `BTCUSDT_last_1d`, `BTCUSDT_last_15m` (Binance), GLD
`data/raw/yahoo/GLD_chart_2026-12-07.json`; SHA256 in `research/article15/output/data_audit.json`. The live ^NDX/^GSPC
history equals `NDX_1d`/`SPX_1d` on all 7,024 common dates (max difference 0; N). Official cross-check source for
^NDX: Nasdaq Global Indexes (L.1). FRED NASDAQ100 is **not** used as ground truth (it holds daily highs/lows instead of
closes on 447 days of 2001–2005, L.1).

### B.1 Provenance, delay and licence per instrument (added 2026-12-08 P0 pass)

| instrument | provider → exchange | data type | timestamp | delay (evidence) | licence / use | known limitations | independent verification (C.5) |
|---|---|---|---|---|---|---|---|
| BTCUSDT perp | Binance USDⓈ-M REST `fapi/v1/klines`; archive `data.binance.vision` (SHA256 CHECKSUM files) → Binance Futures | last-trade OHLCV | open time, UTC, ms | next candle served 2–8 s after the close (4 candles, C.2b; NOT_VALIDATED until ≥ 100 + weekend) | Binance API terms: personal/research use; no redistribution of raw data (data/ is not on git) | REST and archive are the same provider; archive day files appear the next day | REST = archive on every price of 768 15m bars and 1,092 days (MATCH); volume differs on 3 days. Other venues Bybit/OKX: median 0.6–0.7 bp |
| XAUUSDT perp | Binance USDⓈ-M (listed 2025-12-11) → Binance Futures | last-trade OHLCV of a USDT-margined contract on gold; marked against Binance's XAUUSDT index | as BTC | as BTC; not probed | as BTC | not spot gold: index = weighted dxfeed XAU/USD (26.7 %), Kaiko XAUUSD (26.7 %), Pyth XAU (26.7 %), Massive XAU/USD (11.5 %), Hyperliquid GOLD perp (7.6 %), Binance XAUUSDT (0.8 %), all converted by a USDT/USD index (`/fapi/v1/constituents`, 2026-12-08 07:28 UTC); < 1 year history | REST = archive (MATCH); last vs index: median 4.6 bp, max 22 bp (15m close) |
| ^NDX, ^GSPC | Yahoo chart API (unofficial, no SLA) → Nasdaq / S&P DJI indices | index level, daily | session date (09:30 New York stamp) | cash session not yet probed (C.2) | Yahoo terms: personal use only; FRED series are copyrighted by Nasdaq / S&P DJI (personal use) | Yahoo has no published methodology or SLA | ^NDX vs Nasdaq official 1999–2012 and FRED after 2005; ^GSPC vs FRED SP500 2016–2026: median 2e−6 %, return corr 0.99999 (`data_audit.json`) |
| MNQZ26/H27, MESZ26/H27 | Yahoo chart API → CME Globex | last-trade OHLCV, one contract | open time (15m), 00:00 New York (1d) | 15m candle available 9–10 min after close in CME overnight hours (C.2; consistent with a 10-min delayed CME feed); US hours not yet observed | Yahoo terms (personal use); CME market data is licensed: no redistribution | two alternating versions of closed 15m bars (C.3); daily bar ≠ its own 15m bars on many sessions (C.5); NaN bars inside trading hours (C.5) | **none independent**: CME data (DataMine, settlement pages) is paid or under terms that forbid automated collection → NOT_VALIDATED; only Yahoo-internal consistency (C.5) |

"Real-time" is not claimed for any source.

Not mixed: momentum and σ of NQ/ES come from the cash index only; price, ATR and levels from one futures contract
only; no series is spliced across contracts or across instrument types.

## C. Data quality and provider latency

### C.1 Validation rules per block (code: `lab/live/checks.py`, `lab/live/presession.summarize`)

| rule | what | failure → status |
|---|---|---|
| V1/V8 `frame_problems` | UTC index, unique, increasing, on the 15m grid, no NaN, OHLC consistent (low ≤ open/close ≤ high, > 0) | INSUFFICIENT DATA (outliers \|r\| > 10 robust z only WARNING) |
| V2 `drop_live_row` | Yahoo's off-grid live row stamped with its data time is removed; any other off-grid row stays and fails V1 | — |
| V3 `closed_bars` | a bar is used only if open + 15 min ≤ provider data time (Binance: ≤ now) | excluded bars are named in the reason |
| V3 daily `closed_daily` | daily bar used only if its session date < current session date (Yahoo: New York + 6 h; Binance: UTC date) | |
| V4/V5 `freshness` | provider delay = now − provider data time; age = data time − end of last closed bar | delay > 15 min WARNING; > 60 min or age > 45 min (CME) / 30 min (Binance) STALE DATA; market closed → MARKET CLOSED |
| V6 `_daily_block` | enough closed daily bars (momentum 131, σ 131, ATR 30) and the last one is the expected previous session | INSUFFICIENT DATA |
| V7 `daily_window_gaps` | no missing NYSE session / calendar day inside the window used | INSUFFICIENT DATA |
| V9 levels | each level needs all its bars (PDH: expected previous session, no NaN; PWH: all sessions of the week; Asia/London: all 15m bars the venue schedule expects; H4 swing: 7 complete H4 bars) | that level INSUFFICIENT DATA |
| V10 `basis_check` | futures/cash ratio vs its 20-day median > 0.5 % | WARNING (contract switch or bad print) |
| V11 percentile | ≥ 250 σ forecasts | percentile hidden, WARNING |
| roll | K.3 + the completeness rule below | futures blocks INSUFFICIENT DATA |
| provider versions (new) | displayed session levels and last close recomputed from a second Yahoo response | differing level / price → WARNING with both values |
| GJR fit (new) | finite, positive forecast path ending at the next session; fit raises on non-finite input or likelihood | fallback EWMA94 shown, labelled "EWMA94 FALLBACK", volatility and momentum WARNING, tail line NOT VALIDATED |

A block in INCOMPLETE CANDLE, STALE DATA or INSUFFICIENT DATA shows its status and reason instead of numbers; other
blocks of the same market are still shown. Nothing is forward-filled, set to zero or replaced by an older value.

### C.2 Yahoo latency (probe `research/article15/candle_latency.py`, report `candle_latency_report.py`)

Four time points are kept apart: candle close (open + 15 min, scheduled); provider availability (unknown exactly: bounded
by the last poll where the candle was not yet closed and the first poll where it was); retrieval time (`recv_utc_s`);
dashboard calculation time (`results.json` `now_utc`). "Delay" below is the bound pair, never now − candle stamp.

Probe process: PID 18720 (launcher) / 2008 (Python), started 2026-12-08 01:57:59 UTC (08:57:59 Asia/Ho_Chi_Minh),
`--hours 20 --every 60`, ends ≈ 21:58 UTC; checkpoint `data/raw/live/latency/candles_state.json` (atomic replace), raw
`data/raw/live/latency/candles_20261208_0157.jsonl` (append-only; no error and HTTP 200 on every poll so far).

Snapshot 2026-12-08 03:30 UTC (10:30 Asia/Ho_Chi_Minh), report `research/article15/output/latency_snapshot_20261208.json`;
raw file SHA256 at that time `5a556af3240b3e8d…` (596 lines; grows while the probe runs). Window 01:57:59 → 03:30:00 UTC
= 20:58 → 22:30 New York (CME overnight session only). 372 polls, all HTTP 200, 0 errors; Yahoo delay field
`exchangeDataDelayedBy` absent in every response.

| ticker | polls | data age median / p90 / max (min) | candles with both bounds | delay lower bound median | upper bound median / p90 / max | share > 15 min | share > 60 min |
|---|---|---|---|---|---|---|---|
| MNQZ26 | 93 | 9.99 / 10.00 / 10.01 | 6 (closes 02:00 → 03:15 UTC) | 9.0 min | 10.0 / 10.0 / 10.0 min | 0 | 0 |
| MESZ26 | 93 | 9.99 / 10.01 / 10.03 | 6 | 9.0 min | 10.0 / 10.0 / 10.0 min | 0 | 0 |
| ^NDX | 93 | 268 / 305 / 314 (market closed: age of the last cash print, not a delay) | 0 | — | — | — | — |
| ^GSPC | 93 | 306 / 343 / 352 (market closed) | 0 | — | — | — | — |

Reading: in the observed hours a 15m futures candle becomes available 9–10 minutes after its close, consistent with
Yahoo carrying CME's 10-minute delayed feed. With the 15-minute WARNING threshold this leaves ≈ 5 minutes of margin.
Six candles per contract is a small sample.

**Update 2026-12-08 06:30 UTC (resume after a machine restart).** The first probe process stopped with the restart; its
last poll was 03:59:00 UTC (raw `candles_20261208_0157.jsonl`, 716 lines, final SHA256 `17cf63b9cea1cfbb…`, unchanged
since). Restarted from the checkpoint 2026-12-08 06:19 UTC (PID 11696, `--hours 24 --every 60`, ends ≈ 2026-12-09
06:19 UTC, now also polling MNQH27/MESH27), new raw file `candles_20261208_0619.jsonl`; log
`research/logs/candle_latency_20261208_restart.{out,err}`. Gap 03:59 → 06:19 UTC not observed (no data filled in).
Report over both files: `research/article15/output/latency_snapshot_20261208_0630.json`: 506 polls, all HTTP 200,
0 errors; 8 candles per Z26 contract with both bounds (closes 02:00 → 03:45 UTC): delay lower median 9.0 min, upper
median 10.0, upper max 10.02 min, none > 15 min; closed-bar versions: MNQZ26 10 of 12 candles seen twice had > 1
version (9 went back to an earlier one, close ≤ 0.75 pt), MESZ26 6 of 12 (close ≤ 0.25 pt); highs/lows identical.
Findings unchanged; still CME overnight hours only.

**Update 2026-12-08 07:31 UTC** (`latency_snapshot_20261208_0800.json`; report now gives P95/P99): 926 polls, all
HTTP 200, 0 errors. Delay bounds per candle (lower = last poll still without the candle, upper = first poll with it):

| ticker, window | candles | lower median | upper median / P90 / P95 / P99 / max (min) | > 15 min |
|---|---|---|---|---|
| MNQZ26, CME overnight | 13 (closes 02:00 → 07:15 UTC) | 9.0 | 10.0 / 10.0 / 10.0 / 10.0 / 10.0 | 0 |
| MESZ26, CME overnight | 13 | 9.0 | 10.0 / 10.0 / 10.0 / 10.0 / 10.0 | 0 |
| MNQH27, CME overnight | 5 | 10.0 | 11.0 / 11.0 / 11.0 / 11.0 / 11.0 | 0 |
| MESH27, CME overnight | 5 | 10.0 | 11.0 / 12.2 / 12.6 / 12.9 / 13.0 | 0 |

Closeout snapshot 08:25 UTC (`latency_snapshot_20261208_0840.json`): 1,250 polls, all HTTP 200, 0 errors; MNQZ26 /
MESZ26 17 candles each, upper bound median 10.0 min, max 10.02 / 10.04; MNQH27 / MESH27 9 each, max 12.0 / 13.0;
none > 15 min; revisions MNQZ26 10 of 21, MESZ26 6 of 21 (close ≤ 0.75 / 0.25 pt, highs/lows identical), H27 0 of 11.
13–17 candles is far too few for a P99; the percentiles are shown for completeness, not as estimates. Thin contracts
(H27) appear ≈ 1 minute later. Closed-bar versions: MNQZ26 10 of 17 candles seen twice had > 1 version, MESZ26 6 of 17;
H27 0 of 7. Status: **NOT_VALIDATED** (US open/cash session, weekend, holiday, roll week not yet observed).

Thresholds (unchanged, per asset, `presession.STALE_MIN` and `checks.freshness`), and why:
- CME futures 15m (NQ, ES): WARNING when the provider delay > 15 min, STALE when > 60 min or the last closed bar is
  older than 45 min. Observed delay is 10 min (feed delay) + up to 1 min; 15 min leaves ≈ 4 min for one missed poll /
  revision without false alarms; 45 min = three bars, beyond which session levels can miss a whole move. The page is
  a pre-session report read once, not an execution feed: a 10-minute-delayed price is acceptable for levels, not for
  orders.
- Binance 15m (BTC, GOLD): STALE when the last closed bar is older than 30 min (two bars); no provider delay field
  exists, and the probe does not cover Binance, so the threshold is a design choice, not a measurement.
- Daily series (momentum, σ): the last closed bar must be the expected previous session (calendar rule), not an age.

Status per source: **MNQ/MES 15m: NOT_VALIDATED** (only CME overnight hours of one day observed with the bound method;
US open, US cash session, weekend, the day after a CME holiday, the 2026-12-24 shortened session and the roll week are
pending). **^NDX/^GSPC: NOT_VALIDATED** (no cash session observed yet with the new probe). **Binance: not probed**
(data time = local clock; freshness uses bar age only). Thresholds unchanged (WARNING > 15 min, FAIL > 60 min).

Pending observations (re-run the same command; it resumes from the checkpoint and writes a new file):

| condition | first occurrence (UTC) | Asia/Ho_Chi_Minh |
|---|---|---|
| US cash open, first with the bound method | 2026-12-08 14:30 (inside the running probe) | 21:30 |
| weekend | 2026-12-11 22:00 → 12-13 23:00 | 12-12 05:00 → 12-14 06:00 |
| CME delayed-data policy change (cmegroup.com, logged-out visitors) | 2026-12-12 | 2026-12-12 |
| roll week (Z26 last trade day 12-18; probe default now includes H27) | 2026-12-14 → 12-18 | |
| shortened session (Christmas Eve, close 12:15 CT) | 2026-12-24 18:15 | 2026-12-25 01:15 |
| day after a CME holiday | 2026-12-27 23:00 (Sunday reopen) | 2026-12-28 06:00 |

Command: `python -m research.article15.candle_latency --hours 24 --every 60` then
`python -m research.article15.candle_latency_report`.

### C.2b Binance BTCUSDT USDⓈ-M latency (NEW 2026-12-08; kept apart from Yahoo/CME)

Probe: `python -m research.article15.candle_latency --binance BTCUSDT --hours 132` (same module and report as C.2,
separate process, raw `data/raw/live/latency/binance_candles_<start>.jsonl`, checkpoint
`binance_candles_state.json`; Yahoo files and checkpoint untouched). Method:
- `GET /fapi/v1/klines?symbol=BTCUSDT&interval=15m&limit=5` (weight 1) in a burst around each 15m close:
  −3, +0.5, 1, 1.5, 2, 3, 5, 8, 13, 20, 30, 60, 120, 300, 600 s (15 requests per 15 min ≈ 1 weight/min; limit 2,400/min).
  The probe stops by itself on HTTP 418/429.
- **Closed** = the first response that also holds the next candle (Binance rolled over). The first poll with it gives
  the upper bound, the poll before (without it) the lower bound ("last unavailable"); the exact moment inside that
  interval is unknown. The interval width comes from the polling schedule, not from Binance.
- **Clock:** delays are on Binance's clock: `GET /fapi/v1/time` once per burst; offset = serverTime − local midpoint;
  uncertainty = round trip / 2, stored per candle. This machine's clock is **3.45–3.65 s behind Binance** (6 checks,
  median round trip 0.38 s). The first run (08:34 UTC, raw `binance_candles_20261208_0834.jsonl`, SHA256
  `b3e7e09d…`, kept) scheduled the burst on the local clock, so its dense polls fell ≈ 4 s late (bounds still correct,
  in server time); fixed (`burst_schedule`, test first) and restarted 08:56 UTC (PID 10084, until ≈ 2026-12-13 20:56
  UTC, i.e. covers the weekend).
- Every poll stores the verbatim body, its SHA256, HTTP status, `x-mbx-used-weight-1m`, local send/receive and server
  receive time, and all closed rows (revision check). Candles that roll out of the 5-row window between polls are
  recorded as `candles_not_observed`, never filled.

Snapshot 2026-12-08 11:40 UTC (`research/article15/output/latency_snapshot_20261208_1140.json`, key `binance`;
earlier snapshot `..._0942.json` with 4 candles kept):

| quantity | value |
|---|---|
| polls / HTTP 200 / errors / stops (418/429) | 179 / 179 / 0 / 0; highest `x-mbx-used-weight-1m` seen: 10 of 2,400 |
| candles with both bounds (weekday only, closes 08:45 → 11:30 UTC) | **12** |
| availability intervals (s after close, server clock), by close time | 08:45 [5.54, 5.98] · 09:00 [2.11, 2.95] · 09:15 [5.17, 8.17] · 09:30 [1.65, 2.16] · 09:45 [3.19, 5.18] · 10:00 [1.78, 2.17] · 10:15 [1.65, 2.16] · 10:30 [1.19, 1.67] · 10:45 [2.19, 3.16] · 11:00 [5.15, 8.16] · 11:15 [2.17, 3.19] · 11:30 [3.19, 5.18] |
| lower bound median; upper bound median / max | 2.18 s; 3.17 s / 8.17 s |
| P90 / P95 / P99 | **not reported**: n = 12 < 100 / 200 / 1000 |
| polling-interval uncertainty (interval width) median / max | 0.90 s / 3.0 s (set by the burst grid +3 → +5 → +8 s, not by Binance) |
| clock uncertainty (round trip / 2) median | 0.09 s; offset between checks 3.45–3.67 s, changes within the per-check uncertainty |
| candles not observed | 0 |
| revisions of closed candles | 16 candles seen in ≥ 2 polls after closing, **0** with a changed OHLCV |

Three separate quantities (do not add them up as one "latency"): (1) **provider latency** = the unknown moment inside
each interval; measured fact: in 12/12 candles the next candle was not served at the poll ≈ +1.2 s or earlier and
was served by +8.2 s; (2) **polling uncertainty** = interval width, a property of this probe's schedule; (3) **clock
uncertainty** ≈ 0.1 s, the error of mapping local time to Binance time. Revision check horizon: a closed candle stays
in the 5-row response for about 1 hour after its close; a revision later than that would not be seen by this probe
(the official archive comparison, C.5, covers the long horizon: MATCH).

Reading (12 candles on one weekday morning, not a distribution): the REST API served the next 15m candle 1.2–8.2 s
after the close; no closed candle changed afterwards. This is far below the 30-minute staleness rule of the dashboard (C.1). Status
**NOT_VALIDATED** until ≥ 100 candles, a weekend (2026-12-12/13) and a volatile period are observed. Not observed:
weekend, high-volatility minutes (liquidations), Binance maintenance windows, any HTTP 418/429.

Side finding: the local clock is ≈ 3.5 s behind real time. The dashboard decides "closed" with the local clock and
open + 15 min ≤ now, so a slow clock is the safe direction (a bar is used ≈ 3.5 s later, never early); the Yahoo
probe's bounds (60 s polling) are shifted by the same 3.5 s (stated, not corrected). Resync needs the owner
(`w32tm /resync`, administrator).

### C.3 Closed-bar revisions: Yahoo serves two versions (NEW, VERIFIED as a provider behaviour)

- Consecutive dashboard runs (raw `20261208_0209`, `_0213`, `_0223`) returned different values for thousands of closed
  15m bars of the same contract over the whole 60-day window: MNQZ26 0213 → 0223: 4,173 of 5,671 bars differ (open
  2,613, close 2,214, volume 3,816, high 8, low 9); MESZ26 0209 → 0213: 3,002 bars. Median difference 2 ticks
  (MNQ 0.5 pt, MES 0.25 pt); volume differs by a median 0.02 %. A few highs/lows differ a lot: MNQZ26 bar 2026-10-15
  03:30 New York high 30,182.75 in one version, 29,862.25 in the other (−1.1 %).
- 16 requests within 30 s (`research/article15/yahoo_versions.py`, raw `data/raw/live/yahoo_versions/20261208_0238*`)
  all returned the same version; the probe (one poll per minute) sees the most recent closed candles alternate between
  two versions: MNQZ26 5 of 5 candles seen twice had two versions and went back to an earlier one (close differs ≤ 0.75
  pt, high/low identical). "Two identical polls in a row" is therefore NOT proof that a candle is final.
- Session volume for the roll changes with the version (MNQZ26 session 2026-12-07: 3,716,842 vs 3,756,032): far from
  the crossover (next/front 0.4 %) this cannot change the contract.
- Which version is right is NOT_VALIDATED (no second provider for CME 15m bars without payment).
- Handling: the dashboard compares its displayed session levels and last close with a second response (C.1); the report
  of the probe counts versions per candle (`revisions`). No value is averaged or chosen.

### C.5 Cross-source validation (NEW 2026-12-08; script `research/article15/cross_source.py`)

Reference: raw responses of dashboard run `data/raw/live/presession/20261208_0328/`; other sources saved verbatim in
`data/raw/crosscheck/20261208_0328/` (Binance archive files checked against their SHA256 CHECKSUM). Output
`research/article15/output/cross_source/cross_source_20261208_0328.json` (MAE, RMSE, max deviation, median / p99 / max
relative difference in bp, exact-match share, matched-bar share, duplicates, order, timezone per field). Only equivalent
data are judged MATCH / DISAGREEMENT; other venues and the index give statistics only (no source is taken as right).

| pair | kind | bars compared | result |
|---|---|---|---|
| BTCUSDT 15m REST vs archive, 2026-11-29 → 12-06 | same instrument, same provider, independent channel | 768 (archive for 12-07 not yet published, excluded) | **MATCH**: O/H/L/C/volume identical on every bar; no missing, duplicate or out-of-order bar |
| BTCUSDT 1d REST vs archive, 2023-12-05 → 2026-11-30 | same | 1,092 | prices identical on every day; **volume DISAGREEMENT** on 3 days (max 1.2 %, 2025-01-14); volume is not used by any BTC metric |
| XAUUSDT 15m and 1d REST vs archive | same | 768 / 355 | **MATCH** (all fields) |
| BTCUSDT 15m Binance vs Bybit BTCUSDT linear perp | other venue, same contract type | 864 | close: median 0.67 bp, p99 3.2 bp, max 5.7 bp; high/low max 34 / 29 bp (single-venue wicks); 15m return corr 0.9999 |
| BTCUSDT 15m Binance vs OKX BTC-USDT-SWAP | other venue | 864 | close median 0.60 bp, p99 2.7 bp, max 7.5 bp; low max 41 bp; corr 0.9999 |
| XAUUSDT 15m last vs Binance XAUUSDT index | price formation | 864 | close median 4.6 bp, p99 11.3 bp, max 22 bp; high max 110 bp (wick on the perp); return corr 0.986. The perp trades at a small, varying premium to its index: it is not "the" gold price |
| MNQZ26: 15m bars aggregated per **complete** CME session vs Yahoo's daily bar of the same contract | same instrument, same provider | 46 sessions 2026-09-29 → 12-04 | **DISAGREEMENT**: high equal on 97.8 %, low 91.3 %, open 80.4 %, close 19.6 % (median 6.9 bp, max 116 bp); worst: 10-30 the 15m high 29,562 vs daily 29,180.75 (the 15m value equals the 10-29 daily close: likely a misplaced print, unverifiable); 10-19 daily open/low ≈ 1 % below any 15m bar |
| MESZ26: same | same | 47 | **DISAGREEMENT**: high 97.9 %, low 93.6 %, close 17 % equal (median 6.8 bp, max 57 bp) |

Reading: Binance data are internally consistent and agree with two other venues to < 1 bp at the median; the remaining
differences are venue basis and wicks. The Yahoo futures daily close is usually NOT the last 15m close (likely a
settlement-type value; not documented by Yahoo), and on some sessions Yahoo's daily high/low disagree with its own 15m
bars. Neither version can be checked without CME data → MNQ/MES levels stay **NOT_VALIDATED** at the provider level.

Consequence on the dashboard (new check, test first; `presession.daily_intraday_check`): PDH / PDL (from the daily bar)
are compared with the same session's 15m high / low when that session is complete; a difference makes the level
WARNING with both values (the displayed value is not replaced); an incomplete session adds "not cross-checked".
Tests `tests/test_roll.py::test_daily_intraday_check_*` (2).

Also found in run `20261208_0732` (07:32 UTC): Yahoo returned NaN for MNQZ26 / MESZ26 bars 04:15–04:45 UTC
(23:15–23:45 New York, CME open; the 03:28 run did not yet have those bars, and the probe was down at that time). The
dashboard showed Asia H/L as INSUFFICIENT DATA ("13 of 16 15m bars"), i.e. failed closed as designed.

### C.4 Other data facts

- Yahoo returns NaN placeholder rows at weekends and in the daily CME halt, and NaN bars inside trading hours for the
  thin next contract (no trade in that 15 minutes); placeholder rows are removed, never filled.
- Yahoo daily futures volume is duplicated on some days (12-03 = 12-04 in two files); roll volume uses 15m bars.
- Yahoo daily futures bar of the previous session can have a missing close in the evening (2026-12-08 02:09 UTC): PDH/PDL
  then INSUFFICIENT (test `test_roll.py`).
- Thanksgiving 2026: Yahoo has no futures bar from Wed 23:00 CT to Fri 08:15 CT although CME traded; levels needing them
  are INSUFFICIENT and the roll ignores those sessions (front incomplete).

## D. CME calendar and futures roll

Calendar facts, sources and hashes: section K (unchanged; MNQ/MES specs and last trade days VERIFIED from CME API,
2026 closures VERIFIED, 2026-12-24 → 2027 PROVISIONAL, final-settlement method and the Saturday "05:00 open" events
NOT_VALIDATED). Rule used: `cme_calendar.LAST_TRADE` (third Friday only beyond H28, labelled NOT_VALIDATED); closures in
`checks.cme_open`.

Roll rule (`presession.choose_contract`, `session_volumes`, `session_completeness`):
1. Candidates: the first two quarterly contracts whose CME last trade date is after the current session date.
2. Session volume = sum of the volumes of CLOSED 15m bars of a CME session (18:00 → 17:00 New York, keyed by New York
   + 6 h), only sessions that ended by the provider data time.
3. **(new)** A session may decide only if the FRONT contract has every bar the CME schedule expects in it, with close and
   volume (`session_completeness`). A missing front bar lowers its volume and could fake a crossover; missing next-contract
   bars only delay a roll.
4. Use the next contract from the session after the first complete session where its volume is larger; never switch back.
5. INSUFFICIENT DATA (no contract, futures blocks hidden) when no complete session with both volumes exists in the last
   5 business days, or when the newest sessions are incomplete and one of them shows the next contract ahead
   ("crossover not confirmed, no automatic roll"). The reason names the sessions.
Tests: `tests/test_roll.py` (17), `tests/test_checks.py` (roll cases). Today (raw `20261208_0223`): front MNQZ26 / MESZ26;
incomplete front sessions in the 60 days: 2026-09-28 (window start), 11-26, 11-27 (Yahoo Thanksgiving gap), MES also
11-05; last complete session 12-07: MNQZ26 3,756,032 vs MNQH27 18,243; MESZ26 1,664,492 vs MESH27 6,774.

## E. Dashboard metrics: exact formulas (code `lab/live/presession.py`; independent re-computation J)

Notation: C_t close of the last closed daily bar of the momentum/σ series (BTC, GOLD: Binance 1d last price; NQ: ^NDX;
ES: ^GSPC); r_t = ln(C_t / C_{t−1}); σ̂ = forecast of the next observation's return standard deviation (F). All values
in price units of the instrument unless stated.

| metric | formula | input / lookback | unit | kind |
|---|---|---|---|---|
| price | close of the last closed 15m bar | BTC/GOLD perp 15m; NQ/ES the chosen contract 15m | price | descriptive |
| ROC_n | C_t / C_{t−n} − 1, n = 130 (long), 65 (mid), 14 (short), 2 (very short) daily bars | momentum series | fraction (shown %) | descriptive (input of the article 13 rule) |
| "ln(1+ROC)/(σ√k)" (formerly labelled z) | ln(1 + ROC_n) / (σ̂ · √k); k = n on the calendar clock; GOLD: number of distinct sessions spanned by the last n daily returns | as ROC; σ̂ of the next observation | dimensionless | descriptive, **not** a z-score of a fitted distribution; arrow UP/DOWN at ±0.5 is a display threshold, not validated |
| σ̂ | F.1 (BTC, GOLD), F.2 (NQ, ES) | | fraction per UTC day (BTC), per session (GOLD), per NYSE session (NQ, ES); not annualised | volatility forecast |
| percentile | 100 · #{last 730 σ̂ values < current σ̂} / 730 (the 730 values include the current one); LOW < 20, HIGH > 80 | own σ̂ path (GJR: out-of-sample monthly fits) | % | descriptive |
| ATR(14, D1) | TR_t = max(H−L, \|H−C_{t−1}\|, \|L−C_{t−1}\|); ATR_t = ATR_{t−1} + (TR_t − ATR_{t−1})/14, seeded with the first bar's H−L (pandas ewm, adjust=False; not the SMA seed of Wilder's book; the seed weight after 125 bars is (13/14)^125 ≈ 1e−4) | perp 1d (1100 d) / contract 1d (6 mo) | price | descriptive |
| PDH / PDL | high / low of the last closed daily bar, only if it is the expected previous session (Binance: yesterday UTC; CME: previous NYSE session) and has no NaN | level daily | price | level |
| PWH / PWL | max high / min low of the daily bars dated Monday..Sunday of the previous week; all sessions present (7 Binance days; NYSE sessions of that week) | level daily | price | level |
| Asia H/L, London H/L | max high / min low of 15m bars with open in [20:00, 00:00) / [02:00, 05:00) New York of the most recent window that ended by the data time and in which the venue trades; every expected bar present | 15m | price | level |
| H4 swing H/L | 4h bars resampled from 15m (UTC 00/04/…); swing high = high strictly above the 3 highs before and after; known 4 h after bar i+3 opens; the 7 H4 bars around it complete | 15m (10 d Binance, 60 d CME) | price | level |
| distance %, in ATR | (level / price − 1)·100; (level − price)/ATR | | %, ATR | descriptive |
| basis check | (F_t / S_t) / median of the previous 20 ratios − 1 | contract 1d vs cash 1d | fraction | data check |
| funding | not shown (stated on the page) | | | — |

The page does not compute any backtest performance or position recommendation; the position calculator is arithmetic on
user inputs.

## F. Volatility models: exact specification

Common to all: input r_t = ln(C_t/C_{t−1}) of daily closes (BTC: Binance UTC day; NQ/ES: cash index NYSE session; GOLD
research: GLD NYSE session), **no demeaning** (conditional mean 0, ε_t = r_t), forecast horizon one observation ahead,
σ̂ known at the close of t for t+1; NaN returns are not filled (a fit on non-finite input raises). Code
`lab/signals/volatility.py`. Research evaluation: `research/article15/run.py` (design E.0 below, declared before results).

| model | variance forecast h_{t+1} | parameters / estimation | initialisation | refit | in article 15 |
|---|---|---|---|---|---|
| RW30 (moving average) | (1/30) Σ_{i=0}^{29} r_{t−i}² | none | — | — | benchmark, all assets |
| EWMA94 | λ h_t + (1−λ) r_t², λ = 0.94 | fixed | h_{31} = mean(r_1², …, r_30²) (first 30 returns of the series used) | — | incumbent, all assets |
| EWMA-opt | same, λ chosen on the training period from 0.850, 0.855, …, 0.995 by minimum QLIKE loss | λ grid | as EWMA94 | once (train) | all assets |
| GARCH-N | ω + α r_t² + β h_t, ω = (1−α−β)·v̄ | Gaussian QML, variance targeting v̄ = mean r² of the training returns; α ∈ [0, 0.3], β ∈ [0.5, 0.999), α+β < 0.999 | h_1 = v̄, filtered from the first return of the series | first trading day of each month, expanding window (returns before that day) | all assets |
| GARCH-t | as GARCH-N, innovations standardised Student-t with ν ∈ {4,5,6,7,8,10,12,15,20,30,60} (variance h) | t QML; ν from the grid | as GARCH-N | monthly | all assets |
| GJR-N | ω + (α + γ·1[r_t < 0]) r_t² + β h_t, ω = (1 − α − β − γ/2)·v̄ | Gaussian QML, α, γ ∈ [0, 0.3], β ≥ 0.5, α + β + γ/2 < 0.999 (covariance stationarity for symmetric innovations) | as GARCH-N | monthly | all assets |
| GJR-t | as GJR-N, innovations standardised Student-t (variance h), ν from the GARCH-t grid | t QML; α, γ ∈ [0, 0.3], β ≥ 0.5, α + β + γ/2 < 0.999; grid then pattern search over (α, β, γ) at the grid's ν (grid+pattern-v2) | as GARCH-N | monthly | benchmark v3 (G.v3), all assets |
| EGARCH-N | ln h_{t+1} = (1−β)(ln v̄ + c) + β ln h_t + α(\|z_t\| − √(2/π)) + γ z_t, z_t = r_t/√h_t | Gaussian QML; c ∈ [−1, 1], α ∈ [0, 0.5], β ∈ [0.5, 0.999], γ ∈ [−0.5, 0.5]; positivity by construction (log variance), stationary for \|β\| < 1; coarse grid (3·7·6·9 points) then 4-d pattern search (3⁴ neighbourhood, step 0.01 halved to < 1e−4, stop when no gain > 1e−9) — `fit_egarch` | h_1 = v̄ (mean r² of the training returns); ln h clipped to ln v̄ ± 30 (never reached in the audited fits) | monthly | benchmark v3, all assets. γ < 0: falls raise variance; positive returns may LOWER variance (what GJR's α ≥ 0 forbids) |
| HAR-RV | b_0 + b_d RV_t + b_w mean(RV_{t−4..t}) + b_m mean(RV_{t−21..t}), floor 1 % of mean RV | OLS on expanding window, targets up to the refit day | — | monthly | BTC only (RV from Binance 15m) |

Log-likelihood maximised (Gaussian, constants dropped): ℓ = −½ Σ_t [ln h_t + r_t²/h_t]; Student-t: ℓ = Σ_t [c(ν) − ½ ln h_t
− (ν+1)/2 · ln(1 + r_t²/((ν−2) h_t))], c(ν) = lnΓ((ν+1)/2) − lnΓ(ν/2) − ½ ln(π(ν−2)).

Estimator (`ESTIMATOR_VERSION`):
- **grid-v1** (article 15 run of 2026-12-07, trials T00198–T00222, T00226–T00243): coarse grid (step 0.01 GARCH-N;
  0.02 GJR/GARCH-t, ν grid), then a fine grid (step/10 GARCH-N, step/5 others) spanning ±1 coarse step around the best
  coarse point, same constraints. No optimizer, no convergence criterion.
- **grid+pattern-v2** (from 2026-12-08, dashboard and article 15 re-run, F.3): the same grids, then a pattern search
  from the grid optimum: evaluate the 5^k neighbourhood (offsets −2…2 steps) of (α, β[, γ]) at fixed ν, move to the best
  feasible point, halve the step when the centre is best; start step 0.002, stop when the step < 1e−4 (convergence:
  no improvement > 1e−9 in ℓ at step < 1e−4). Monotone in ℓ; never leaves the feasible region.
- Both raise ValueError on non-finite returns or when no grid point has a finite likelihood; a failed fit is never
  replaced by default or old parameters.
- EGARCH independent check (`research/article15/egarch_audit.py`, own scalar likelihood + Nelder–Mead from 4 starts,
  2026-12-08): log-likelihood gap independent − production ≤ 0.00024 on NQ (2,800 and 7,000 returns), ES 7,000, BTC
  1,500, GOLD 5,000; parameters equal to 3–4 decimals; no estimate on a bound. ES full sample: α 0.147, β 0.970,
  γ −0.144. Tests: parameter recovery incl. negative γ, no look-ahead, positive forecasts, fail on NaN/inf
  (`tests/test_volatility.py`, 4 EGARCH/GJR-t tests).

### F.3 Fit audit (NEW): the grid did not always reach the maximum; α = 0 is a binding constraint

Independent audit `research/article15/garch_fit_audit.py` (own scalar likelihood and Nelder–Mead from 4 starts; relaxed
region α ≥ −γ for diagnosis only). Output `research/article15/output/garch_fit_audit.csv/.json` (v1) and `_v2` (v2).
Refits audited: every January refit plus every March/June/September/December refit where v1 put α at 0.

| series (refits audited) | estimator | max LL gap to independent optimum | median gap | refits with gap > 0.1 | max \|σ̂ diff\| next day | refits α = 0 | LR (α < 0 allowed) median / max | max \|σ̂ relaxed / constrained − 1\| |
|---|---|---|---|---|---|---|---|---|
| NQ 1999– (A), 31 | grid-v1 | 6.33 | 0.233 | 19 | 16.2 % | 8 | 0.17 / 0.48 | 16.2 % (includes the v1 gap) |
| | **grid+pattern-v2** | **0.025** | 0.0001 | **0** | **0.44 %** | 8 | 0.17 / 0.48 | 1.5 % |
| NQ 2006– (B), 66 | grid-v1 | 0.30 | 0.037 | 12 | 2.8 % | 61 | 3.3 / 5.8 | 4.3 % |
| | **grid+pattern-v2** | **0.0001** | 0.00003 | **0** | **0.18 %** | 59 | 3.3 / 5.8 | 3.8 % |
| ES 1999–, 112 | grid-v1 | 1.99 | 0.069 | 45 | 3.7 % | 108 | 8.5 / 15.6 | 11.4 % |
| | **grid+pattern-v2** | **0.0005** | 0.0001 | **0** | **0.10 %** | 109 | 8.45 / 15.65 | 12.9 % |

Files: `research/article15/output/garch_fit_audit.csv/.json/.log` (v1), `garch_fit_audit_v2.*` (v2), run 2026-12-08
02:30–03:05 UTC. LR = 2·(ℓ_relaxed − ℓ_constrained); χ²(1) 5 % critical value 3.84.

Reading:
- **grid-v1 stopped short of the likelihood maximum** on many refits (largest gap 6.3 log-likelihood points, NQ; next-day
  σ̂ off by up to 16 %). Root cause: coarse points just beyond α + β + γ/2 < 0.999 are dropped, and the fine grid spans one
  coarse step only, so a maximum near the persistence bound (β ≈ 0.936 for NQ in 2010) is not reached. Same defect in
  GARCH-N (`fit_garch`: NQ with 2,000 returns, gap 11.4). Fixed by grid+pattern-v2; test
  `test_pattern_search_reaches_the_maximum_the_grid_misses_near_the_persistence_bound`.
- **α = 0 is a real constrained optimum**, not a convergence failure: the independent Nelder–Mead also ends at α ≈ 0 on
  every such fit. With α allowed below 0 (only α + γ ≥ 0), the likelihood prefers α < 0 (positive returns lower next-day
  variance): ES likelihood-ratio median 8.5 (max 15.6, i.e. significant), NQ-B median 3.3. The bound is therefore
  binding and the model form, not the optimizer, is the limit. The bound is not relaxed (doing so changes the model and
  would need its own pre-declared test). The dashboard shows "on constraint alpha=0" and logs `active_bounds` per fit.
- No fit raised an error in any run (fit failure rate 0 of all refits in article 15 v1, v2 and the dashboard).

## G. Model comparison and statistical tests (article 15, estimator grid+pattern-v2)

Script `research/article15/rerun_v2.py`, run 2026-12-08 02:47 → 03:25 UTC; outputs `research/article15/output/v2/`
(`validation_<asset>.csv`, `test_<asset>.csv`, `params_<asset>.csv`, `params_full_<asset>.csv` = every refit with its
active bounds, `forecasts_<asset>.csv`, `v1_vs_v2.csv`, `summary.json`); log `output/rerun_v2.log`; trials
**T00244–T00268** (`a15_vol_forecast` 0.2.0, one row per asset × model; v1 rows T00198–T00222 kept).

Protocol (identical for all models of an asset; design E.0, declared before the first results): same target
(BTC: next UTC day 15m realised variance; NQ/ES/GOLD: next session r²), same horizon (one day / session), same
information set (forecast for t uses data before t), same validation days (days where every model has a forecast),
loss L = x/h + ln h (QLIKE up to a constant), DM test with Newey–West (5 lags) on loss differences, Holm correction
over the models; decision rule `run.decide`. Test year 2025-12-03 → 2026-12-02 is the opened holdout, used only for the
declared sign check.

| asset | validation (days) | QLIKE RW30 / EWMA94 / EWMA-opt / GARCH-N / GARCH-t / GJR-N / HAR-RV | best | gain vs EWMA94 (Holm p) | test gain vs EWMA94 | high-vol tercile gain vs RW30 (GJR / EWMA94) | decision |
|---|---|---|---|---|---|---|---|
| BTC | 2023-01-01 → 2025-12-02 (1,067) | 0.610 / 0.511 / 0.568 / 0.453 / 0.487 / 0.448 / **0.414** | HAR-RV | 0.097 (1.0) | +0.029 | 0.048 / 0.048 | **KEEP EWMA94** (no significant winner) |
| NQ | 2010-01-04 → 2025-12-02 (4,004) | 1.644 / 1.594 / 1.600 / 1.563 / 1.567 / **1.529** / — | GJR-N | 0.065 (2.3e−6) | +0.045 | 0.107 / 0.048 | **GJR-N** |
| ES | same (4,004) | 1.749 / 1.679 / 1.682 / 1.631 / 1.637 / **1.588** / — | GJR-N | 0.091 (1.3e−4) | +0.113 | 0.146 / 0.066 | **GJR-N** |
| GOLD (GLD) | 2013-01-02 → 2025-12-02 (3,250) | 1.563 / 1.523 / 1.520 / **1.506** / 1.507 / **1.506** / — | GARCH-N = GJR-N | 0.017 (0.16) | −0.009 | — | **KEEP EWMA94** (no significant winner) |

Other columns (same files): MSE of variance, mean truth/forecast, Mincer–Zarnowitz slope, years better than RW30
(NQ GJR 14/16, ES 14/16), gain after a 3σ shock, Kupiec tests at 5 % and 1 %. All models except EWMA-opt beat RW30 on
NQ/ES/GOLD after Holm; on BTC no model is significantly better than RW30 after Holm (EWMA-opt p 0.009 but worse than
EWMA94).

v1 → v2 (`v1_vs_v2.csv`): decisions identical for all four assets. Validation QLIKE of the fitted models moved by
−0.0014 … +0.026 (BTC GARCH-t 0.461 → 0.487, NQ GARCH-t 1.553 → 1.567, NQ GJR-N 1.5265 → 1.5293). Holm p of GJR-N vs EWMA94:
NQ 2.4e−6 → 2.3e−6, ES 1.1e−4 → 1.3e−4.

Stability and convergence (v2, `params_full_*.csv`): fit failures 0 of 2,664 refits. Constraint hits:
- ES GJR-N: α = 0 in 267/300 refits (binding, F.3).
- NQ GJR-N: 85/300.
- NQ GARCH-N: 90/300 (persistence ≥ 0.997).
- NQ GARCH-t: 177/300 (ν at 60 or persistence ≥ 0.997).
- BTC GARCH-t: 51/59 at ν = 4, the lowest grid value, so ν is not identified there.

Parameter ranges over all refits:
- NQ GJR-N: α 0–0.025, β 0.889–0.956, γ 0.055–0.162.
- ES GJR-N: α 0–0.005, β 0.838–0.937, γ 0.114–0.222.

### G.v3 Benchmark v3 — design declared 2026-12-08 07:25 UTC (file time), BEFORE any GJR-t or EGARCH out-of-sample result (run started 07:26 UTC)

Purpose: add the two GARCH-family models still missing (GJR-t; EGARCH-N, which can express "positive returns lower
variance", the restriction that binds GJR's α = 0 for ES, F.3) and report effect sizes with confidence intervals.
- Same series, periods, target, horizon, information set, loss and refit schedule as v2 (E.0, G). Forecasts of the
  v2 models are read unchanged from `output/v2/forecasts_<asset>.csv` (not re-estimated); GJR-t
  (`garch_family_forecast(asym=True, dist="t")`, grid+pattern-v2) and EGARCH-N (`egarch_forecast`, F) are added with
  the same `min_days` and monthly expanding refit. Evaluation days = days on which every model has a forecast.
- Added columns: MAE of variance; mean loss gain vs EWMA94 with a 95 % CI (Newey–West 5 lags, ±1.96 s.e.); DM status
  (`IDENTICAL_FORECAST` when two forecasts are equal on every day: p-value NaN, excluded from Holm, never 0 or 1);
  gain vs EWMA94 by tercile of the RW30 forecast (low / mid / high; known before the day, no look-ahead).
- Holm over all models of the asset (8 or 9 → more conservative than v2). Decision rule `run.decide` unchanged.
- **Selection-bias rule (declared):** GJR-t and EGARCH were added after v1/v2 results were seen. If v3 picks a
  different model than v2 for an asset, the dashboard is NOT changed in this pass; the result is reported as
  "pending owner approval". The test year is the opened holdout (sign check only).
- Trials: one row per asset × NEW model (GJR-t, EGARCH-N), strategy `a15_vol_benchmark_v3` 0.3.0; v2 models are not
  re-logged (not re-estimated). Outputs `research/article15/output/v3/`.

#### G.v3 Results (run 2026-12-08 07:26 → 07:53 UTC, log `output/v3/run.log`, trials T00287–T00294)

Fit failures: 0 of 1,776 new refits (888 per model). Validation periods and days as G (BTC 1,067; NQ, ES 4,004; GOLD 3,250).
Gain = mean QLIKE loss of EWMA94 − loss of the model (> 0: better than EWMA94), 95 % CI from Newey–West s.e.

| asset | model | QLIKE | gain vs EWMA94 [95 % CI] | Holm p vs EWMA94 | gain low / mid / high-vol tercile | test-year gain | MZ slope | 1 % exceed. (nominal 1 %) |
|---|---|---|---|---|---|---|---|---|
| BTC | EWMA94 (page) | 0.511 | — | — | — | — | 0.66 | 3.9 % |
| | HAR-RV (best) | 0.414 | 0.097 [−0.068, 0.262] | 1.0 | 0.219 / 0.014 / 0.058 | +0.029 | 0.59 | 1.6 % |
| | GJR-t | 0.478 | 0.033 [−0.051, 0.117] | 1.0 | 0.116 / −0.001 / −0.015 | +0.019 | 0.70 | 2.6 % |
| | EGARCH-N | 0.450 | 0.061 [−0.092, 0.215] | 1.0 | 0.188 / −0.006 / 0.002 | +0.018 | 0.80 | 1.5 % |
| NQ | GJR-N (page) | 1.5293 | 0.065 [0.039, 0.090] | 2.9e−6 | 0.097 / 0.038 / 0.060 | +0.045 | 0.86 | 1.67 % |
| | GJR-t | 1.5319 | 0.062 [0.037, 0.088] | 8.0e−6 | 0.091 / 0.039 / 0.057 | +0.030 | 0.85 | 1.80 % |
| | **EGARCH-N** | **1.5276** | 0.067 [0.045, 0.089] | 2.2e−8 | 0.087 / 0.047 / 0.066 | +0.051 | 1.11 | 1.77 % |
| ES | GJR-N (page) | 1.5884 | 0.091 [0.048, 0.134] | 1.9e−4 | 0.116 / 0.077 / 0.079 | +0.113 | 0.85 | 1.65 % |
| | GJR-t | 1.5927 | 0.087 [0.045, 0.129] | 2.2e−4 | 0.106 / 0.075 / 0.079 | +0.106 | 0.84 | 1.92 % |
| | **EGARCH-N** | **1.5864** | 0.093 [0.049, 0.137] | 1.9e−4 | 0.097 / 0.078 / 0.104 | +0.109 | 1.40 | 1.95 % |
| GOLD (GLD) | EWMA94 (page) | 1.5233 | — | — | — | — | 0.64 | 2.5 % |
| | GARCH-N = GJR-N (best) | 1.5057 | 0.017 [0.001, 0.033] | 0.24 | 0.048 / 0.003 / −0.001 | −0.009 | 0.73 | 1.6 % |
| | GJR-t | 1.5065 | 0.016 [−0.000, 0.032] | 0.24 | 0.052 / 0.003 / −0.007 | −0.013 | 0.75 | 1.6 % |
| | EGARCH-N | 1.5237 | −0.001 [−0.033, 0.031] | 1.0 | 0.028 / 0.009 / −0.041 | −0.006 | 0.79 | 1.7 % |

CIs are per comparison (not multiplicity-adjusted); significance is judged by the Holm p only (GOLD GARCH-N: CI
excludes 0, Holm p 0.24 → not significant).

Full tables (MSE, MAE, Kupiec 5 % / 1 %, years better than RW30, gain after 3σ shocks, DM status):
`output/v3/validation_<asset>.csv`, `test_<asset>.csv`; parameters per refit `params_full_<asset>.csv`. Every
DM status is OK (no identical forecasts in v3).

Decision by the declared rule: BTC **KEEP EWMA94** (NO CLEAR WINNER, Holm p 1); GOLD **KEEP EWMA94** (Holm p 0.24);
NQ and ES: **EGARCH-N** (best gain vs RW30, significant vs EWMA94, positive test gain). Under the selection-bias rule
the page keeps GJR-N. **Owner decision 2026-12-08: keep GJR-N on NQ/ES; EGARCH-N stays a research challenger; GJR-t
not selected** (record `research/article15/model_decision.json`, read by the page, G.v3 decision below).

Is EGARCH better than GJR-N? Post-hoc pairwise test (`research/article15/pairwise_v3.py`, output
`output/v3/egarch_vs_gjr.csv`; one test per asset, not used for selection):

| asset | period | days | EGARCH gain over GJR-N [95 % CI] | DM p (2-sided) | years EGARCH better |
|---|---|---|---|---|---|
| NQ | validation | 4,004 | 0.0017 [−0.0101, 0.0135] | 0.78 | 10/16 |
| NQ | test (opened holdout) | 251 | 0.0050 [−0.0271, 0.0371] | 0.76 | 2/2 |
| ES | validation | 4,004 | 0.0020 [−0.0147, 0.0188] | 0.81 | 11/16 |
| ES | test | 251 | −0.0039 [−0.0293, 0.0215] | 0.77 | 0/2 |

→ **NO CLEAR WINNER between EGARCH-N and GJR-N**: the difference is ≈ 3 % of their gain over EWMA94 and its CI is
centred near 0. Both beat EWMA94 by a large, significant margin. Considerations for the owner's decision (my opinion,
not a test result):
- For EGARCH: no binding constraint on NQ/ES (all 600 refits interior; γ −0.10…−0.18, α 0.05…0.17), whereas GJR's
  α = 0 binds on ES in 267/300 refits (F.3); EGARCH expresses the asymmetry the GJR form cannot. Lowest MAE and MSE of
  variance on NQ and ES; best in the high-volatility tercile on both.
- Against EGARCH: Mincer–Zarnowitz slope 1.11 (NQ) / 1.40 (ES) vs 0.86 / 0.85 for GJR (EGARCH forecasts vary too
  little relative to realised r²; GJR too much); 1 % exceedances slightly higher (1.77 % / 1.95 % vs 1.67 % / 1.65 %);
  added after v1/v2 results were seen (selection bias); the dashboard would need a new code path and its own tests.
- Recommendation: keep GJR-N on the page (it is not beaten); revisit EGARCH only with new data after 2026-12-02.

**Decision (owner, 2026-12-08)** — what it does and does not mean:
- Kept: BTC EWMA94, GOLD EWMA94 (NOT_VALIDATED for XAUUSDT), NQ GJR-N, ES GJR-N. EGARCH-N is kept as a challenger
  (research only, no forecast on the page); GJR-t results are stored, not selected (never better than GJR-N).
- Reasons: (1) EGARCH-N vs GJR-N QLIKE difference not significant (p 0.78 / 0.81, CI spans 0); (2) the
  Mincer–Zarnowitz slope is closer to 1 for GJR-N (0.86 / 0.85) than for EGARCH-N (1.11 / 1.40); (3) against GJR-N:
  its α sits on the bound 0 in 267/300 ES refits, a limit EGARCH does not have; (4) EGARCH was added after the
  earlier results were seen (selection bias).
- This is NOT evidence that GJR-N is better than EGARCH-N: the two are statistically tied. The decision keeps the
  running model until new evidence (forecasts on data after 2026-12-02) separates them.

Stability: GJR-t: ES α = 0 in all 300 refits (as GJR-N), BTC ν = 4 (grid end) in most refits, GOLD γ = 0 (GJR-t =
GARCH-t). EGARCH-N: interior on BTC, NQ, ES; on GOLD c reaches ±1 and β 0.999 in 16 of 229 refits (weakly identified;
EGARCH loses to EWMA94 on GOLD anyway).

GJR-t verdict: never better than GJR-N on NQ/ES (QLIKE 1.5319 vs 1.5293; 1.5927 vs 1.5884) and the fatter-tailed
innovation does not fix the tail problem (1 % exceedances 1.80 % / 1.92 %). Not selected anywhere.

Scenario B of the NQ sensitivity (EWMA-opt picked λ = 0.94): EWMA-opt and EWMA94 forecasts are identical on every day,
so no DM test exists. `diebold_mariano` now returns (0, NaN, NaN) without a 0/0 division and `dm_status` labels the
pair IDENTICAL_FORECAST; the Holm correction already excluded the NaN p-value (Holm is over the remaining models);
the p-value is never set to 0 or 1 (test `test_diebold_mariano_identical_forecasts_is_a_tie_not_a_p_value`). The
sensitivity results are unchanged (no re-run, no new trial).

## H. Model selection per asset and why each other model was not selected

| asset | selected (shown) | formula / latest parameters | evidence | not selected |
|---|---|---|---|---|
| BTC | EWMA94 | h_{t+1} = 0.94 h_t + 0.06 r_t² | incumbent; no challenger significant after Holm | HAR-RV: best QLIKE but Holm p = 1 (1,067 days too few); GJR-N, GARCH-N: same; GARCH-t: ν at grid bound (not identified), worse with v2; EWMA-opt: worse than EWMA94 (λ chosen on 2021–22) ; RW30: worst |
| GOLD | EWMA94 (session clock) | as BTC, one observation per Mon–Fri session | no challenger significant (Holm p 0.16); challengers lose on the test year | GARCH-N/GJR-N (γ = 0, identical): not significant, negative test gain; GARCH-t: same; EWMA-opt: no gain (p 0.55); RW30: worst. Measured on GLD, not XAUUSDT |
| NQ | GJR-N (v3: EGARCH-N statistically tied; owner keeps GJR-N, EGARCH-N challenger, G.v3) | h_{t+1} = ω + (0.0224 + 0.1368·1[r_t<0]) r_t² + 0.8989 h_t, ω = (1 − 0.0224 − 0.8989 − 0.0684)·2.992e−4 | best validation QLIKE, Holm p 2.3e−6 vs EWMA94, positive test gain, better in 14/16 years and in the high-volatility tercile | GARCH-N, GARCH-t: smaller gains (0.032, 0.027 vs EWMA94); EWMA-opt: no gain (p 0.063); EWMA94: beaten; RW30: worst; GJR-t (v3): worse than GJR-N; EGARCH-N (v3): +0.0017 over GJR-N, p 0.78 (tie) |
| ES | GJR-N (v3: EGARCH-N tied; owner keeps GJR-N) | α = 0 (bound), β 0.8879, γ 0.1911, v̄ 1.468e−4 | Holm p 1.3e−4 (v2), 1.9e−4 (v3), test gain +0.113 | as NQ; limit: α bound binding (F.3); EGARCH-N removes that limit but is not significantly better (p 0.81) |

v3 (G.v3): BTC and GOLD unchanged — GJR-t and EGARCH-N not significant vs EWMA94 (Holm p 1 and 1 on BTC; 0.24 and 1
on GOLD). Every per-asset choice is shown on the page with its evidence line (`presession.model_evidence`, J).

Forecast quality says nothing about trading edge: a better variance forecast is not a signal, not a position size and
not evidence that any strategy is profitable or safe.

## I. Tail risk (FAILED for every model; artifact `research/article15/output/v2/tail_calibration.json`)

Script `tail_risk.py --source v2` (2026-12-08 03:28 UTC), validation period only. z = r_t/σ̂_t; ratio = observed /
nominal frequency of |z| > 2.576 (1 %) and > 3.291 (0.1 %); Kupiec LR test; "scale" = empirical 99.9 % quantile of |z| /
3.291.

| asset | model (dashboard in bold) | 1 % ratio | 0.1 % ratio | Kupiec p 1 % / 0.1 % | q99.9 \|z\| (scale) |
|---|---|---|---|---|---|
| BTC | **EWMA94** | 3.94 | 10.31 | 3e−13 / 2e−8 | 5.72 (1.74) |
| | GJR-N / HAR-RV | 1.59 / 1.59 | 5.62 / 2.81 | | 3.64 / 3.70 |
| NQ | **GJR-N** | 1.67 | 5.00 | 9e−5 / 1e−8 | 4.75 (1.44) |
| | EWMA94 | 2.35 | 8.24 | | 5.51 |
| ES | **GJR-N** | 1.65 | 5.24 | 1.6e−4 / 2e−9 | 5.08 (1.55) |
| | EWMA94 | 2.45 | 9.99 | | 5.56 |
| GOLD (GLD) | **EWMA94** | 2.52 | 8.62 | 3e−13 / 3e−17 | 5.56 (1.69) |
| | GARCH-t / GJR-N | 1.57 / 1.60 | 7.38 / 7.08 | | 4.69 / 4.67 |

Stress windows and vol-spike onsets (`output/v2/tail_risk.json`), compared with the first run (section M): GJR still
forecasts ≈ 1.8–2.1× too little variance in the worst 20-session windows and over-forecasts after the crash (2020-04).

Dashboard mechanism: `presession.tail_warning` reads the artifact and shows its ratios only when model,
estimator version (`volatility.ESTIMATOR_VERSION`) and series match what the page runs and the artifact does not use
the test year. Otherwise it shows NOT VALIDATED with the reason. GOLD is always NOT VALIDATED (proxy GLD). Tests:
`tests/test_tail_and_fit.py`. To refresh after a new research run: `python -m research.article15.tail_risk --source v2`.
No position size, leverage or stop is derived from these numbers.

## J. Independent verification

Script `research/article15/verify_dashboard.py` (read-only). It parses the raw provider JSON of one dashboard run
itself and re-implements every formula of E/F from the specification (no call into `lab/live` or `lab/signals`); it
reads the dashboard's numbers from `results.json` and the GJR parameters from `gjr_fits_<market>.json`; the latest GJR
fit is re-estimated with the independent Nelder–Mead of `garch_fit_audit.py`.

Run checked: `data/raw/live/presession/20261208_0328/` (dashboard computed 2026-12-08 03:28:01 UTC = 10:28
Asia/Ho_Chi_Minh; page `research/live/presession/2026-12-08_1028.html`); also `20261208_0248` (same result).
Output `independent_check.csv` in the run folder.

| market | metrics compared | max relative difference | notes |
|---|---|---|---|
| BTC | σ̂, percentile, 4 ROC, 4 normalised returns, ATR, price, PDH, PDL, PWH, PWL, Asia H/L, London H/L (20) | < 6e−15 | EWMA path from Binance raw klines |
| GOLD | same 20 minus the percentile, which the page hides (228 < 250 forecasts) | < 6e−15 | session clock re-implemented |
| NQ | 20 | < 6e−15 | GJR path re-filtered from the 37 logged fits; percentile over 730 out-of-sample values |
| ES | 20 | < 6e−15 | as NQ |

GJR latest fit (refit day 2026-12-01, 7,019 returns 1999-01-05 → 2026-11-30): independent Nelder–Mead log-likelihood
higher than production by 0.00027 (NQ) and 0.0000015 (ES), i.e. at the same maximum; independent next-day σ̂ / dashboard
σ̂ − 1 = 8.6e−5 (NQ), 1.1e−5 (ES). The variance target v̄ logged per fit equals the mean r² of its training returns for
all 37 fits. Tolerance used: 1e−9 relative for arithmetic, 1e−3 relative for refitted σ̂.

What is NOT independently re-computed: H4 swings (fractal rule; covered by unit tests only), the article 13 bias
conditions, the roll decision on live data (re-computed by hand in D, not by an independent implementation), and the
choice of which bars are closed for Yahoo daily index bars (the same session-date rule is re-written, so a wrong rule
would be wrong in both: it is checked separately by `tests/test_roll.py` on the live evening row found 2026-12-08).

Tail calibration: `tail_risk.py` re-uses the forecasts files of the research run (not the dashboard path); the
dashboard GJR path equals the research path (N) and the EWMA94 path is re-computed independently above.

**Re-run 2026-12-08 07:32 UTC (P0 pass)**: run `data/raw/live/presession/20261208_0732/` (page
`research/live/presession/2026-12-08_1432.html`, computed after the dashboard changes of this pass).
`independent_check.csv`: 86 rows; every metric computed on both sides agrees (max relative difference 6.3e−15).
Not compared: GOLD percentile (hidden by rule, 228 < 250), GJR fit-audit rows (information: NQ independent LL higher
by 0.00027, σ̂ ratio − 1 = 8.6e−5; ES 1.5e−6, 1.1e−5), and **NQ/ES Asia H/L**: the page withholds them (13 of 16 bars,
Yahoo NaN bars, C.5) while the verifier computes them from the bars present — the verifier does not re-check bar
completeness; the page is the stricter side. Block statuses of that run: BTC all VALID; GOLD volatility WARNING (percentile from
228 < 250 forecasts, hidden; model-comparison line NOT VALIDATED: GLD proxy); ES volatility VALID with "latest GJR fit on
a constraint: alpha=0"; NQ/ES levels INSUFFICIENT DATA (Asia only), PDH/PDL passed the new daily-vs-15m
check (no WARNING: values equal for session 2026-12-07).

EGARCH estimator: independent scalar likelihood + Nelder–Mead (`egarch_audit.py`, F). Pairwise EGARCH vs GJR-N
statistic: computed from the saved forecasts by a separate script (`pairwise_v3.py`).

## K. Test results

`pytest -q` (full suite), 2026-12-08 03:31 → 03:37 UTC (10:31 → 10:37 Asia/Ho_Chi_Minh): **287 passed, 0 failed, 0
skipped**, 1 warning (pandas deprecation in `lab/live/journal.py`, unrelated). Before this pass: 268 passed.
Re-run after the machine restart, 2026-12-08 06:25 → 06:31 UTC: **287 passed, 0 failed** (380 s), 1 warning (pandas
deprecation in `lab/signals/entry.py`, unrelated).
Binance probe, 2026-12-08 09:42 → 09:46 UTC: **305 passed, 0 failed**; +7 in `tests/test_candle_latency.py` (Binance
timestamp semantics and closeTime check, close = next candle served, delay bounds on server time, candles not
observed are reported not filled, failed request, revision detection, burst scheduled on server time).
Closeout, 2026-12-08 08:33 → 08:38 UTC: **298 passed, 0 failed** (298 s), same warning; +1 test (owner decision on
the page's model-comparison line).
P0 pass, 2026-12-08 07:37 → 07:47 UTC: **297 passed, 0 failed** (589 s), same warning. New (each written first and
failing before the code existed or was fixed):
- `tests/test_volatility.py` (+6): EGARCH parameter recovery incl. negative γ; EGARCH no look-ahead and positive
  forecasts; EGARCH fails on NaN and inf (2); GJR-t no look-ahead (passed at once: the code path existed); DM with
  identical forecasts returns NaN without 0/0 and `dm_status` = IDENTICAL_FORECAST.
- `tests/test_roll.py` (+2): PDH that differs from the session's 15m high → WARNING with both values, displayed value
  unchanged; silent when equal; "not cross-checked" when the 15m session is incomplete.
- `tests/test_tail_and_fit.py` (+2): model-comparison line VALID only when the comparison on file chose the model the
  page runs with the same estimator; GOLD and missing file → NOT VALIDATED.

New or extended in this pass (each failing before its fix where it covers a defect):
- `tests/test_volatility.py` (+4): pattern search reaches the maximum the grid misses near the persistence bound; GARCH-N
  not worse than the grid; fit raises on NaN and on inf returns.
- `tests/test_roll.py` (+6): front-session completeness; crossover on an incomplete front session → INSUFFICIENT;
  a later complete session settles it; complete crossover still rolls; provider-version check flags differing levels and
  price, silent when responses agree.
- `tests/test_tail_and_fit.py` (new, 9): tail warning valid only for matching model, estimator, series and no test year;
  missing artifact; GOLD proxy; failed GJR fit → labelled EWMA94 fallback; active-bound flags.

Per-model tests: EWMA (`test_ewma_variance_equals_ewma_forecast`, look-ahead), GARCH-N (parameter recovery, look-ahead,
estimator), GARCH-t and GJR-N (parameter recovery, look-ahead, likelihood equivalence), HAR-RV (look-ahead), dashboard
GJR = research estimator (`tests/test_checks.py::test_gjr_path_is_the_article15_estimator_and_ignores_future`).
Data validation, dashboard run, independent re-computation, roll check, fit log and tail line: sections C, D, J
(run `20261208_0328`).

## L. Remaining risks and conditions not yet verified

| # | risk / unverified condition | status | what would settle it |
|---|---|---|---|
| 1 | Yahoo futures latency across US open, cash session, weekend, holiday, shortened session, roll week, and after the CME delayed-data change of 2026-12-12 | NOT_VALIDATED | probe runs on those dates (C.2 table) |
| 2 | Yahoo serves two versions of closed bars; which one is correct | NOT_VALIDATED | a second CME data source (paid) |
| 3 | CME hours 2026-12-24 → 2027 | PROVISIONAL | re-read CME `trading-hours-by-product` ≈ 2026-12-14 and before each holiday |
| 4 | Final settlement method, Saturday "05:00 open" events in the CME response | NOT_VALIDATED | CME rulebook / settlement page; not used by the page |
| 5 | α = 0 constraint binding for ES (and NQ in the shorter sample): the GJR form cannot express "positive returns lower variance" | **tested 2026-12-08 (G.v3)**: EGARCH-N (no such constraint) is not significantly better than GJR-N (p 0.78 / 0.81) → limitation documented, no measurable forecast cost | owner decided 2026-12-08: keep GJR-N; re-test on new data |
| 6 | Every model under-predicts the 1 % and 0.1 % tails | FAILED (I) | — (a property of the models; shown on the page) |
| 7 | GOLD: dashboard runs EWMA94 on XAUUSDT sessions; model choice and tail calibration come from GLD (proxy); XAUUSDT has < 1 year | NOT_VALIDATED for XAUUSDT | XAUUSDT history ≥ 3 years |
| 8 | BTC: EWMA94 kept (no model significantly better); HAR-RV close | MODEL VALIDATED as incumbent only | — |
| 9 | Articles 8, 9, 12 used the grid-v1 GARCH-N estimator (not re-run here) | open, out of scope | re-run with grid+pattern-v2 |
| 10 | NQ sensitivity scenarios B/C (L.2) were run with grid-v1 only | **DONE 2026-12-08**: re-run with grid+pattern-v2 (`ndx_sensitivity.py` 0.2.0, outputs `research/article15/output/v2/sens_NQ_*`, log `sens_NQ_run.log`, trials T00269–T00286; v1 files kept). GJR-N chosen in A, B and C; Holm p vs EWMA94 2.3e−6 / 9.4e−5 / 2.3e−6; validation QLIKE GJR-N 1.5293 / 1.5177 / 1.5293 vs EWMA94 1.5942; ranking GJR-N > GARCH-N > GARCH-t > EWMA94 > EWMA-opt in all three (v1 had GARCH-t 2nd in A and C). In B EWMA-opt picked λ = 0.94 = EWMA94, so their DM p-value is NaN (identical forecasts, 0/0; numpy RuntimeWarning in the log); not a defect | — |
| 11 | NYSE holiday list covers 2026–2027 only; later years fail closed | by design | extend `us_calendar` |
| 12 | Test year 2025-12 → 2026-12 is an opened holdout; no untouched data remains for these model choices | permanent caveat | new data after 2026-12-02 |
| 13 | v3 rule picks EGARCH-N for NQ/ES; added after earlier results were seen | DECIDED 2026-12-08: page keeps GJR-N, EGARCH-N challenger | owner decision; forecasts on data after 2026-12-02 |
| 14 | Yahoo futures daily bar ≠ its own 15m bars on many sessions (C.5) | DISAGREEMENT, NOT_VALIDATED | CME data (paid) |
| 15 | Yahoo returned NaN for 3 MNQ/MES bars inside trading hours (04:15–04:45 UTC 12-08) | observed once; page fails closed | later runs: do they get filled (revision)? |
| 16 | Binance latency: probe running since 2026-12-08 08:34 UTC (BTCUSDT; XAUUSDT not probed) | NOT_VALIDATED (4 candles: 2–8 s, 0 revisions) | ≥ 100 candles incl. the weekend (probe ends ≈ 12-13 20:56 UTC) |
| 19 | Local clock ≈ 3.5 s behind Binance server time | documented; safe direction for the dashboard | owner: `w32tm /resync` |
| 17 | Verifier does not re-check bar completeness (J) | gap in the independent check | add completeness to `verify_dashboard.py` |
| 18 | Volume of BTCUSDT 1d differs REST vs archive on 3 days | DISAGREEMENT (not used by any metric) | — |

---

# History (first run 2026-12-07 and follow-up K–R; kept as written)

Run: 2026-12-07 17:27 → 18:05 UTC (2026-12-08 00:27 → 01:05 Asia/Ho_Chi_Minh), autonomous overnight session.
Dashboard numbers quoted below are from the run of 2026-12-07 17:58:22 UTC (2026-12-08 00:58 Asia/Ho_Chi_Minh), raw
files `data/raw/live/presession/20261207_1758/`. Section E.0 (study design) was written BEFORE any model result and
is kept unchanged at the end of section E.

**Update 2026-12-08 01:50 → 03:00 UTC (08:50 → 10:00 Asia/Ho_Chi_Minh): sections K–R** resolve or re-grade the open
items of the first run. Where an older line below conflicts with K–R, K–R is the current statement (the older line is
kept so the history of the review stays readable, and is marked *superseded*).

**Final status: PARTIAL** (section R.1). Per item:

| item | status | where |
|---|---|---|
| CME expiry / last trading day MNQ, MES 2026-12 → 2028-03 | **VERIFIED** (CME product calendar) | K.1 |
| CME holiday closures and early closes 2026 (past) | **VERIFIED** for the schedule; Thanksgiving consistent with bar data | K.2 |
| CME holiday closures 2026-12-24 → 2027-12 (future) | **PARTIALLY VERIFIED**: CME-published, but CME marks them subject to change (PROVISIONAL) | K.2 |
| Futures roll logic (no look-ahead, no switch back) | **VERIFIED** by tests; one real defect found and fixed (expiry on a holiday) | K.3 |
| Yahoo futures latency | **NOT_VALIDATED**: only Asia-session hours of one day measured with the new probe; US open, weekend, holiday not yet observed | O |
| ^NDX 2001–2005 vs FRED | **VERIFIED**: Yahoo equals the official Nasdaq history; FRED is wrong on 446 days | L.1 |
| NQ model choice under data scenarios A/B/C | **VERIFIED** robust: GJR-N chosen in all three | L.2 |
| Dashboard GJR = research GJR | **VERIFIED**: same estimator, identical forecasts on 753/753 days | N |
| Extreme-tail calibration | **FAILED** for every model and asset at 1% (except BTC HAR-RV) and at 0.1%: forecasts under-predict tails | M |
| Trial metadata T00223–T00225 | rows kept; script and schema test fixed (**VERIFIED**) | P |

Older summary of the first run (superseded where K–R say otherwise):
- *superseded (K):* CME holiday, early-close and expiry facts could not be checked against cmegroup.com.
- Provider latency has been measured over one window only, which is NOT_VALIDATED across days (still true, O).
- *superseded (L):* NQ cash-index history from 2001 to 2005 disagrees with FRED; this affects the training period only.

## A. Executive summary

1. **Data sources** are registered per asset and per metric group (section B).
   - Each asset was cross-checked against an independent provider (section C):
     - BTC vs Coinbase: correlation 0.998.
     - ES vs FRED: correlation 0.999995.
     - NQ vs FRED: correlation 0.992, but the two disagree on many days in 2001–2005.
     - GOLD perp vs Kraken PAXG: correlation 0.991.
   - One provider error was found in the reference source: the Coinbase daily candle for 2026-11-13. Binance and
     Kraken agree with each other, so the error is Coinbase's, not ours.
2. **Volatility model per asset** (section E/F; the rule was declared before results; trials T00198–T00222).
   | asset | model shown on the dashboard | why |
   |---|---|---|
   | BTC | EWMA λ 0.94 (kept) | Best on validation: HAR-RV, but vs EWMA94 Holm p = 1 → NO CLEAR WINNER vs EWMA94 |
   | GOLD | EWMA λ 0.94 (kept) | Best: GARCH-t, Holm p = 0.088 → NO CLEAR WINNER vs EWMA94 |
   | NQ | **GJR-GARCH(1,1), normal** | Beats EWMA94 on validation 2010–2025, Holm p 2.4e-6; also lower loss on the test year |
   | ES | **GJR-GARCH(1,1), normal** | Beats EWMA94, Holm p 1.1e-4; also lower loss on the test year |
   - Every model beats the 30-day average on NQ, ES and GOLD validation.
   - On BTC (RV truth), only EWMA-opt beats it after Holm correction.
   - The test year 2025-12-03 → 2026-12-02 is the **opened** holdout, so it is not untouched.
3. **Futures roll.** NQ/ES price, ATR and levels now come from ONE micro contract (MNQZ26 / MESZ26 today).
   - The contract is chosen by a volume crossover computed on closed sessions from 15m bars.
   - Price is no longer taken from the continuous NQ=F / ES=F series.
   - Momentum and σ stay on the cash index (^NDX / ^GSPC).
   - Today: MNQZ26 traded 4,126,057 vs MNQH27 16,737 on the 2026-12-04 session, so there has been no crossover yet.
4. **Gold weekends.** σ is computed per trading session (method C): Saturday and Sunday squared returns are added to
   the Monday session.
   - The calendar-day method (A) overforecasts Monday sessions about 2×: truth/forecast = 0.51.
   - It underforecasts Tue–Fri by about 19%: truth/forecast = 1.24.
   - C is better calibrated: 1.14 / 0.875.
   - The QLIKE gain over A (0.026) is NOT significant (p = 0.25, 226 sessions). C is adopted because it is better
     calibrated and easier to interpret, not because it is proven better.
5. **Fail-closed validation V1–V11** is implemented in `lab/live/checks.py`.
   - Every block (price, momentum, volatility, ATR, each level) carries its own status.
   - A block that fails shows its status and the reason instead of a number.
   - This caught a real defect during this session: Yahoo silently down-samples `range=max` to non-daily bars. The
     NQ/ES momentum blocks turned STALE DATA instead of showing wrong numbers; the range was then fixed to `10y`.
6. **Tests:** `pytest -q` → **241 passed** (219 before this work, plus 22 new).
7. **What this does NOT change:** no strategy rule, momentum threshold, entry or exit rule, and no capital or trading
   configuration was changed. The setup status on the page stays **WAIT** (articles 13–14: no validated edge).

## B. Data source registry

Times: Binance klines are stamped with the bar OPEN time in UTC. Yahoo bars are stamped with the open time.
- Daily bars of ^NDX / ^GSPC / GLD carry 09:30 New York (14:30 UTC) in the live API.
- The processed research files `NDX_1d` / `SPX_1d` carry 16:00 New York (21:00 UTC). This is our close-time
  convention from `lab/data/indices.py`. Both are mapped to the New York date before any comparison.
- Futures daily bars carry 00:00 New York and are dated by CME session: a session opens at 18:00 the evening before.

| # | asset | used for | provider / endpoint | instrument | type | interval | availability / latency | limits, terms |
|---|---|---|---|---|---|---|---|---|
| S1 | BTC | everything on the page | Binance USD-M `fapi.binance.com/fapi/v1/klines` | BTCUSDT perpetual, last price | OHLCV | 1d, 15m | Real time. A bar is final at its close. Local clock is 1.3–1.7 s behind the Binance server (probe, includes one extra round trip) | Public API, weight limits; no SLA |
| S2 | BTC | research (article 8, 15) | data.binance.vision monthly zips → `data/processed/BTCUSDT_last_{1d,15m}.parquet` | same | OHLCV | 1d, 15m | Published monthly/daily after close | Free bulk data |
| S3 | GOLD | everything on the page | Binance USD-M klines | XAUUSDT perpetual (listed 2025-12-11) | OHLCV | 1d, 15m | as S1 | as S1 |
| S4 | GOLD | model comparison (long history) | Yahoo chart API `query1.finance.yahoo.com/v8/finance/chart/GLD` | GLD ETF (NYSE) | OHLCV | 1d | End of day | Unofficial API, no SLA, terms restrict redistribution |
| S5 | NQ | momentum, σ (page) | Yahoo chart `^NDX`, range 10y | Nasdaq-100 cash index | OHLC | 1d | ~0 delay (probe, cash hours) | as S4 |
| S6 | ES | momentum, σ (page) | Yahoo chart `^GSPC`, range 10y | S&P 500 cash index | OHLC | 1d | as S5 | as S4 |
| S7 | NQ, ES | research | `data/processed/NDX_1d.parquet`, `SPX_1d.parquet` (Yahoo, 1999→) | cash indices | OHLC | 1d | — | as S4 |
| S8 | NQ | price, ATR, levels, roll | Yahoo chart `MNQZ26.CME`, `MNQH27.CME` (15m 60d; 1d 6mo) | Micro E-mini Nasdaq-100, one contract | OHLCV | 15m, 1d | **~10 min delay** (meta `regularMarketTime`, probe: median 10.0 min) | as S4. The `exchangeDataDelayedBy` field is absent |
| S9 | ES | price, ATR, levels, roll | Yahoo chart `MESZ26.CME`, `MESH27.CME` | Micro E-mini S&P 500, one contract | OHLCV | 15m, 1d | as S8 | as S4 |
| X1 | BTC | cross-check only | Coinbase Exchange `/products/BTC-USD/candles` | BTC-USD spot | OHLCV | 1d | — | public |
| X2 | NQ, ES | cross-check only | FRED `NASDAQ100`, `SP500` (fredgraph CSV) | cash index closes | close | 1d | — | public; SP500 from 2016 only |
| X3 | GOLD | cross-check only | Kraken `/0/public/OHLC?pair=PAXGUSD` | PAX Gold (1 token = 1 oz) | OHLC | 1d | — | public; 720-row limit |

Added 2026-12-08 (read through a real browser, raw responses in `data/raw/cme/`, `data/raw/nasdaq/`):

| # | asset | used for | provider / endpoint | what | limits |
|---|---|---|---|---|---|
| X4 | NQ | cross-check, scenario C | Nasdaq Global Indexes `indexes.nasdaqomx.com/Index/HistoryData` (POST id=NDX, EOD) | official NDX closes, the index owner | public page; data "AS IS" per Nasdaq's notice |
| X5 | NQ, ES | calendar, expiry | CME `cmegroup.com/services/trading-hours-by-product`, `/CmeWS/mvc/ProductCalendar/Future/{8667,8668}`, `/CmeWS/mvc/ContractSpecs/List/productId/{8667,8668}` | holiday hours, last trading days, contract specs | official; holiday hours "subject to change" |

Not reachable from this environment on 2026-12-07 with a script (*superseded 2026-12-08: cmegroup.com and Nasdaq
were read through the browser, section K and L*):
- cmegroup.com: 403 / connection refused.
- LBMA price JSON: 403.
- Nasdaq data API: 403.
- Stooq: returns HTML.

As a result (*superseded, section K*), **CME holiday, early-close, last-trading-day and contract specifications are NOT_VALIDATED**. The code
uses the rule "expiry = third Friday of March/June/September/December", which is the CME convention but was not
checked against CME today. It also uses the CME regular Globex hours without holidays.

The NYSE holiday list (`lab/data/us_calendar.py`) covers 2026–2027 only.

## C. Per-asset audit

### C.1 BTC
- Processed 1d: 2163 rows, 2021-01-01 → 2026-12-03.
  - No duplicate, NaN, out-of-order or invalid-OHLC rows; no missing days.
  - SHA256 `40bb8b70536ec131…`.
- Processed 15m: 207,648 rows = expected 207,648; no gaps; no day with fewer than 96 bars.
  - 619 bars flagged as outliers (|r| > 10 robust z). These are heavy tails, not errors.
  - SHA256 `1d8169a5d1998a98…`.
- Cross-check vs Coinbase BTC-USD spot (2162 common days):
  - return correlation 0.998;
  - median level difference 0.055%;
  - median return difference 2.3 bp;
  - 3 days differ by more than 50 bp. The worst are 2026-11-13 and 11-14 (622 / 628 bp): the **Coinbase** candle
    is wrong. Its close of 64,113.3 equals its low, while Binance 68,279.8 and Kraken 68,235.9 agree.
- Perp vs spot is a different instrument (basis and funding). The difference is acceptable for volatility work.
- Live page: 1099 closed daily bars (last 2026-12-06 UTC day); the momentum and volatility windows have no gaps.

### C.2 GOLD
- XAUUSDT 1d: 361 bars, 2025-12-11 → 2026-12-06. 1 outlier flag, no other issue.
- XAUUSDT 15m: 34,624 rows = expected. Only the listing day is partial.
- vs Kraken PAXGUSD (361 common UTC days):
  - return correlation 0.991; median return difference 8.4 bp;
  - level difference 0.26% median, 1.5% max (PAXG token premium);
  - 11 days differ by more than 50 bp, all on weekends (thin PAXG trading).
- vs GLD on weekdays: return correlation 0.92. These are different close times (00:00 UTC vs 16:00 New York) and a
  different instrument, so this is only a sanity check.
- GLD 1d: 5544 rows from 2004-11-18. There are 206 weekdays without a bar, which matches NYSE holidays. The holiday
  list exists only for 2026–2027, so earlier years cannot be verified individually.
- **Short history:** the page has 228 session forecasts, below the 250 needed for a percentile. The percentile is
  therefore hidden and the volatility block shows **WARNING**. This resolves by itself around late December 2026.

### C.3 NQ
- Momentum and σ use the cash index ^NDX.
  - Processed: 7024 rows, 1999-01-04 → 2026-12-04, all stamped 16:00 New York.
  - 261 weekdays have no bar (8–13 per year, consistent with NYSE holidays); none are unexplained in 2026.
  - SHA256 `02fe47d822e3b8bd…`.
- vs FRED NASDAQ100 (7021 common days):
  - from 2010 the two agree (median return difference about 0);
  - **2001: 2, 2003: 128, 2004: 124, 2005: 35 days differ by more than 50 bp** (level difference up to 2.44%);
  - *superseded (L.1):* unresolved. Neither source can be shown right without a third one. Only the training period
    (1999–2009) is affected, which is used to fit λ and the early GARCH refits.
  - **2026-12-08: resolved.** The official Nasdaq history agrees with Yahoo (0 days > 5 bp in 2002–2005); FRED's value
    on the disputed days equals the day's high or low (187 of 188 checked days). FRED is wrong, Yahoo is kept (L.1).
- Zero-return days: 1999-01-20, 2000-12-18, 2001-07-02, 2002-04-25, 2012-03-12. FRED agrees on most of them.
- Yahoo has one date that FRED lacks: 2002-01-29.
- Price, ATR and levels use one futures contract.
  - Today the front contract is MNQZ26: expiry 2026-12-18 (third Friday, ASSUMED; *2026-12-08: confirmed by the CME
    product calendar, K.1*).
  - Volume 2026-12-04 session (from 15m bars): Z26 4,126,057 vs H27 16,737 → no crossover yet.
  - Yahoo **daily volume is unreliable**: the 2026-12-04 value equals 12-03 for every contract (MNQZ26 3,831,269 on
    both days, while the summed 15m bars give 4,126,057). The Thanksgiving 11-26 session is missing entirely. On
    11-27 the daily volume is 3.39M but the 15m bars sum to only 1.35M. → Crossover uses summed 15m volume.
- Roll gap 2026-09-21 (U26 → Z26): 303.6 points = 0.64 ATR. Stitching would create a false level, so it is not done.
- Calendar spread H27/Z26 today: 1.05%.
- V10 basis check: futures/cash ratio on 2026-12-04 is −0.14% from its 20-day median (VALID).

### C.4 ES
- Momentum and σ use ^GSPC. Processed: 7024 rows, same dates as NQ, SHA256 `8842dae98a8807ad…`.
- vs FRED SP500 (2512 common days from 2016-12-05): return correlation 0.999995; max return difference 11.9 bp;
  max level difference 0.12%.
- Zero-return days: 2003-01-10, 2008-01-03, 2017-01-10.
- Futures: MESZ26. Volume on the 2026-12-04 session: 1,766,329 vs MESH27 8,014 → no crossover.
- Roll gap 2026-09-21: 55.1 points = 0.69 ATR. Calendar spread H27/Z26: 0.90%.
- Basis check: −0.16% (VALID).

### C.5 Cross-asset timing
| asset | daily bar = | session date rule | closed when |
|---|---|---|---|
| BTC, GOLD | UTC calendar day | UTC date | open + 1 day ≤ now |
| ^NDX, ^GSPC | NYSE session 09:30–16:00 New York | New York date | its date < current session date |
| MNQ, MES daily | CME session 18:00 (previous day) → 17:00 New York | date of the 17:00 close | its date < current session date (New York time + 6 h) |
| 15m (all) | open-time stamp | — | open + 15 min ≤ provider data time (Yahoo `regularMarketTime`, Binance = now) |

## D. Metric specification (dashboard `lab/live/presession.py`)

Kind: **D** = descriptive metric, **F** = forecast model, **S** = trading-signal rule (not validated), **B** =
backtest. The page contains no B. No strategy rule or momentum threshold was changed.

| metric | kind | formula | inputs / lookback | parameters | time zone / date rule | function | validation |
|---|---|---|---|---|---|---|---|
| Price now | D | close of the last CLOSED 15m bar | S1/S3 15m (Binance); S8/S9 15m of the chosen contract | — | open + 15 min ≤ data time | `summarize`, `checks.closed_bars` | V1–V5, V8, V9, V10 (futures) |
| ROC_n | D | C_t / C_{t−n} − 1 on closed daily closes | daily closes; n = 130 / 65 / 14 / 2 bars | `HORIZONS` (article 13 defaults) | BTC/GOLD UTC day; NQ/ES NYSE date | `momentum_panel` | V1, V6, V7 (last 131 bars), V8, V9 |
| z_n | D | ln(1 + ROC_n) / (σ̂ · √k), k = variance observations in the window (= n; GOLD: sessions spanned by the n returns) | as ROC plus σ̂ | `Z_SHOW` 0.5 for the arrow (display only) | as ROC | `momentum_panel` | as ROC |
| Direction / checks / bias A, B | S | sign rules of article 13 (`momentum.mtf_direction`, long filter) | daily closes | `momentum.MTF_CFG` (unchanged) | as ROC | `momentum_panel` | as ROC; labelled **NOT VALIDATED** |
| σ̂ (next observation) | F | BTC: EWMA λ 0.94 on r²; GOLD: EWMA 0.94 on session variance v_s = Σ r_d² (Sat+Sun → Mon); NQ/ES: GJR-GARCH(1,1) normal; *2026-12-08:* the article 15 estimator itself (monthly refit, expanding window from 1999, section N), formerly one fit per run on 10 y | daily closes (NQ/ES from 1999) | `VOL_MODEL` | as ROC | `sigma_path`, `gjr_path`, `gold_sessions` | V6, V7 (last 131 bars), V11 (≥ 130 obs) |
| σ̂ percentile / regime | D | share of the last ≤ 730 σ̂ values below today; LOW < 20 ≤ NORMAL ≤ 80 < HIGH | σ̂ path | `PCT_WINDOW` 730, `VOL_LOW/HIGH` | — | `vol_panel` | V11: hidden when fewer than 250 forecasts (GOLD now) |
| ATR(14, D1) | D | Wilder ATR, α = 1/14, on closed daily bars | BTC/GOLD perp 1d; NQ/ES **chosen contract** 1d (6 months) | 14 | daily bar date | `structure.atr` | V1, V6, V7 (30 bars), V8; WARNING when the window holds pre-roll sessions |
| PDH / PDL | D | high / low of the last closed daily bar | as ATR | — | must equal the expected previous session (`checks.expected_last_daily`) | `levels` | INSUFFICIENT if not the expected day |
| PWH / PWL | D | max high / min low of the Monday-start week before the current session's week | as ATR | — | week of the session date | `levels` | INSUFFICIENT if fewer bars than sessions (7 Binance; NYSE sessions for NQ/ES; CME holidays NOT_VALIDATED) |
| Asia H/L, London H/L | D | high / low of the most recent COMPLETED killzone on 15m bars | 15m | `entry.CFG["sessions"]` (New York hours: Asia 20:00–00:00, London 02:00–05:00) | New York clock, DST by tz database | `levels`, `_session_windows` | INSUFFICIENT if any scheduled 15m bar is missing; no fallback to an older session |
| H4 swing H/L | D | last confirmed 3-bar fractal on H4 bars built from 15m | 15m, ~10 days (Binance) / 60 days (Yahoo) | 3 | UTC 4 h bins | `structure.swings` | INSUFFICIENT if any of the 7 H4 bars around the swing is incomplete |
| Distance %, distance ATR | D | level / price − 1; (level − price) / ATR | — | — | — | `levels` | hidden when price or ATR failed |
| Funding | — | **not shown on the page** (a note says it is a holding cost) | — | — | — | — | — |
| Session times (Vietnam) | D | fixed local times converted by tz database | — | — | Europe/London, America/New_York → Asia/Ho_Chi_Minh | `session_times` | — |

### D.1 Latest values (run 2026-12-07 17:58 UTC = 2026-12-08 00:58 Asia/Ho_Chi_Minh)

| | BTC | GOLD | NQ | ES |
|---|---|---|---|---|
| price (last closed 15m) | 47,521.2 | 3,757.11 | 26,439.75 (MNQZ26) | 7,219.50 (MESZ26) |
| price data time (UTC) | 17:58:22 (live) | 17:58:22 | 17:48:25 (10.0 min delay) | 17:48:31 (9.9 min) |
| last daily bar used | 2026-12-06 (UTC day) | 2026-12-06 | 2026-12-04 (NYSE) | 2026-12-04 |
| ROC long / mid / short / very short | −27.5% / −45.1% / −24.2% / +2.0% | −6.7% / −8.0% / +6.3% / +0.7% | −11.9% / −7.7% / −3.8% / −1.7% | −4.0% / −4.8% / −3.5% / −1.4% |
| z long / mid / short / very short | −0.55 / −1.45 / −1.45 / +0.28 | −0.41 / −0.70 / +1.04 / +0.41 (k = 93/46/11/1 sessions) | −0.47 / −0.42 / −0.44 / −0.53 | −0.25 / −0.42 / −0.66 / −0.69 |
| bias A / B (NOT VALIDATED) | NONE / NONE | NONE / NONE | SHORT / NONE | SHORT / NONE |
| σ̂ next obs | 5.12% / UTC day (EWMA) | 1.76% / session (EWMA) | 2.34% / session (GJR) | 1.44% / session (GJR) |
| percentile / regime | 99.7 / HIGH | hidden (228 < 250) / WARNING | 95.2 / HIGH | 92.3 / HIGH |
| ATR(14, D1) | 3,953.53 | 90.05 | 894.46 | 151.32 |
| PDH / PDL | 47,289.0 / 42,925.2 | 3,824.96 / 3,790.00 | 27,736.75 / 26,818.00 | 7,420.50 / 7,278.25 |
| PWH / PWL | 61,479.0 / 40,797.1 | 3,824.96 / 3,576.81 | 27,793.00 / 26,768.25 | 7,438.25 / 7,278.25 |
| Asia H / L (2026-12-06 20:00–00:00 New York) | 47,600.0 / 45,850.4 | 3,806.35 / 3,756.82 | 26,972.50 / 26,620.75 | 7,307.25 / 7,263.75 |
| London H / L (2026-12-07 02:00–05:00 New York) | 48,750.0 / 47,714.0 | 3,802.44 / 3,768.46 | 26,953.00 / 26,767.50 | 7,319.75 / 7,282.50 |
| block statuses (price, momentum, vol, ATR, levels) | all VALID | VALID, VALID, **WARNING**, VALID, VALID | all VALID | all VALID |

Independent recomputation (section I.2) matches every number checked here to the last printed digit.

## E. Model comparison

Design: E.0 at the end of this section, declared before any result. Outputs are in `research/article15/output/`
(`validation_*.csv`, `test_*.csv`, `params_*.csv`, `forecasts_*.csv`, `summary.json`).

- One deviation from E.0: E.0 said no row would go into `trials.csv`. I logged every (asset, model) pair anyway
  (T00198–T00222) plus the gold weekend study (T00223–T00225), because CLAUDE.md rule 6 is stricter. This adds
  information and changes no decision.
- Loss is QLIKE, reported as gain = mean loss(benchmark) − mean loss(model), so positive means the model is better.
- DM = Diebold–Mariano with Newey–West 5 lags. Holm correction within each asset and test family.

### E.1 Validation (decision period) and test (confirmation; opened holdout)

| asset (validation days) | model | gain vs RW30 | Holm p vs RW30 | gain vs EWMA94 | Holm p vs EWMA94 | test gain vs EWMA94 |
|---|---|---|---|---|---|---|
| BTC (1067, 2023-01-01 → 2025-12-02, truth 15m RV) | EWMA94 | 0.099 | 0.14 | — | — | — |
| | EWMA-opt (λ 0.89) | 0.042 | **0.009** | −0.057 | 1 | −0.002 |
| | GARCH-N | 0.157 | 0.29 | 0.058 | 1 | 0.006 |
| | GARCH-t | 0.148 | 0.29 | 0.050 | 1 | 0.002 |
| | GJR-N | 0.162 | 0.29 | 0.064 | 1 | 0.020 |
| | HAR-RV | **0.196** | 0.29 | 0.097 | 1 | 0.029 |
| NQ (4004, 2010-01-04 → 2025-12-02, truth r²) | EWMA94 | 0.050 | 1.8e-7 | — | — | — |
| | EWMA-opt (λ 0.95) | 0.044 | 4.5e-6 | −0.005 | 0.063 | −0.001 |
| | GARCH-N | 0.087 | 1.8e-7 | 0.037 | 4.5e-4 | 0.018 |
| | GARCH-t | 0.091 | 1.8e-7 | 0.041 | 4.5e-4 | 0.009 |
| | **GJR-N** | **0.117** | 2.5e-9 | **0.068** | **2.4e-6** | **0.043** |
| ES (4004, same) | EWMA94 | 0.069 | 9.1e-8 | — | — | — |
| | EWMA-opt (λ 0.945) | 0.067 | 2.2e-7 | −0.003 | 0.13 | −0.001 |
| | GARCH-N | 0.118 | 2.2e-7 | 0.049 | 4.5e-4 | 0.052 |
| | GARCH-t | 0.118 | 1.7e-7 | 0.049 | 2.8e-4 | 0.042 |
| | **GJR-N** | **0.161** | 6.8e-8 | **0.092** | **1.1e-4** | **0.111** |
| GOLD = GLD (3250, 2013-01-02 → 2025-12-02, truth r²) | EWMA94 | 0.040 | 0.002 | — | — | — |
| | EWMA-opt (λ 0.955) | 0.043 | 3.6e-4 | 0.003 | 0.55 | −0.005 |
| | GARCH-N | 0.057 | 0.002 | 0.017 | 0.105 | −0.010 |
| | **GARCH-t** | **0.059** | 0.002 | 0.019 | 0.088 | −0.015 |
| | GJR-N | 0.055 | 0.002 | 0.015 | 0.126 | −0.014 |

- Test year (2025-12-03 → 2026-12-02; 365 BTC days, 251 others): no model is significantly better than EWMA94 on its
  own (Holm p ≥ 0.16). The test year is confirmation only: the rule requires the sign, not significance.
- BTC robustness (truth = r² instead of RV): EWMA94 beats RW30 (Holm p 0.014). No model beats EWMA94 (Holm p ≥ 0.59).
  The conclusion is unchanged.

### E.2 Calibration and stability (validation)

| asset | model | mean truth/forecast | MZ slope | 1.96σ exceedance (Kupiec p) | 2.576σ exceedance (Kupiec p) | years better than RW30 | params (range over refits) |
|---|---|---|---|---|---|---|---|
| BTC | EWMA94 | 1.21 | 0.66 | 7.9% (7e-5) | 3.9% (3e-13) | 3/3 | — |
| | HAR-RV | 0.81 | 0.59 | 5.6% (0.36) | 1.6% (0.07) | 3/3 | — |
| | GJR-N | 0.82 | 0.87 | 5.1% (0.93) | 1.7% (0.04) | 3/3 | γ 0.02–0.21, β 0.50–0.94 (unstable) |
| NQ | EWMA94 | 1.11 | 0.86 | 6.4% (6e-5) | 2.4% (3e-13) | 12/16 | — |
| | GJR-N | 0.95 | 0.86 | 4.9% (0.76) | 1.7% (5e-5) | 14/16 | α 0–0.036, β 0.89–0.94, γ 0.08–0.16; 26/300 boundary hits |
| ES | EWMA94 | 1.12 | 0.88 | 6.4% (1e-4) | 2.5% (8e-15) | 14/16 | — |
| | GJR-N | 0.97 | 0.84 | 4.8% (0.55) | 1.6% (3e-4) | 14/16 | α 0–0.008, β 0.84–0.93, γ 0.12–0.22; **259/300 boundary hits (α = 0)** |
| GOLD | EWMA94 | 1.12 | 0.64 | 6.6% (1e-4) | 2.5% (3e-13) | 10/13 | — |
| | GARCH-t | 0.96 | 0.74 | 5.2% (0.55) | 1.5% (0.004) | 12/13 | ν 5–8 |

Reading the table:
- EWMA94 under-forecasts on average on every asset (truth/forecast 1.11–1.21): its σ̂ is too low by about 5–10%.
- The GARCH family is closer to 1.
- Every model fails the 1% tail test (Kupiec p < 0.05 for 2.576σ). Daily returns have fatter tails than a normal
  distribution with the forecast σ̂. A σ̂-based "1% move" is therefore NOT a 1% event.
- ES GJR-N puts α at the grid boundary 0 in 259 of 300 refits. This is a known S&P 500 property: the whole ARCH effect
  comes through negative returns (γ). It is a boundary, not a fit failure, but parameter standard errors are not
  available from a grid search.
- Fit time per 300 refits: GJR-N 83–89 s. EWMA under 0.01 s.

### E.3 Gold weekend study (XAUUSDT, 226 Monday–Friday sessions, 2026-01-23 → 2026-12-04)

Truth: 15m realized variance per session (Monday = Saturday + Sunday + Monday UTC days). Forecast: EWMA 0.94.

| method | what one observation is | QLIKE | truth/forecast Mondays (45) | truth/forecast Tue–Fri (181) |
|---|---|---|---|---|
| A calendar days | one UTC day, weekend days are observations | 0.317 | **0.51** | **1.24** |
| B folded return | one session, r = ln(C_Mon / C_Fri) | 0.288 | 1.16 | 0.88 |
| C session RV | one session, v = Σ r_d² over its days | 0.291 | 1.14 | 0.875 |

Diebold–Mariano tests:
- C vs A: gain 0.026, p 0.25.
- B vs A: p 0.19.
- C vs B: p 0.51.
None is significant.

Mean r² by UTC weekday (×1e-4, Mon → Sun): 1.78, 3.14, 3.66, 3.61, 4.68, 0.10, 0.73. Weekend days carry 4.7% of
weekly variance. GLD (2013–2025) has Monday r² = 1.09 × the weekday average: Monday is not a quiet day for gold.

**Questions from the brief, answered:**
- *Unit of one observation:* one trading session (Monday–Friday). λ 0.94 therefore decays per session, about 5 per
  week, not per calendar day.
- *What Monday represents:* Friday 24:00 UTC → Monday 24:00 UTC, i.e. weekend drift plus the Monday session.
- *λ / horizon consistency:* the forecast horizon is one session. For z over n daily returns, k = the number of
  sessions spanned.
- *Comparability with a normal session:* the Monday observation is larger by construction (it adds weekend variance).
  The calibration table shows C forecasts Monday slightly too high and Tue–Fri slightly too low (1.14 / 0.875). The
  bias is in the opposite direction to A and about four times smaller.
- *Does it bias Monday risk?* A overstates the weekend and understates Monday risk relative to the session it
  forecasts. C has a small residual bias, which is stated on the page.
- *Choice:* C. B is equally good statistically, but C keeps total variance (B loses weekend moves that reverse) and is
  the variance of what a trader holds over a weekend.
- *Evidence status:* **NOT significant**, one year of data, inside the opened period.
- *BTC:* stays on calendar days. It trades 24/7 with no session structure; no evidence was found or tested to change
  it.

### E.0 Volatility model comparison — design declared before results (unchanged)

Declared 2026-12-07 17:45 UTC (2026-12-08 00:45 Asia/Ho_Chi_Minh), before any forecast in this study was computed.
Code: `research/article15/run.py`; model functions in `lab/signals/volatility.py`. Forecasting test, not a trading
test: like article 8, no row is added to `research/trials.csv`; the number of hypotheses is counted here instead.

**Question.** For each asset separately, which daily variance forecast is best one day ahead, and is it better than
(a) a 30-day average and (b) the dashboard's current EWMA λ 0.94?

**Data (all returns r_t = ln C_t − ln C_{t−1}, zero mean assumed).**
| asset | series | truth (target) | forecast days |
|---|---|---|---|
| BTC | BTCUSDT perp daily close (data.binance.vision, `BTCUSDT_last_1d`), UTC days | realized variance RV_t = Σ of the 96 squared M15 log returns of day t (`BTCUSDT_last_15m`, ≥ 90 bars); r_t² as robustness | from 2022-01-01 |
| NQ | ^NDX cash index daily close (Yahoo, `NDX_1d`) | r_t² (no intraday history available for free) | from 2003-01-01 |
| ES | ^GSPC cash index daily close (Yahoo, `SPX_1d`) | r_t² | from 2003-01-01 |
| GOLD | GLD ETF daily close (Yahoo, new raw download) as the long-history gold proxy | r_t² | from 2008-01-01 |

**Periods.** Train (only used to choose λ for EWMA-opt): BTC 2021-02 → 2022-12-31; NQ/ES 1999-02 → 2009-12-31;
GOLD 2004-12 → 2012-12-31. **Validation (the decision period)**: BTC 2023-01-01 → 2025-12-02; NQ/ES 2010-01-01 →
2025-12-02; GOLD 2013-01-01 → 2025-12-02. **Test (confirmation only)**: 2025-12-03 → 2026-12-02 for all four. This
period was opened on 2026-12-07 for articles 13–14 (price direction on BTC, NQ, ES) and gold prices in it were viewed
during this audit, so it is **not an untouched holdout**; it has never been used to choose a volatility model.
BTC 2022–2025 was already used by article 8 (RW30, EWMA, GARCH, HAR were compared there): BTC validation is not fresh.

**Models (forecast for day t+1 made with data ≤ t).**
1. RW30 — mean of the last 30 r² (benchmark).
2. EWMA94 — λ 0.94, start = mean of first 30 r² (the dashboard model).
3. EWMA-opt — λ from the grid 0.850, 0.855, …, 0.995 minimising mean QLIKE over the train period only, then fixed.
4. GARCH-N — GARCH(1,1), Gaussian quasi-likelihood, variance targeting (article 8 code, unchanged).
5. GARCH-t — GARCH(1,1) with standardised Student-t innovations, ν from {4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 60}.
6. GJR-N — GJR-GARCH(1,1): h = ω + (α + γ·1[r<0]) r² + β h, Gaussian, ω = (1 − α − β − γ/2)·var.
7. HAR-RV — BTC only (article 8 code). NQ, ES, GOLD: **NOT_EVALUABLE** (no free intraday history).
GARCH-family: expanding window, re-fitted on the first day of each month with returns before that day, numpy grid
search (scipy is not installed; no new library). First fit needs ≥ 365 returns (BTC) / ≥ 750 returns (NQ, ES, GOLD).
All models are scored on the **same days** (days where every model of that asset has a forecast).

**Loss and tests.**
- Primary loss QLIKE. With truth x > 0: L = x/h − ln(x/h) − 1. Where the truth can be 0 (r² on a flat day) the
  equivalent L* = x/h + ln h is used; L and L* differ by a model-independent term, so every loss *difference* is
  identical. Tables report mean loss differences.
- Secondary: MSE of variance; MSE of log variance (BTC, RV > 0 only); calibration mean(x/h), Mincer–Zarnowitz slope,
  exceedance of |r| > 1.96σ̂ and > 2.576σ̂ with Kupiec tests; per-year loss difference; loss in the high-volatility
  tercile (ex-ante RW30 level); loss on the day after a |r| > 3σ̂_RW30 shock; parameter ranges and boundary hits;
  fit time.
- Diebold–Mariano, Newey–West 5 lags. Family 1: each model vs RW30, one-sided (H0: not better). Family 2: each
  model vs EWMA94, two-sided. Holm within each asset and family (BTC 6 + 5 tests, others 5 + 4).

**Decision rule per asset.** Keep EWMA94 unless a model (lowest mean validation loss) beats EWMA94 with Holm p < 0.05
in family 2 on validation AND also has a lower mean loss than EWMA94 on the test period. If no model beats RW30
(family 1, Holm p < 0.05): "NO CLEAR WINNER — not shown better than a 30-day average". Otherwise, when EWMA94 is kept
without a significant difference: "NO CLEAR WINNER vs EWMA94".

**GOLD dashboard series (XAUUSDT perp, 24/7, listed 2025-12-11).** Weekend handling is studied separately
(section F/GOLD): calendar-day EWMA (A), weekend-folded return (B), session realized variance (C); scored on the same
targets (Tue–Fri UTC-day M15 RV; Monday session = Sat + Sun + Mon M15 RV). One year of data inside the opened period:
descriptive, low power, no claim of significance beyond what the tests show.

## F. Model selection (applied by the declared rule, `run.decide`)

| asset | chosen | rejected (reason) | beats 30-day average? | significant vs EWMA94? | limits |
|---|---|---|---|---|---|
| BTC | **EWMA λ 0.94** | HAR-RV, GJR-N, GARCH-N, GARCH-t: better mean loss but Holm p = 1 vs EWMA94. EWMA-opt: worse than EWMA94 | EWMA94 Holm p 0.14 (RV truth) / 0.014 (r² truth); only EWMA-opt passes on RV truth | no → **NO CLEAR WINNER vs EWMA94** | Validation 2023–2025 overlaps article 8 (not fresh); 3 years only |
| GOLD | **EWMA λ 0.94** (session clock on the page) | GARCH-t / GARCH-N / GJR-N: Holm p 0.09–0.13; worse than EWMA94 on the test year | yes, all models (Holm p ≤ 0.002) | no → **NO CLEAR WINNER vs EWMA94** | Selected on GLD (NYSE close), applied to XAUUSDT (24/7). Instrument and clock differ |
| NQ | **GJR-GARCH(1,1), normal** | GARCH-N/t: smaller gains; EWMA-opt: no gain; EWMA94: beaten | yes | **yes**, Holm p 2.4e-6; test gain +0.043 | *2026-12-08:* training data verified (L.1); choice unchanged under scenarios A/B/C (L.2); the page now runs this exact estimator (N) |
| ES | **GJR-GARCH(1,1), normal** | as NQ | yes | **yes**, Holm p 1.1e-4; test gain +0.111 | α at boundary 0; page runs this exact estimator (N) |

The earlier BTC result (article 8: EWMA beats a 30-day average) does NOT show that EWMA beats GARCH or HAR. Here
GARCH-family and HAR have lower mean loss than EWMA on BTC, but the difference is not significant.

## G. Data quality and latency (V1–V11, `lab/live/checks.py`)

### G.1 Statuses
| status | meaning | number shown? |
|---|---|---|
| VALID | all checks of the block pass | yes |
| WARNING | delay 15–60 min; outlier (robust z > 10) among the bars used; V10 basis jump; percentile with fewer than 250 forecasts (hidden); pre-roll bars in a level or ATR window | yes, with the reason |
| MARKET CLOSED | venue not trading (CME schedule), so freshness is not judged | yes (last closed values) |
| INCOMPLETE CANDLE | reserved: an unclosed bar is never used. `closed_bars` drops it and the reason line says so | — |
| STALE DATA | delay above 60 min, or last closed bar older than 30 min (Binance) / 45 min (futures) while open, or daily series not up to date | **no** |
| INSUFFICIENT DATA | fatal frame problem, too few bars, a missing session in the window, an incomplete killzone or H4 window, no roll decision possible | **no** |

Statuses are per block: price, momentum, volatility, ATR, levels, and each level row. A failing block never hides
another. Nothing is forward-filled or zero-filled. A failing level is not replaced by an older session.

### G.2 Rules
| rule | check | where | outcome on 2026-12-07 17:58 UTC |
|---|---|---|---|
| V1 | UTC tz-aware, unique, increasing index (`check_candles`) | `frame_problems` | pass, all |
| V2 | 15m opens on grid; Yahoo live partial row at `regularMarketTime` removed; any other off-grid row is fatal (time-zone shift) | `drop_live_row`, `frame_problems` | NQ/ES: 1 live row removed each |
| V3 | bar closed iff open + interval ≤ provider data time | `closed_bars`, `closed_daily` | 1 incomplete bar excluded per market |
| V4 | delay = now − data time: WARNING > 15 min, STALE > 60 min | `freshness` | BTC/GOLD 0; NQ 10.0 min; ES 9.9 min |
| V5 | age of last closed bar: STALE > 30 min (Binance) / 45 min (futures) while open | `freshness`, `cme_open` | pass |
| V6 | last closed daily bar = expected previous session (UTC day; NYSE calendar) | `_daily_block`, `expected_last_daily` | pass; caught the `range=max` down-sampling (STALE) |
| V7 | no missing session in the block's window (momentum 131, σ 131, ATR 30 bars); every 15m bar of a killzone; all 7 H4 bars of a swing | `daily_window_gaps`, `_bars_complete` | pass |
| V8 | invalid OHLC, non-positive price, NaN | `frame_problems` | pass |
| V9 | outliers (robust z > 10) among the bars that feed the number: WARNING only | `frame_problems(warn_since=…)` | none in current windows |
| V10 | futures / cash close ratio vs 20-day median: WARNING beyond 0.5% | `basis_check` | NQ −0.14%, ES −0.16% |
| V11 | σ needs ≥ 130 returns; percentile needs ≥ 250 forecasts | `summarize` | GOLD 228 → WARNING, percentile hidden |
| roll | front = first quarterly contract whose CME last trading day (K.1; third-Friday rule only beyond the CME table, labelled NOT_VALIDATED) is after the session date; next contract from the session after the first closed session where its 15m-summed volume is larger; INSUFFICIENT if neither has volume in the last 5 business days | `quarterly_contracts`, `last_trade_day`, `session_volumes`, `choose_contract` | MNQZ26 / MESZ26 |
| holidays | *2026-12-08:* CME-published closures and early closes 2025-12-30 → 2028-01-02 are in `checks.cme_open` (K.2): no bar is expected inside them and freshness shows MARKET CLOSED. Outside that range: regular schedule, missing bars fail closed with "NOT_VALIDATED" in the reason. (First run: not modelled.) | `cme_calendar`, `cme_open` | — |

### G.3 Latency (probe `research/article15/latency_probe.py`, summary `research/article15/latency_report.py`)
Delay = receive time − Yahoo `meta.regularMarketTime`, counted only while the venue is open.
Window 2026-12-07 17:27 → 2026-12-07 23:29 UTC.

| ticker | polls (market open) | delay median / p90 / max (min) |
|---|---|---|
| ES=F | 49 (49) | 10.0 / 10.02 / 10.05 |
| GLD | 48 (42) | 0.04 / 0.14 / 0.32 |
| MESH27.CME | 48 (48) | 10.3 / 10.92 / 11.41 |
| MESZ26.CME | 48 (48) | 10.0 / 10.02 / 11.55 |
| MNQH27.CME | 48 (48) | 10.16 / 10.67 / 11.08 |
| MNQZ26.CME | 49 (49) | 10.0 / 10.01 / 10.02 |
| NQ=F | 49 (49) | 10.0 / 10.02 / 10.03 |
| ^GSPC | 48 (42) | -0.0 / 0.01 / 0.04 |
| ^NDX | 48 (42) | 0.02 / 0.04 / 0.06 |
| Binance BTCUSDT | 48 | clock: Binance server − local receive = 1.55 s (range [1.39, 1.65]); last kline still trading in 98% of polls |
| Binance XAUUSDT | 48 | clock: Binance server − local receive = 1.52 s (range [1.4, 1.66]); last kline still trading in 100% of polls |
- Yahoo returns no `exchangeDataDelayedBy` field. The ~10-minute futures delay is measured, not documented.
- The page reads data time from each response, so it adapts if the delay changes.
- **Verdict: MEASURED in one window only, NOT_VALIDATED** across days, the Asian/European sessions of other days,
  holidays and roll weeks. *2026-12-08:* this probe measured data age, not candle publication delay; the new probe
  and its results are in section O.
- Legal free alternatives for real-time CME data were not found. CME real-time data is licensed; brokers such as XM
  show CFDs, a different instrument.

## H. Reproducibility

- **Environment:** Python 3.13.15, numpy 2.5.5, pandas 3.1.2, pytest 9.2.0. scipy is not installed and was not added;
  no dependency was installed.
- **Run times** (UTC / Asia/Ho_Chi_Minh):
  - design declared 2026-12-07 17:45 / 2026-12-08 00:45;
  - model run finished about 17:50 / 00:50;
  - dashboard run 17:58:22 / 00:58;
  - latency probe planned for 9 hours from 17:27 / 00:27; Claude Code stopped it for low system memory, last poll 23:29 UTC / 06:29 (about 6 h, 48-49 polls per ticker).
- **Commands** (from the project root, `.venv`, `PYTHONPATH=.`):
  ```
  python -m research.article15.data          # downloads raw cross-check files (never overwrites)
  python -m research.article15.run           # model comparison + gold weekend -> research/article15/output/
  python -m research.article15.data_audit    # audit + SHA256 -> output/data_audit.json
  python -m research.article15.log_trials    # ONCE: appends T-rows to research/trials.csv
  python -m research.article15.latency_probe --hours 9 --every 300
  python -m research.article15.latency_report
  python -m lab.live.presession              # dashboard -> research/live/presession/*.html
  pytest -q
  ```
- **Raw data:**
  - `data/raw/yahoo/GLD_chart_2026-12-07.json`;
  - `data/raw/crosscheck/` (FRED_SP500, FRED_NASDAQ100, Coinbase pages, kraken_PAXGUSD, kraken_XBTUSD);
  - `data/raw/binance_api/article15/` (XAUUSDT 1d, 15m);
  - `data/raw/live/presession/<YYYYmmdd_HHMM>/` (every dashboard run);
  - `data/raw/live/latency/20261207_1727.jsonl`.
  - Processed inputs: `data/processed/{BTCUSDT_last_1d,BTCUSDT_last_15m,NDX_1d,SPX_1d}.parquet`.
- **SHA256** (49 files in `research/article15/output/data_audit.json`). Key ones:
  - BTCUSDT_last_1d `40bb8b70536ec131…`
  - BTCUSDT_last_15m `1d8169a5d1998a98…`
  - NDX_1d `02fe47d822e3b8bd…` (same as T00098)
  - SPX_1d `8842dae98a8807ad…`
  - GLD_chart_2026-12-07 `7580bf71aaf271df…`
  - FRED_NASDAQ100 `a9ba48ae2655ab5b…`
  - FRED_SP500 `5d9fbe296d625dcb…`
  - kraken_PAXGUSD `b443055ba7ea359d…`
- **Observation counts (returns):**
  | asset | returns | span | validation days | test days |
  |---|---|---|---|---|
  | BTC | 2161 | 2021-01-02 → 2026-12-02 | 1067 | 365 |
  | NQ | 7021 | 1999-01-05 → 2026-12-02 | 4004 | 251 |
  | ES | 7021 | same span | 4004 | 251 |
  | GOLD (GLD) | 5543 | 2004-11-19 → 2026-12-02 | 3250 | 251 |
  | Gold weekend | 226 sessions | — | — | — |
- **Parameters:**
  - λ grid 0.850–0.995, step 0.005 (30 values); λ chosen on train: BTC 0.89, NQ 0.95, ES 0.945, GOLD 0.955.
  - GARCH grids: coarse step 0.02 (0.01 for GARCH-N), then a fine grid of step/5.
  - ν ∈ {4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 60}.
  - Monthly expanding refits; first fit after 365 (BTC) / 750 returns.
  - Dashboard: `HORIZONS` 130/65/14/2; `Z_SHOW` 0.5; percentile window 730, LOW 20, HIGH 80; `STALE_MIN` 30/45;
    delay WARNING 15 / FAIL 60 min; basis tolerance 0.5% over 20 days; minimum 130 returns for σ and 250 forecasts for
    the percentile.
- **Trials:** T00198–T00222 (`a15_vol_forecast`, one row per asset and model) and T00223–T00225 (`a15_gold_weekend`).
  - Total now 225.
  - Label error in T00223–T00225: the key `method` holds the session-subset name; the metrics are complete. Per the
    rules the rows are kept and the script is fixed (see J.2).
  - Existing rows T00001–T00197 were verified byte-identical after the append.

## I. Tests

### I.1 Automated
`pytest -q` → **241 passed, 0 failed** (219 before this work).

| file | tests | covers |
|---|---|---|
| `tests/test_checks.py` (new, 16 functions) | — | closed bar by provider time, not local clock; Yahoo live row removed while a shifted series is fatal; duplicates / NaN / invalid OHLC fatal; CME schedule and missing bars; freshness states (VALID / WARNING / STALE / MARKET CLOSED); daily gap → INSUFFICIENT, missing Friday → STALE, short history → INSUFFICIENT; third Friday and expiry-day switch; roll on first closed crossover, not on an unfinished session, INSUFFICIENT without volume; session volumes only from closed sessions; incomplete London session → INSUFFICIENT (no older session used); stale daily bar hides PDH/PDL; gold session variance sums and maps weekends to Monday; gold σ per session and BTC unchanged; GJR path equals hand recursion and uses only past returns; old outliers do not warn but recent ones do; basis jump WARNING |
| `tests/test_presession.py` (+3) | 9 | previous week on Monday; futures Sunday evening; running session not shown as completed; earlier tests unchanged |
| `tests/test_volatility.py` (+6 items) | 10 functions | EWMA generic = EWMA forecast; GJR recovers asymmetry; t-GARCH recovers fat tails; Gaussian family equals article-8 GARCH; GJR and t forecasts use only past data |

No existing test was edited to fit the code.

### I.2 Independent recomputation (run 17:58 UTC)
| number | dashboard | recomputed (separate code, raw files of the run) | match |
|---|---|---|---|
| BTC σ̂ EWMA | 0.0511589599310072 | 0.05115895993100718 (explicit loop) | yes |
| BTC ATR(14) Wilder | 3953.5256 | 3953.5256 (`ewm(alpha=1/14)`; the simple mean would be 4032.31) | yes |
| BTC PDH / PDL, ROC 65 | 47,289.0 / 42,925.2, −45.07% | same | yes |
| BTC / GOLD Asia, London H/L | table D.1 | same (12 and 16 bars counted) | yes |
| GOLD session σ̂ | 0.017588256139486 | 0.01758825613948607 (different weekday-to-session mapping code) | yes |
| NQ / ES GJR σ̂ | 0.0234333 / 0.0144496 | identical (recursion re-written, same grid fitter `fit_garch_family`) | yes. The fitter itself is checked by the parameter-recovery tests, not independently |
| NQ / ES PDH, PDL, PWH, PWL | table D.1 | same, from the raw contract JSON | yes |
| NQ / ES ROC 65 | −7.71% / −4.82% | −7.713% / −4.820% | yes |

### I.3 Fail-closed in a live run
- With `range=max`, Yahoo returned down-sampled index bars: last bar 2026-10-01 for ^NDX.
- NQ/ES momentum and volatility were shown as **STALE DATA** ("last closed daily bar 2026-10-01, expected
  2026-12-04"), with no numbers.
- The other blocks and markets stayed visible.

## J. Remaining risks and counter-review

### J.1 Why the status is PARTIAL, not COMPLETE (first run; current list in R.1)
1. **CME calendar NOT_VALIDATED.** The third-Friday expiry, holiday sessions and early closes could not be checked on
   cmegroup.com. The code fails closed on holidays (missing bars → INSUFFICIENT / STALE), but it may roll on the wrong
   day if the expiry rule were wrong.
2. **Latency NOT_VALIDATED.** One probe window; see G.3.
3. **NQ 2001–2005** ^NDX vs FRED disagreement is unresolved: 289 days differ by more than 50 bp, up to 2.4% level.
   It affects training and early refits only.
4. **Gold choices are not statistically significant:** the weekend method (p = 0.25) and EWMA vs GARCH-t
   (p = 0.088). One year of XAUUSDT, inside the opened period.

### J.2 Counter-review: errors found during this work
| # | error | severity | fixed? | evidence after fix |
|---|---|---|---|---|
| 1 | Yahoo `range=max` returns non-daily bars → momentum/σ would have used wrong closes | high | yes (`10y`, comment in code) | 2513 daily bars, max gap 4 days; blocks VALID; NQ/ES σ̂ recomputed |
| 2 | Roll recency window used calendar days (9) → could return a contract with only 2 old sessions | medium | yes (last 5 business days) | `test_roll_uses_first_closed_crossover…` passes |
| 3 | Outlier warnings computed over the whole history (e.g. 2020 crash) → permanent WARNING | low | yes (`warn_since` = bars feeding the number) | `test_old_outlier_is_not_a_warning…`; live blocks VALID |
| 4 | Trial rows T00223–T00225 label session subsets as `method` | low | **no** (trials are never edited); script fixed and documented | `log_trials.py` docstring |
| 5 | E.0 said no `trials.csv` rows; rows were added (rule 6) | info | deviation recorded (E) | T00198–T00225 |
| 6 | Futures daily volume from Yahoo duplicated on 2026-12-04 → wrong crossover if used | high (data) | avoided (15m-summed volume) | C.3 |
| 7 | Coinbase 2026-11-13 candle wrong | provider | n/a (reference only) | C.1 |
| 8 | Dashboard GJR is fitted once on 10 years; the validated estimator refits monthly on an expanding window from 1999 | medium | **yes, 2026-12-08** (section N); first run: no, documented | Parameters today NQ α .028 β .864 γ .164 vs last research refit α .024 β .900 γ .132: same model class, different estimates |
| 9 | Percentile history for NQ/ES uses parameters fitted on all 10 years (in-sample for past points) | low | **yes, 2026-12-08**: every past value now uses only the monthly fit made before it (N) | the latest σ̂ itself uses only data up to the last close |
| 10 | GOLD model chosen on GLD (NYSE close) but applied to XAUUSDT (24/7, session clock) | medium | **no**; XAUUSDT history too short to select on | F |
| 11 | z for NQ/ES now uses the GJR σ̂ (was EWMA) → z values change slightly (e.g. NQ mid −0.41 → −0.42) | info | intended; arrows threshold and bias rules unchanged (bias uses ROC signs only) | D.1 |
| 12 | Session-volume crossover can be distorted near holidays (Yahoo dropped 15m bars on 2026-11-27) | medium | partly (INSUFFICIENT only when volume is absent) | C.3 |

### J.3 Other risks
- Yahoo is an unofficial API with no SLA, and its terms restrict use. It can change format or block requests at any
  time. The page then shows an error per market.
- Kupiec 1% tests fail for every model: σ̂-based tail bands understate extreme moves.
- BTC validation overlaps article 8 (not fresh). The test year for all assets is the opened holdout.
- The NYSE holiday list covers 2026–2027 only. From 2028 the gap check reports "not possible" (WARNING), and
  `expected_last_daily` ignores holidays it does not know.
- Funding is not on the page. Any BTC/GOLD perp holding cost must be checked separately.

### J.4 Git scope (no commit made)
- **Tracked files changed by this work:**
  - `lab/signals/volatility.py` (was clean): GJR / t-GARCH family, generic EWMA.
  - `tests/test_volatility.py` (was clean).
  - `SPEC.md`: one status line appended; owner's earlier edits untouched.
  - `research/trials.csv`: 28 rows appended; old rows identical.
- **Untracked files changed or created by this work:**
  - `lab/live/checks.py` (new);
  - `lab/live/presession.py` (rewritten; untracked, created in earlier sessions; backup of the previous version in the
    session scratchpad);
  - `tests/test_checks.py` (new), `tests/test_presession.py`;
  - `research/article15/` (new);
  - this report.
- **Owner's uncommitted changes:** not touched: `.gitignore`, `engine.py`, `download.py`, `flow.py`,
  `us_calendar.py`, `momentum.py`, `holdout.md`, `test_contract.py` and the other untracked files.
- No reset, checkout, stash, clean, commit or push. No order sent; no trading or capital configuration changed.

### J.5 Owner's decisions worth revisiting (my own opinions)
- **Accept GJR for NQ/ES on the page.** I think yes: the gain is large, stable (14 of 16 years) and confirmed on the
  test year. A purist would refit monthly with the full history; the 10-year single fit is a pragmatic shortcut.
- **Gold:** keep EWMA plus the session clock until XAUUSDT has 2+ years; then re-run E.3 on fresh data (after
  2026-12-07), which would be a real out-of-sample test.
- **BTC:** HAR-RV is the best point estimate, but not significantly. Switching is not justified yet. A new fresh-data
  check after 2026-12-07 would settle it.
- *superseded (K):* **CME facts:** please check the expiry and holiday calendar once on cmegroup.com from your own
  browser, and tell me the dates. Then NOT_VALIDATED can become VALIDATED.

---

# Follow-up 2026-12-08 (sections K–R)

Work done 2026-12-08 01:50 → 03:00 UTC (08:50 → 10:00 Asia/Ho_Chi_Minh). Every raw response read today is stored
unchanged; SHA256 (first 16 hex digits; full values: `sha256sum` on the file) are listed where the file is cited.

## K. CME calendar, expiry and futures roll

Sources were read through a real browser (the wmux browser panel), because scripted requests to cmegroup.com are
refused. Raw files (`data/raw/cme/`), retrieval time UTC / Asia/Ho_Chi_Minh:

| file | content | retrieved | SHA256 |
|---|---|---|---|
| `trading-hours_20261208T015321Z.json` | text of https://www.cmegroup.com/trading-hours.html (2026/2027 holiday lists, holiday notes) | 01:53:21 / 08:53:21 | `f354d40ba6cc8586…` |
| `trading-hours-windows_MES_MNQ_ES_NQ_20261208T015436Z.json` | `/services/trading-hours-by-product?id=8667,8668,133,146` for every CME holiday window 2026-09 → 2028-01 + a normal week + both expiry weeks | 01:54:37 / 08:54:37 | `c05c35eaf8b20994…` |
| `trading-hours-windows2_MES_MNQ_ES_NQ_20261208T015515Z.json` | same endpoint, 2026-01 → 2026-07 holidays and the reopen days around every closure | 01:55:15 / 08:55:15 | `4681b308910d36cb…` |
| `trading-hours-by-product_MES_MNQ_ES_NQ_2026-2027_20261208T015422Z.json` | failed request (one 2-year range): body `{"message": "Internal server error"}`; kept as a record, not used | 01:54:22 | `83496791fbd65e08…` |
| `contractspecs_calendar_MES_MNQ_20261208T015606Z.json` | `/CmeWS/mvc/ContractSpecs/List/productId/{8667,8668}` and `/CmeWS/mvc/ProductCalendar/Future/{8667,8668}` | 01:56:06 / 08:56:06 | `66cacd18c508461d…` |
| `micro-e-mini-*_contract_specifications_*.json` | page text of the two spec pages (values load by script, so the API above is the evidence) | 01:55:45–01:55:55 | `38a110748bbab156…`, `14507e6410e1f914…` |

CME ids: MES 8667, MNQ 8668, ES 133, NQ 146. In every window the four products returned **identical** schedules.
All times below are **America/Chicago (CT)** as CME publishes them; New York = CT + 1 h.

### K.1 Contract facts (VERIFIED)

From the CME contract specs (both products): contract unit $2 × Nasdaq-100 (MNQ) / $5 × S&P 500 (MES); tick 0.25
index points = $0.50 / $1.25; quarterly contracts (Mar, Jun, Sep, Dec), five listed; **financially settled**;
termination of trading "9:30 a.m. ET on the 3rd Friday of the contract month"; CME Globex "Sunday 5:00 p.m. – Friday
4:00 p.m. CT with a daily maintenance period from 4:00 – 5:00 p.m. CT". The settlement-procedure details are only a
link (not read): the final settlement price method (opening quotation) is **NOT_VALIDATED** here.

| contract (MNQ and MES identical) | first trade | **last trade = final settlement date (CME)** | third-Friday rule | CME field `expirationDate` |
|---|---|---|---|---|
| Z26 | 2025-09-19 | **2026-12-18** (Fri) | 2026-12-18 | 2026-12-01 (contract month, not expiry) |
| H27 | 2025-12-19 | **2027-03-19** (Fri) | 2027-03-19 | 2027-03-01 |
| M27 | 2026-03-20 | **2027-06-17 (Thu)** | 2027-06-18 = Juneteenth (observed) | 2027-06-01 |
| U27 | 2026-06-18 | **2027-09-17** (Fri) | 2027-09-17 | 2027-09-01 |
| Z27 | 2026-09-18 | **2027-12-17** (Fri) | 2027-12-17 | 2027-12-01 |
| H28 | 2026-12-18 | **2028-03-17** (Fri) | 2028-03-17 | 2028-03-01 |

Definitions kept apart:
- *Last trading date/time*: trading in the expiring contract stops 09:30 New York on the last trade date.
- *Settlement*: same date (CME `settlement` field), cash settlement.
- *`expirationDate`* in the CME calendar API is the first day of the contract month, **not** the last trade date.
- *Holiday closure / early close*: K.2. *Volume crossover / actual roll*: K.3. The roll is never set from the expiry
  date alone: expiry only decides when the expiring contract can no longer be the front one.

**Defect found and fixed:** the code used "third Friday" for every quarter. For M27 that is 2027-06-18, a CME holiday;
CME's last trade day is 2027-06-17. On session 2027-06-17 the old code would still have shown MNQM27/MESM27 after
trading in it stopped at 09:30. Reproduced before the fix (`quarterly_contracts(2027-06-17)` → `MNQM27, MNQU27`), fixed
by reading the CME table (`lab/data/cme_calendar.LAST_TRADE`, `presession.last_trade_day`); beyond 2028-03 the
third-Friday rule is used and labelled `NOT_VALIDATED` on the page. Tests: `tests/test_cme_calendar.py`.

### K.2 Holiday closures and shortened sessions (2026: VERIFIED; 2027: PARTIALLY VERIFIED / PROVISIONAL)

Regular schedule (CME specs and the normal-week window): Sunday 17:00 → Friday 16:00 CT, daily halt 16:00–17:00 CT
Monday–Thursday. Closures on top of it (`lab/data/cme_calendar.CLOSURES`, used by `checks.cme_open`):

| event | closed from (CT) | to (CT) | New York | what | status |
|---|---|---|---|---|---|
| New Year's Day 2026 | 2025-12-31 Wed 17:00 | 2026-01-01 Thu 17:00 | 18:00 → Thu 18:00 | no session until Thu 17:00 | PUBLISHED, past |
| Martin Luther King Day 2026 | 2026-01-19 Mon 12:00 | 2026-01-19 Mon 17:00 | 13:00 → 18:00 | halt | PUBLISHED, past |
| Presidents Day 2026 | 2026-02-16 Mon 12:00 | 2026-02-16 Mon 17:00 | 13:00 → 18:00 | halt | PUBLISHED, past |
| Good Friday 2026 | 2026-04-03 Fri 08:15 | 2026-04-03 Fri 16:00 | 09:15 → 17:00 | early close 08:15 (a CME trade date while NYSE was closed) | PUBLISHED, past |
| Memorial Day 2026 | 2026-05-25 Mon 12:00 | 2026-05-25 Mon 17:00 | 13:00 → 18:00 | halt | PUBLISHED, past |
| Juneteenth 2026 | 2026-06-19 Fri 12:00 | 2026-06-19 Fri 16:00 | 13:00 → 17:00 | close 12:00 | PUBLISHED, past |
| Independence Day 2026 (obs.) | 2026-07-03 Fri 12:00 | 2026-07-03 Fri 16:00 | 13:00 → 17:00 | close 12:00 | PUBLISHED, past |
| Labor Day 2026 | 2026-09-07 Mon 12:00 | 2026-09-07 Mon 17:00 | 13:00 → 18:00 | halt | PUBLISHED, past |
| Thanksgiving 2026 | 2026-11-26 Thu 12:00 | 2026-11-26 Thu 17:00 | 13:00 → 18:00 | halt | PUBLISHED, past; consistent with Yahoo bars (below) |
| Day after Thanksgiving 2026 | 2026-11-27 Fri 12:15 | 2026-11-27 Fri 16:00 | 13:15 → 17:00 | early close 12:15 | PUBLISHED, past; consistent with Yahoo bars |
| Christmas 2026 | 2026-12-24 Thu 12:15 | 2026-12-25 Fri 16:00 | 13:15 → Fri 17:00 | early close Thu, closed Fri; reopen Sun 12-27 17:00 | PROVISIONAL |
| New Year's Day 2027 | 2026-12-31 Thu 17:00 | 2027-01-01 Fri 16:00 | 18:00 → Fri 17:00 | regular close Thu 16:00, closed Fri; reopen Sun 01-03 | PROVISIONAL |
| Martin Luther King Day 2027 | 2027-01-18 Mon 12:00 | 2027-01-18 Mon 17:00 | 13:00 → 18:00 | halt | PROVISIONAL |
| Presidents Day 2027 | 2027-02-15 Mon 12:00 | 2027-02-15 Mon 17:00 | 13:00 → 18:00 | halt | PROVISIONAL |
| Good Friday 2027 | 2027-03-25 Thu 17:00 | 2027-03-26 Fri 16:00 | 18:00 → Fri 17:00 | closed Fri | PROVISIONAL |
| Memorial Day 2027 | 2027-05-31 Mon 12:00 | 2027-05-31 Mon 17:00 | 13:00 → 18:00 | halt | PROVISIONAL |
| Juneteenth 2027 (obs.) | 2027-06-18 Fri 12:00 | 2027-06-18 Fri 16:00 | 13:00 → 17:00 | close 12:00 | PROVISIONAL |
| Independence Day 2027 (obs.) | 2027-07-05 Mon 12:00 | 2027-07-05 Mon 17:00 | 13:00 → 18:00 | halt | PROVISIONAL |
| Labor Day 2027 | 2027-09-06 Mon 12:00 | 2027-09-06 Mon 17:00 | 13:00 → 18:00 | halt | PROVISIONAL |
| Thanksgiving 2027 | 2027-11-25 Thu 12:00 | 2027-11-25 Thu 17:00 | 13:00 → 18:00 | halt | PROVISIONAL |
| Day after Thanksgiving 2027 | 2027-11-26 Fri 12:15 | 2027-11-26 Fri 16:00 | 13:15 → 17:00 | early close 12:15 | PROVISIONAL |
| Christmas 2027 (obs.) | 2027-12-23 Thu 17:00 | 2027-12-24 Fri 16:00 | 18:00 → Fri 17:00 | closed Fri | PROVISIONAL |
| New Year 2028 | — | — | — | Fri 2027-12-31 regular close, Sun 2028-01-02 regular open: no extra closure | PROVISIONAL |

- Products: MNQ, MES (and ES, NQ: identical). Source URL for every row: the `trading-hours-by-product` URL stored per
  window in the raw file; retrieved 2026-12-08 01:54–01:55 UTC (08:54–08:55 Asia/Ho_Chi_Minh).
- **Why PROVISIONAL:** CME's own note on the page: "This schedule is subject to change. Trading hours are usually
  finalized approximately two weeks prior to the holiday." Christmas 2026 is 16 days away. Re-read the endpoint about
  2026-12-14 and before each 2027 holiday; until then the dashboard uses the published values but this report does not
  call them final.
- **Trade dates:** on Monday holidays, Sunday-evening and Monday-morning trading belongs to Tuesday's trade date; on
  Thanksgiving, Wednesday-evening and Thursday trading belongs to Friday's. Weekdays without a CME trade date
  (`NO_TRADE_DATES`) equal the NYSE holidays in 2027 (test) and in 2026 except Good Friday 2026, when CME traded until
  08:15 CT and NYSE was closed. The dashboard keeps the NYSE calendar for the expected daily bars; the Good Friday 2026
  exception is past and outside every window the page uses.
- **UNRESOLVED (not modelled):** after the Friday holidays 2026-06-19, 2026-07-03 and 2027-06-18 the CME response lists
  a Saturday "open 05:00 / closed 17:00" event for the next trade date. It contradicts the Sunday 17:00 reopen listed in
  the same response; Saturday is kept closed. If CME really opened on a Saturday the page would show those bars as
  unexpected, never invent them.
- **Check against data (VERIFIED for the period with data):** Yahoo 15m bars of MNQZ26, MESZ26, MNQH27, MESH27 (raw
  `data/raw/live/presession/20261207_1758/`): normal week 2026-11-30 17:00 → 12-04 16:00 CT: 368 bars = 368 expected,
  0 bars inside a closure. Thanksgiving week: 0 bars inside the published closures and the last Friday bar opens 12:00
  CT (close 12:15 = the published early close). But Yahoo has **no bar from Wed 11-25 23:00 CT to Fri 11-27 08:15 CT**
  (114 of 153 expected bars missing, identical in all four contracts) although CME was open for most of it. That is a
  Yahoo gap, not a calendar error; the dashboard reports such a gap as INSUFFICIENT for any level that needs it.
- Code: `lab/data/cme_calendar.py` (data + `in_closure`, `coverage_note`), `lab/live/checks.cme_open` (regular hours
  minus closures). Outside 2025-12-30 → 2028-01-02 the regular schedule applies and the stale reason says
  "NOT_VALIDATED". Tests: `tests/test_cme_calendar.py` (expiry on a holiday, regular expiry, last trade days on business
  days, regular schedule unchanged, Christmas Eve early close, Thanksgiving halt and early close, Monday halt, full-day
  closures, no bars expected and MARKET CLOSED during a closure, NYSE/CME no-trade dates 2027, coverage flag).

### K.3 Futures roll audit

| question | answer (code: `lab/live/presession.py`) | evidence |
|---|---|---|
| current / next contract | the first two quarterly contracts whose CME last trade date is after the current session date (`quarterly_contracts`) | K.1, tests |
| volume source | Yahoo 15m bars of both contracts (60 days); Yahoo **daily** volume is not used (duplicated values: MNQZ26 12-03 = 12-04 = 3,831,269 in the 2026-12-07 file; 12-04 = 12-07 = 4,133,191 and MES 12-04 = 12-07 = 1,768,163 in the 2026-12-08 02:13 file) | raw files |
| unit of comparison | whole CME session (sum of its closed 15m bars), keyed by New York date + 6 h | `session_volumes` |
| only closed bars? | yes: bar open + 15 min ≤ provider data time; and only sessions whose 17:00 New York end ≤ provider data time | `test_unclosed_15m_bar_is_not_counted`, `test_no_lookahead_…` |
| look-ahead | none: a session counts only after it ended; a crossover switches from the NEXT session; future bars change nothing | `tests/test_roll.py`, `tests/test_checks.py` |
| missing volume | a session with NaN for either contract is dropped (never read as a crossover); no session for both in the last 5 business days → INSUFFICIENT (futures price, ATR, levels hidden; cash-index momentum/σ still shown) | `test_missing_volume_…`, `test_roll_uses_first_closed_crossover…` |
| missing next-contract data | INSUFFICIENT (fail-closed even far from expiry: the futures blocks are hidden) | `test_missing_next_contract_data_is_insufficient` |
| holidays / shortened sessions | closures known (K.2); a shortened session counts only after its scheduled 17:00 New York end. Holiday trade dates are split over two keys (e.g. Thanksgiving Thursday morning keyed 11-26, CME books it to 11-27); both contracts are split the same way, so the comparison stays like for like | `test_shortened_session_…`, `test_holiday_halt_…` |
| repeated or reverse roll | the first closed crossover keeps the next contract even if its volume dips later; on the expiring contract's last trade date the next contract becomes the front one and is compared with the one after it, so no double switch | `test_no_switch_back_and_no_double_roll_across_expiry` |
| known weakness (not changed) | if Yahoo drops bars of the front contract only, on one session, a false crossover is possible. Observed gaps so far hit all contracts equally (Thanksgiving: the same 114 bars). A two-session confirmation rule would be a new, untested rule, so it was not added | — |

**Today (data time 2026-12-08 02:03 UTC = 09:03 Asia/Ho_Chi_Minh; raw `data/raw/live/presession/20261208_0213/`):**
front **MNQZ26 / MESZ26**, next **MNQH27 / MESH27**, no crossover. Last closed session 2026-12-07: MNQZ26 3,716,842 vs
MNQH27 13,719 (next/front 0.37%); MESZ26 1,664,492 vs MESH27 6,774 (0.41%). The next/front ratio rose only from 0.22% to
0.41% over 11-30 → 12-07, so the roll has not started in the data; no roll date is assumed from the 2026-12-18 expiry.

**Two dashboard defects found during the live run of 2026-12-08 02:09 UTC (21:09 New York), both reproduced by a
failing test before the fix (`tests/test_roll.py`):**
1. Yahoo appends the running daily bar stamped with its data time (e.g. 2026-12-07 21:00:03 New York for the CME
   session that opened at 18:00 and belongs to 12-08). Dated by New York calendar date, it passed as a *closed* 12-07
   bar between 18:00 and 24:00 New York, so PDH/PDL/ATR could use the running session. Fixed: Yahoo daily bars are
   dated by session (New York + 6 h, the existing `session_date` rule) in `_bar_dates`.
2. In the same response, MNQZ26's 2026-12-07 bar had a missing close (open/high/low equal to the running session).
   ATR turned INSUFFICIENT correctly, but PDH/PDL were still shown VALID from that bar. Fixed: PDH/PDL and PWH/PWL are
   INSUFFICIENT when a bar they use has a missing OHLC value. Four minutes later (02:13 UTC) Yahoo served a complete
   12-07 bar (26,923.25 / 27,120.00 / 26,374.75 / 26,490.75): Yahoo daily futures bars are unstable in the evening.

## L. ^NDX 2001–2005: Yahoo vs FRED vs the index owner

### L.1 Investigation (VERIFIED: Yahoo is right, FRED is wrong on 2001–2005)

Sources:
- **Yahoo ^NDX** (`data/processed/NDX_1d.parquet`, from `data/raw/yahoo/NDX_chart_2026-12-05.json`, SHA256
  `02fe47d822e3b8bd…` processed). Close = adjusted close on every row (max |adjclose/close − 1| = 0; no dividend or
  split events for an index). Raw daily stamps are 09:30 New York (open time); the processed file uses 16:00 New York;
  both are mapped to the New York date before comparing.
- **FRED NASDAQ100** (`data/raw/crosscheck/FRED_NASDAQ100_2026-12-07.csv`, `a9ba48ae2655ab5b…`). Definition read from
  https://fred.stlouisfed.org/series/NASDAQ100 on 2026-12-08 02:04:57 UTC (raw
  `FRED_NASDAQ100_series_page_20261208T020457Z.json`, `1c5ab0cdd2ae1752…`): "Index, Not Seasonally Adjusted; Daily,
  Close; The observations for the NASDAQ 100 Index represent the daily index value at market close"; source
  "Nasdaq, Inc.", release "Nasdaq Daily Index Data". FRED is therefore a redistributor of Nasdaq data, **not an
  independent source**.
- **Nasdaq Global Indexes (index owner)**: `https://indexes.nasdaqomx.com/Index/HistoryData` (POST id=NDX, EOD), one
  request per year 1999–2012, all HTTP 200, retrieved 2026-12-08 02:04:10 UTC (09:04 Asia/Ho_Chi_Minh), raw
  `data/raw/nasdaq/NDX_HistoryData_1999-2012_20261208T020410Z.json` (`96f844e532b6e0fb…`), 3,522 rows. The field `Value`
  is the end-of-day index value.
- **QQQ** (Yahoo, same provider as ^NDX → only corroborating, not independent): `data/raw/yahoo/QQQ_chart_2026-12-05.json`.

Trading dates 1999–2012: Yahoo and Nasdaq have the same dates except one Nasdaq row on 2012-10-29 (Hurricane Sandy:
US equity markets closed; Yahoo correctly has no bar). FRED has two non-trading dates (2001-01-01, 2019-04-19) and lacks
2002-01-29. No timezone shift: shifting FRED by ±1 or ±2 days matches at most 9 of 188 bad days.

Level differences per year (days with |difference| > 5 bp, and the largest, in bp):

| year | days | Yahoo vs Nasdaq > 5 bp | max | FRED vs Nasdaq > 5 bp | max |
|---|---|---|---|---|---|
| 1999 | 252 | 0 | 0.8 | 0 | 3.5 |
| 2000 | 252 | 1 | 25.0 | 0 | 0.0 |
| 2001 | 248 | 1 | 17.1 | 1 | 250.4 |
| 2002 | 251 | 0 | 4.7 | 0 | 1.9 |
| 2003 | 252 | 0 | 2.2 | **189** | 226.6 |
| 2004 | 252 | 0 | 0.0 | **185** | 148.8 |
| 2005 | 252 | 0 | 0.0 | **72** | 130.2 |
| 2006 | 251 | 1 | 9.1 | 0 | 0.0 |
| 2007–2012 | 1,510 | 0 | 0.3 | 0 | 0.0 |

Daily log returns 1999–2012 against Nasdaq: Yahoo differs by more than 1 bp on 20 days, by more than 50 bp on **0**
days (max 25.1 bp, 2000-12-15); FRED differs by more than 1 bp on 584 days and by more than 50 bp on **289** days (max
247 bp). The three Yahoo level differences > 5 bp are 2000-12-15 (−25 bp), 2001-07-02 (+17 bp; Yahoo shows a zero
return that day) and 2006-03-08 (+9 bp).

**Mechanism.** Of the 447 days in 2001–2005 where FRED differs from Nasdaq by more than 5 bp, FRED's value equals
Yahoo's **intraday high (219 days) or low (225 days)** within 5 bp; 3 days are other values. FRED's "close" on those
days is a daily extreme, not the close. Largest cases:

| date | Yahoo close | Nasdaq official | FRED | FRED − Nasdaq | FRED equals |
|---|---|---|---|---|---|
| 2001-09-26 | 1,143.48 | 1,143.48 | 1,172.11 | +2.50% | neither (other) |
| 2003-11-20 | 1,363.49 | 1,363.49 | 1,394.38 | +2.27% | Yahoo high |
| 2003-01-22 | 1,006.51 | 1,006.51 | 1,027.08 | +2.04% | Yahoo high |
| 2003-08-06 | 1,215.13 | 1,215.13 | 1,237.14 | +1.81% | Yahoo high |
| 2003-07-31 | 1,276.94 | 1,276.94 | 1,298.81 | +1.71% | Yahoo high |
| 2003-03-19 | 1,074.97 | 1,074.97 | 1,058.81 | −1.50% | Yahoo low |
| 2004-01-29 | 1,496.40 | 1,496.40 | 1,474.13 | −1.49% | Yahoo low |

Corroboration with QQQ (same provider, weaker evidence): on the 188 days with a > 50 bp level gap, Yahoo's return is
closer to QQQ's on 166; median |return − QQQ return| 18 bp (Yahoo) vs 87 bp (FRED).

**Conclusion:** the Yahoo ^NDX series used by article 15 and the dashboard matches the index owner's published
history; the dispute was a FRED data error. No data was deleted or changed. Formula: level diff = P_a/P_b − 1; return
diff = Δln P_a − Δln P_b; code in this report's session log and `research/article15/ndx_sensitivity.nasdaq_closes`.
Remaining caveat: Nasdaq's site states that index values are provided "AS IS"; there is no fourth source.

### L.2 Sensitivity of the NQ model choice (VERIFIED: the choice does not depend on this period)

Script `research/article15/ndx_sensitivity.py`, run 2026-12-08 02:08 → 02:21 UTC; outputs
`research/article15/output/sens_NQ_{A,B,C}_{validation,test,params}.csv`, `sens_NQ_summary.json`; trials
**T00226–T00243** (`a15_ndx_sensitivity`, 6 models × 3 scenarios). Same models, monthly expanding refits, QLIKE,
DM (Newey–West 5 lags), Holm and decision rule as E.0. Validation 2010-01-04 → 2025-12-02 (4,004 days) in all three;
test 2025-12-03 → 2026-12-02 (251 days, the opened holdout, used only for the declared sign check). Nothing was tuned.

| | A: Yahoo (article 15) | B: 1999–2005 removed | C: Nasdaq official 1999–2012 |
|---|---|---|---|
| returns / first | 7,021 / 1999-01-05 | 5,261 / 2006-01-04 | 7,021 / 1999-01-05 |
| train (λ for EWMA-opt) | 1999-02 → 2009 | 2006 → 2009 | 1999-02 → 2009 |
| λ chosen | 0.95 | 0.94 (= EWMA94; its DM test vs EWMA94 is undefined) | 0.95 |
| GJR refits / α, β, γ ranges | 300 / 0–0.036, 0.888–0.940, 0.080–0.164 | 216 / 0–0.008, 0.852–0.928, 0.128–0.240 (144 boundary hits, α = 0) | identical to A |
| validation QLIKE EWMA94 → GJR-N | 1.5942 → 1.5265 | 1.5942 → 1.5179 | 1.5942 → 1.5265 |
| GJR gain vs EWMA94 (Holm p) | 0.0676 (2.4e-6) | 0.0762 (1.1e-4) | 0.0676 (2.4e-6) |
| GJR gain vs RW30 (Holm p) | 0.1174 (2.5e-9) | 0.1260 (1.5e-7) | 0.1174 (2.5e-9) |
| MSE of variance ×1e8, EWMA94 → GJR | 25.07 → 23.34 | 25.07 → 22.75 | 25.07 → 23.34 |
| mean truth/forecast GJR | 0.949 | 0.978 | 0.949 |
| GJR exceed 2.576σ (Kupiec p) | 1.70% (5e-5) | 1.87% (7e-7) | 1.70% (5e-5) |
| ranking (validation gain vs RW30) | GJR-N, GARCH-t, GARCH-N, EWMA94, EWMA-opt | GJR-N, GARCH-N, GARCH-t, EWMA94, EWMA-opt | as A |
| test gain GJR vs EWMA94 | +0.043 | +0.034 | +0.043 |
| decision (declared rule) | **GJR-N** | **GJR-N** | **GJR-N** |

- A reproduces article 15 exactly (max difference 0 against `validation_NQ.csv`). C differs from A only in the 3 days
  listed in L.1 (largest change in any validation statistic 0.011 on a ×1e8 scale).
- B removes the training years entirely: GJR still wins, by more. The 2001–2005 data are therefore not what makes GJR
  win; FRED's wrong values were never in the model data.
- Risk that remains: B pushes α to its lower bound 0 in 144 of 216 refits (as ES did in article 15): with less history
  the symmetric ARCH term is not identified; the forecast then relies on γ (negative returns) alone. Grid search gives
  no standard errors.
- Tail calibration fails in every scenario (Kupiec p < 0.001 at 1%), see M.

## M. Extreme-tail risk (FAILED: every model under-predicts the extreme tail)

Script `research/article15/tail_risk.py` (descriptive, no trial row: nothing is chosen), output
`research/article15/output/tail_risk.json`, run 2026-12-08 02:09 UTC. Input: `forecasts_<asset>.csv` (forecast for day t
made with data before t). Validation periods only (BTC 2023-01-01 → 2025-12-02, 1,067 days; NQ/ES 2010-01-04 →
2025-12-02, 4,004; GOLD = GLD 2013-01-02 → 2025-12-02, 3,250). z = r_t / σ̂_t. For a calibrated normal forecast,
P(|z| > 2.576) = 1% and P(|z| > 3.291) = 0.1%. "Scale needed" = empirical quantile of |z| / normal quantile = the factor
σ̂ would need to be multiplied by to reach nominal coverage.

| asset | model | 1%: observed / nominal (Kupiec p) | 0.1%: observed / nominal (Kupiec p) | q99 \|z\| (scale) | q99.9 \|z\| (scale) | max \|z\| |
|---|---|---|---|---|---|---|
| BTC | **EWMA94 (page)** | 3.9× (<1e-3) | 10.3× (<1e-3) | 3.36 (1.31) | 5.72 (1.74) | 6.84 |
| | GJR-N | 1.7× (0.04) | 5.6× (0.001) | 2.73 (1.06) | 3.66 (1.11) | 4.44 |
| | HAR-RV | 1.6× (0.07) | 2.8× (0.13) | 2.71 (1.05) | 3.70 (1.12) | 4.08 |
| NQ | EWMA94 | 2.3× (<1e-3) | 8.2× (<1e-3) | 3.18 (1.24) | 5.51 (1.68) | 6.04 |
| | **GJR-N (page)** | 1.7× (<1e-3) | 5.2× (<1e-3) | 2.82 (1.10) | 4.69 (1.43) | 5.93 |
| ES | EWMA94 | 2.4× (<1e-3) | 10.0× (<1e-3) | 3.29 (1.28) | 5.57 (1.69) | 8.42 |
| | **GJR-N (page)** | 1.6× (<1e-3) | 5.7× (<1e-3) | 2.92 (1.14) | 5.05 (1.53) | 7.35 |
| GOLD (GLD) | **EWMA94 (page)** | 2.5× (<1e-3) | 8.6× (<1e-3) | 3.16 (1.23) | 5.56 (1.69) | 6.43 |
| | GARCH-t | 1.5× (0.004) | 6.8× (<1e-3) | 2.85 (1.10) | 4.62 (1.41) | 6.51 |
| | GJR-N | 1.6× (0.002) | 6.8× (<1e-3) | 2.82 (1.10) | 4.73 (1.44) | 6.51 |

Stress windows: the five non-overlapping 20-session windows with the highest realised variance (picked ex post from the
truth; no model sees this choice). Mean truth/forecast > 1 = forecast too low.

| asset | window | realised σ/day | EWMA94 truth/fc (1% hits) | GJR-N truth/fc (1% hits) | GJR QLIKE gain vs EWMA94 |
|---|---|---|---|---|---|
| NQ | 2020-03-02 → 03-27 | 5.9% | 3.01 (4) | 1.90 (0) | +0.69 |
| NQ | 2025-03-28 → 04-25 | 3.7% | 2.83 (3) | 1.86 (2) | +0.79 |
| NQ | 2011-08-02 → 08-29 | 3.1% | 2.83 (2) | 1.82 (2) | +0.63 |
| NQ | 2022-04-21 → 05-18 | 3.0% | 1.81 (0) | 1.44 (0) | +0.08 |
| NQ | 2020-03-30 → 04-27 | 2.7% | 0.39 (0) | 0.48 (0) | +0.16 |
| ES | 2020-03-02 → 03-27 | 6.1% | 3.35 (4) | 1.75 (1) | +1.00 |
| ES | 2011-08-02 → 08-29 | 3.1% | 3.38 (3) | 2.07 (2) | +0.92 |
| ES | 2025-03-28 → 04-25 | 3.1% | 3.18 (3) | 2.04 (2) | +0.93 |
| BTC | 2024-07-27 → 08-15 | 4.0% | 2.19 (3) | 1.67 (1) | +0.33 (HAR-RV +0.38) |
| BTC | 2025-02-24 → 03-15 | 4.0% | 2.02 (3) | 1.41 (2) | +0.34 (HAR-RV +0.37) |
| GOLD | 2013-04-02 → 04-29 | 2.6% | 4.91 (2) | 4.44 (2) | +0.41 |
| GOLD | 2020-02-28 → 03-26 | 2.4% | 3.34 (3) | 3.51 (5) | −0.07 |
| GOLD | 2025-10-03 → 10-30 | 2.2% | 2.75 (2) | 2.72 (2) | +0.02 |

Volatility-spike onset days (|r| > 3 × the RW30 σ known the day before): NQ 75 days, median |z| 3.19 (EWMA94) / 2.76
(GJR), 83% / 60% beyond 2.576σ; ES 91 days, 85% / 52%; BTC 26 days, 96% (EWMA94) / 46% (GJR) / 42% (HAR); GOLD 49
days, 94% (EWMA94) / 82% (GARCH-t, GJR).

Reading (what this does and does not show):
- **Every model fails the extreme tail.** At 0.1% the breach rate is 2.8× (BTC HAR-RV, the only non-significant case)
  to 10.3× nominal. At 1% only BTC HAR-RV is not rejected at 5%; it is not the page model.
- GJR-N is closer than EWMA94 in calm and stress periods for NQ/ES, but in the worst windows it still forecasts
  ≈ 1.8–2.1× too little variance (≈ 1.35–1.45× too little σ). **A better QLIKE or DM result does not make a model
  safe in the tail.**
- After a crash the models over-forecast (2020-03-30 → 04-27: truth/forecast 0.4–0.6): the error flips sign, so σ̂ is
  biased in both directions around regime changes.
- Gold: the models do no better than EWMA in the stress windows (2020-03: GJR worse). On GLD, GARCH-t and GJR-N give
  identical forecasts on 1,423 of 4,780 days: gold has no leverage effect (γ = 0 on the grid) and ν does not enter the
  variance recursion, so both fits land on the same (α, β) grid point. A quantisation effect, not a bug. Kupiec at the
  normal quantile is also strict for GARCH-t, whose own 1% quantile is wider than 2.576σ.
- On the page (`presession.TAIL_RATIO`, shown in every volatility block): "moves beyond 2.58 sigma happened Nx, beyond
  3.29 sigma Mx as often as a normal distribution implies (article 15). Sigma is not a maximum move or a risk limit."
  (BTC 3.9/10.3, GOLD 2.5/8.6 measured on GLD, NQ 1.7/5.2, ES 1.6/5.7.) No leverage, position size or stop rule was
  derived from these numbers, and none should be derived from σ̂ alone.

## N. Research vs dashboard GJR-GARCH (VERIFIED identical)

| item | article 15 (research) | dashboard before 2026-12-08 | dashboard now |
|---|---|---|---|
| estimator | `volatility.garch_family_forecast(asym=True, dist="normal")` | `fit_garch_family` once | **the same call as research** (`presession.gjr_path`) |
| data | Yahoo ^NDX/^GSPC daily from 1999-01 (`NDX_1d`, `SPX_1d`) | Yahoo `range=10y` | Yahoo daily from 1999-01, same URL as the research download (`qqq.YAHOO`) |
| fit time | first trading day of each month | every page run | first trading day of each month (the latest month's fit is recomputed each run from the same data, so it is identical) |
| training window | expanding, all returns before the refit day | last 10 years, including the latest return | expanding, all returns before the refit day |
| refit frequency | monthly | every run (≈ daily) | monthly |
| parameters used for day t | those of t's month, fitted on data before the month | one set fitted on all data incl. later days (in-sample for past points) | those of t's month (out-of-sample for every point of the percentile history) |
| horizon | one session ahead | one session ahead | one session ahead: the next NYSE session after the last closed bar (`NYSE_DAY`) |
| look-ahead | none | latest forecast: none; percentile history: in-sample | none |

Evidence:
- Processed data through 2026-12-02: dashboard σ̂² vs `forecasts_NQ.csv` / `forecasts_ES.csv` (GJR-N) on the 753 days
  2023-12-01 → 2026-12-02: max relative difference **2.2e-16** for both (machine precision).
- Live run 2026-12-08 02:13 UTC (09:13 Asia/Ho_Chi_Minh), raw `data/raw/live/presession/20261208_0213/`: the downloaded
  ^NDX/^GSPC history (7,025 rows, 1999-01-04 → 2026-12-07) equals `NDX_1d` / `SPX_1d` on all 7,024 common dates
  (max difference 0). Fit log `gjr_fits_NQ.json` / `gjr_fits_ES.json`, latest record:

  | market | fit computed (UTC) | refit day | training | n | α | β | γ | forecast for | σ̂ |
  |---|---|---|---|---|---|---|---|---|---|
  | NQ | 2026-12-08 02:13:08 | 2026-12-01 | 1999-01-05 → 2026-11-30 | 7,019 | 0.024 | 0.900 | 0.132 | 2026-12-08 | 2.47% |
  | ES | 2026-12-08 02:13:08 | 2026-12-01 | 1999-01-05 → 2026-11-30 | 7,019 | 0.000 | 0.888 | 0.192 | 2026-12-08 | 1.56% |

  The NQ parameters equal the last research refit (E.2: a=0.024 b=0.900 g=0.132). Each file holds all 37 monthly fits
  used by the 730-day percentile window, with fit time, training start/end, observation count, parameters and the
  model specification.
- Cost: ≈ 25 s per market per run (37 grid fits). Test `test_gjr_path_is_the_article15_estimator_and_ignores_future`
  (replaces the old single-fit test: the specification changed on purpose; old behaviour is described above).
- Statement allowed on the page: "GJR-GARCH(1,1) normal: the article 15 estimator". Its validation still covers
  2010–2025 only, and its tail calibration fails (M).

## O. Yahoo futures latency (NOT_VALIDATED: sample too small)

New probe `research/article15/candle_latency.py` (stdlib, ≈ 4 KB per poll, one 15m request per ticker per minute,
checkpoint `data/raw/live/latency/candles_state.json`, raw append-only JSONL). Tickers MNQZ26.CME, MESZ26.CME, ^NDX,
^GSPC. Each poll record: send and receive time (UTC), HTTP status, error, provider data time (`regularMarketTime`), data
age, `exchangeDataDelayedBy` (always absent), last two closed candles (to detect later revisions). Each newly closed
candle: candle open, expected close, first time seen closed, **delay bounds** = [previous poll − close, this poll −
close]; no bound is claimed after a gap or on the first poll. The old probe's "receive − regularMarketTime" is data
age, not candle delay, and is reported as such.

Window measured so far: 2026-12-08 01:57:59 → 02:21:02 UTC (08:57 → 09:21 Asia/Ho_Chi_Minh; Monday evening 20:57 →
21:21 New York = CME overnight/Asia session). Raw `data/raw/live/latency/candles_20261208_0157.jsonl` (SHA256 at
02:21 UTC `29931c08dd496fea…`, 310 lines; the file keeps growing while the probe runs).

| ticker | polls (HTTP 200) | data age median / p90 / max | closed candles with bounds | candle delay bounds |
|---|---|---|---|---|
| MNQZ26.CME | 24 | 9.99 / 9.99 / 10.00 min | 1 (close 02:00 UTC) | 9.0 – 10.0 min |
| MESZ26.CME | 24 | 9.99 / 10.01 / 10.01 min | 1 (close 02:00 UTC) | 9.0 – 10.0 min |
| ^NDX | 24 | 233.5 / 242.7 / 245.1 min | 0 (NYSE closed) | — |
| ^GSPC | 24 | 271.9 / 281.1 / 283.4 min | 0 (NYSE closed) | — |

- The ^NDX/^GSPC "age" is the time since their last update after the NYSE close: market closed, not a delay.
- Together with the first probe (2026-12-07 17:27 → 23:29 UTC, 48–49 polls per ticker, US cash session and evening:
  futures data age median 10.0 min, p90 10.0–10.9, max 11.6), the futures feed looks like a constant ≈ 10-minute
  delay. That matches CME's public "10-minute delayed data". Note: the CME site announces that "Effective December
  12, 2026, 10-minute delayed pricing will no longer be available to logged-out visitors on cmegroup.com"; whether this
  affects Yahoo is unknown. **Re-measure after 2026-12-12.**
- **Not yet observed (no number is given for them):** around the US cash open (14:30 UTC) with the new probe, a weekend
  (data from Friday 22:00 UTC → Sunday 23:00 UTC), the day after a CME holiday (first: Monday 2026-12-28), the
  shortened session of 2026-12-24 (close 12:15 CT = 18:15 UTC), and a roll week.
- Thresholds unchanged: WARNING > 15 min, STALE > 60 min (and last closed bar older than 45 min while open). With a
  10-minute constant delay, 15 min leaves 5 min for jitter; nothing measured argues for a change, and lowering them to
  quiet the page is not allowed. A provider delay (≈ 10 min, normal) is separated from stale data by the bar-age rule.
- To continue: `python -m research.article15.candle_latency --hours 24 --every 60` (resumes from the checkpoint and
  never invents a lower bound across a gap), then `python -m research.article15.candle_latency_report`.

## P. Trial metadata T00223–T00225

- The three rows are **kept as written** (append-only rule): their `params.method` holds the session subset ("all
  sessions", "Mondays (weekend + Monday)", "Tue-Fri"); the metrics in `other` are correct (verified in the first run).
- Fixed in `research/article15/log_trials.py`: gold-weekend params now have separate fields `methods` (A, B, C),
  `session_subset` and `dataset`, checked by `validate_gold_weekend_params` before a row is written.
- Tests `tests/test_trial_schema.py`: new layout round-trips through `log_trial`; the old layout is rejected; a
  wrong subset name is rejected; the historic rows T00223–T00225 are still present and unchanged.
- New rows this session: **T00226–T00243** (NQ sensitivity, L.2). Older rows were not touched (checked: the first 225
  data lines are byte-identical to the previous state, section R.3).

## Q. Counter-review (what could still be wrong in this follow-up)

| # | doubt | checked? | verdict |
|---|---|---|---|
| 1 | CME holiday hours copied wrong from the API | every closure in `CLOSURES` was generated from the raw response, and tests check one per kind (early close, halt, full day) | OK; data entry from one file, no second source except Yahoo bars for past dates |
| 2 | 2026-12-24 → 2027 hours change before the day | no: CME says hours are final ≈ 2 weeks before | **open**: PROVISIONAL, re-read ≈ 2026-12-14 |
| 3 | Saturday 05:00 "open" events in the CME response | not resolved | not modelled (fail-closed if bars appear) |
| 4 | Final settlement price method (opening quotation) | not read | NOT_VALIDATED; the dashboard does not use it |
| 5 | Volume crossover misfires if Yahoo drops one contract's bars | not guarded | documented risk (K.3), no new rule added |
| 6 | Session keys split holiday CME trade dates | yes, both contracts split equally | acceptable for a ratio, wrong for absolute session volume |
| 7 | Nasdaq official history could itself be the source of FRED's error | FRED values equal daily highs/lows; Nasdaq equals Yahoo closes and QQQ agrees | Yahoo kept; no fourth independent source |
| 8 | Sensitivity B changes the train period (λ chosen on 2006–2009) | yes, by design | stated in L.2; choice unchanged |
| 9 | Test-year numbers used to choose anything | no: reported only for the declared sign check (opened holdout, see `research/holdout_opening.md`) | OK |
| 10 | Tail table makes the page look validated | the page now says σ is not a maximum move; TAIL_RATIO is hard-coded from M | must be updated by hand if article 15 is re-run (noted in code) |
| 11 | Old GJR test replaced | yes, on purpose: the specification changed (N) | the new test checks equality with the research estimator and no look-ahead |
| 12 | Live fit takes ≈ 25 s per market | yes | acceptable for a pre-session page; no caching added |
| 13 | Latency numbers from 24 polls generalised | no | NOT_VALIDATED (O) |
| 14 | `trials.csv` older rows changed | rows T00001–T00097 are byte-identical to git HEAD; T00223–T00225 checked by `test_trial_schema`; rows were only appended (T00226–T00243). The header line has CRLF in the working copy and LF in HEAD (line-ending difference, not from this session's appends) | OK |

## R. Status of this follow-up

### R.1 Final status: PARTIAL

COMPLETE is not claimed because:
1. Yahoo futures latency is NOT_VALIDATED (only the CME overnight session measured with the new probe).
2. CME hours from 2026-12-24 on are PROVISIONAL until CME finalises them.
3. Every volatility model FAILS the extreme-tail calibration; this is a limit of the models, shown on the page, not fixed.
4. Final settlement method and the Saturday CME events are unread / unresolved.

### R.2 Tests

`pytest -q` on 2026-12-08 02:19 UTC (09:19 Asia/Ho_Chi_Minh): **268 passed**, 1 warning (third-party deprecation).
New: `tests/test_cme_calendar.py` (10), `tests/test_roll.py` (9), `tests/test_trial_schema.py` (4),
`tests/test_candle_latency.py` (4); `tests/test_checks.py`: one test replaced (N).

### R.3 Files changed or added in this follow-up

Code: `lab/data/cme_calendar.py` (new), `lab/live/checks.py`, `lab/live/presession.py`,
`research/article15/log_trials.py`, `research/article15/candle_latency.py` (new),
`research/article15/candle_latency_report.py` (new), `research/article15/ndx_sensitivity.py` (new),
`research/article15/tail_risk.py` (new).
Tests: the five test files above.
Records: `research/asset_data_model_review.md` (this file), `SPEC.md` (status line), `research/trials.csv` (appended
T00226–T00243), `research/article15/output/sens_NQ_*`, `tail_risk.json`.
Raw evidence (new files only, nothing overwritten): `data/raw/cme/*_20261208T01*.json`,
`data/raw/nasdaq/NDX_HistoryData_1999-2012_20261208T020410Z.json`,
`data/raw/crosscheck/FRED_NASDAQ100_series_page_20261208T020457Z.json`, `data/raw/live/latency/candles_*.jsonl`,
`data/raw/live/presession/20261208_0209/`, `20261208_0213/`, `20261208_0223/`; page snapshots `research/live/presession/2026-12-08_0909.html`, `_0923.html` (tail warning shown in all four volatility blocks),
`_0913.html`.
Not touched: strategy and entry logic, trading configuration, capital, leverage, raw files that existed before, git
history (no commit, reset, checkout, clean or stash).
