# Foundation audit — data, momentum, volatility, workspace (2026-12-09)

Supersedes the readiness conclusions of `research/notes/FINAL_SYSTEM_READINESS_20261209.md`. Scope: BTC, NQ, ES, GOLD only.
Research only: no orders, no account connection, no commit, no strategy backtest, no old backtest touched, article 16
untouched (all six frozen hashes re-checked and unchanged). Data window: up to the holdout cutoff 2025-12-02 for every
instrument that has history before it; XAUUSDT exists only after it (2025-12-11 →), so all its numbers come from the
already-opened period and are labelled so.

Detailed files (all under `research/foundation/`):
- `series.py`: one daily loader per instrument.
- `data_audit_{BTC,NQ,ES,GOLD}.md` and `data_readiness_summary.md`.
- `momentum/`: `design.md` → `run.py` → `report.md`.
- `volatility/`: `design.md` → `run.py` → `report.md`.

Trials logged today: T00306–T00310 (momentum, including one EXPLORATORY run) and T00311–T00314 (volatility). Total in
`research/trials.csv`: 314.

## 1. Asset readiness

Status per use. Columns: (a) daily analysis, (b) intraday signals, (c) entries, (d) stops/execution, (e) order book
(L2) for tier 2.

| asset | source | instrument identity | coverage (pre-cutoff / post-cutoff) | (a) | (b) | (c) | (d) | (e) | overall | precise reason |
|---|---|---|---|---|---|---|---|---|---|---|
| **BTC** | Binance archive (SHA256 CHECKSUM) + REST | BTCUSDT USD-M perp = the traded contract | 1d 1,797 / 366; 15m 172,512 / 35,136; funding 5,391 / 1,098; L2 15 hour-files | PASS | PASS | PASS | PARTIAL | BLOCKED | **PARTIAL** | Prices clean: 0 gaps except 1 mark 15m bar (2023-11-10 03:45); 1d = 15m on all 2,163 days. Blocked: L2 has 15 hours against the ≥ 3 months needed. Latency has 50 of the 100 candles needed. |
| **NQ** | Yahoo only | traded: MNQ single CME contract. Research so far: ^NDX **cash index**. NQ=F: continuous, not back-adjusted | ^NDX 6,771 / 253 days; NQ=F 1d 6,409 / 255; 15m and 5m: last 60 days only | PASS (^NDX signal); PARTIAL (futures daily) | BLOCKED | BLOCKED | BLOCKED | BLOCKED | **BLOCKED** | No free intraday futures history beyond 60 days; expired contracts return HTTP 404. MNQ daily ≠ 15m close in 24 of 30 sessions. No independent CME source. NQ=F daily: 24 invalid OHLC rows and 43 NaN closes. |
| **ES** | Yahoo only | traded: MES single contract. Research: ^GSPC cash. ES=F continuous | ^GSPC 6,771 / 253; ES=F 1d 6,409 / 255; 15m/5m 60 days | PASS (^GSPC signal; single source before 2016-12); PARTIAL (futures daily) | BLOCKED | BLOCKED | BLOCKED | BLOCKED | **BLOCKED** | Same as NQ. ES=F has 10 invalid OHLC rows. |
| **GOLD** | Binance archive + REST | traded: XAUUSDT perp, marked to a composite index, 24/7. GLD, GC=F and spot are **different instruments** | XAUUSDT 1d 0 / 362; 5m 0 / 102,143; GLD 5,293 / 255; GC=F 6,422 / 255 | PARTIAL | PARTIAL | PARTIAL | PARTIAL | BLOCKED | **PARTIAL** | Data is clean (0 price gaps; archive = REST = 15m aggregate; daily return correlation with PAXG 0.991). But there is only one year, all of it after the cutoff. Mark 15m is missing the whole of 2026-06-29; 1 funding event is missing; latency never measured; no L2. |

**0 of 4 assets PASS overall.** The target of 3 of 4 is not met. It cannot be met honestly with free data available
today:
- BTC is closest: needs about 3 months of self-recorded L2 and a full latency sample.
- GOLD needs time (≥ 500 sessions to validate even volatility), a latency probe and an aggTrades audit.
- NQ and ES need a CME source with intraday history. Every such source found needs an account or a payment card.

## 2. Momentum evidence (horizons 130 / 65 / 14 / 2)

Formulas:
- ROC_n,t = sum of valid log returns from t−n+1 to t, with ≥ 90 % of them valid.
- z = ROC / (σ_EWMA,t · √n), where σ uses returns ≤ t only.
- The signal uses the close of t; the outcome starts after t.
- Outcomes: 1, 5 and 20 days ahead.
- Predictive measure: Spearman IC with block-bootstrap CI.
- Split: first 60 % discovery, last 40 % validation; nothing is tuned.
- Benchmarks: always-long, and long/short and long/flat rules NET of costs.
- Holm correction over 36 tests on the traded instruments.

The look-ahead check passes in tests.

| asset (series) | sample | 130 | 65 | 14 | 2 | OOS evidence | conclusion |
|---|---|---|---|---|---|---|---|
| BTC (BTCUSDT perp) | 2021-01-02 → 2025-12-03; validation n ≈ 700–717 | IC −0.20…−0.02 | +0.01…+0.05 | −0.01…+0.08 | −0.06…−0.01 | all Holm p = 1.0; L/S NET Sharpe −0.43 / +0.45 / −0.34 / −0.29 vs always-long +0.63 | **descriptive only** |
| NQ (NQ=F futures) | 2000-09-18 → 2025-12-02; validation n ≈ 2,300–2,500 | ≤ 0 | ≤ 0 | −0.069 at h = 1, Holm p 0.036 = **reversal**; discovery IC −0.001 (not replicated) | ≤ 0 | no positive cell | **descriptive only** |
| ES (ES=F futures) | same | ≤ 0 | ≤ 0 | −0.062 at h = 1, Holm p 0.105 | ≤ 0 | no positive cell | **descriptive only** |
| GOLD (XAUUSDT perp) | 362 rows, all after the cutoff | 1 independent window | 2 | — | — | block-bootstrap p invalid at this size | **NOT VALIDATED** |

Caveats:
- BTC and NQ/ES are **not fresh data**: they were explored in T00299–T00304, and the futures correlate about 0.99
  with the cash indices.
- Long-horizon ICs carry a built-in negative bias (found after the main run, EXPLORATORY), because the momentum window
  shares returns with earlier outcomes. Do not read them as reversal.
- On NQ/ES, long/flat beats always-long in validation by sitting out drawdowns. That was not a declared test.

Answer: **momentum is a calculation and display, not a validated directional signal, on all four assets.** The
dashboard arrows (`presession.momentum_panel`) carry the same sign as ROC, so this applies to them. On top of that,
for NQ/ES the dashboard computes them on the cash index, not on futures.

## 3. Volatility models

Daily, out of sample. The realised proxy is the squared daily return; for BTC, a 15m realised variance is used as a
check. The benchmark is RW30.

| asset | model (dashboard) | OOS window, n | QLIKE gain vs RW30, Holm p | mean z² [95 % CI] | > 2.576σ (nominal 1 %) | instrument match | status |
|---|---|---|---|---|---|---|---|
| BTC | EWMA 0.94 | 2022-01 → 2025-12-02, 1,432 | +0.076, 0.003 | 1.156 [1.00, 1.32] | 3.8 % | yes | **PARTIAL**: σ too low (mean z² above the declared 1.10; 1.35 in calm regimes) |
| NQ | GJR-N | 2010 → 2025-12-02, 3,875 | +0.129, 4e-8 | 0.969 [0.91, 1.04] | 1.9 % | chosen on ^NDX; retested on NQ=F futures returns | **VALIDATED for daily risk only**: same period as the model choice, so not independent; intraday σ not validated |
| ES | GJR-N | same, 3,875 | +0.186, 1e-7 | 0.988 [0.92, 1.07] | 1.9 % | chosen on ^GSPC; retested on ES=F | **VALIDATED for daily risk only**: same limits as NQ |
| GOLD | EWMA 0.94 | 227 sessions after the cutoff | +0.054, 0.020 | 1.14 [0.76, 1.45] | 2.6 % [1.2, 5.6] | chosen on GLD; GLD and GC=F do not transfer | **NOT VALIDATED** (n < 500) |

Tail limits:
- Every model under-states extreme moves: 2.576σ is exceeded on 1.7–3.8 % of days, not 1 %.
- Every model under-reacts to regime: too low after calm periods, too high after turbulent ones.
- σ is a risk estimate, not a maximum loss.

## 4. Data and calculation defects

| # | file / function | affected data | severity | evidence / status |
|---|---|---|---|---|
| S1 (D2) | `research/foundation/series.py roll_flags` | NQ_FUT, ES_FUT returns | high | When the expiry fell on a holiday (Good Friday 2008-03-21), no roll was flagged, and jumps of about 2 % stayed in the returns. **Fixed** with a test first (`test_roll_flags_holiday_expiry_moves_to_previous_session`). Today's momentum (T00307/8) and volatility (T00312/3) runs used the **pre-fix** loader: the 2008 jumps fall in momentum discovery and in the volatility in-sample fit. Not re-run. |
| S2 (D1) | `series.futures_daily`, `gold_etf` (`cut=False`) | last row | medium | Returned a bar still open at download time. **Fixed** with a test first. |
| S3 (D4) | `series.LOADERS["GOLD_PERP"]` | XAUUSDT | medium | Data after the cutoff came back even with `cut=True`. Now marked `attrs["after_holdout_cutoff"]` (tested); the data itself cannot be avoided. |
| S4 | `series.cash_index` | ^NDX/^GSPC | low | Ignored `cut`. **Fixed.** |
| S5 | `series.futures_daily` | NQ=F 2000–2001 | medium | Bad early Yahoo prices are not flagged: close 2530.0 repeats on 2000-11-29/30; 2000-12-11 is +8.5 % vs +2.6 % on cash; 119 days differ from cash by > 1 % (ES: 32). These enter the expanding GJR fits. ES=F 2008-03-25 return is exactly 0.0. **Open:** needs an owner rule (no prices are substituted without approval). |
| S6 | `series.xauusdt_perp`, `_closed_at_download` | last bar | low | The fetch time is taken from the file mtime. Documented `shortcut:`. Open. |
| S7 | `series.futures_daily("GC=F")` | GOLD_FUT | medium | Roll not modelled; 43 days with GC=F − GLD > 200 bp. Open (documented in `INSTRUMENTS`). |
| S8 | `lab/backtest/trials.py log_trial` | trials.csv | low | The ID is row count + 1 with no lock, so parallel writers could collide. None did today (T00306–T00314 unique). Open. |
| S9 | `lab/live/presession.py momentum_panel` | NQ/ES arrows | medium (identity) | Computed on the ^NDX/^GSPC cash index, not futures. Horizons count rows: calendar days for BTC/XAUUSDT, sessions for NQ/ES (RQ-B3 open). Labelled; not changed. |
| S10 | data: Yahoo NQ=F / ES=F / GC=F daily | 1d | medium | Invalid OHLC: 24 / 10 / 441 rows; NaN closes: 43 / 43 / 83; off-tick expiry closes. |
| S11 | data: Yahoo futures intraday | 1h / 5m / 15m | high for intraday | 6-hour holes on expiry days; the 00:00 New York 5m bar is missing almost daily; Thanksgiving 2026 conflicts with `cme_calendar.py`. |
| S12 | data: Binance XAUUSDT mark 15m archive | 2026-06-29 | medium for mark stops | 96 bars missing (the whole day). Not filled. |
| S13 | data: `BTCUSDT_flow_5m` | 2023-11-10 16:30 and 4 other bars | low | 5m bars disagree with 15m. |
| S14 | data: `BTCUSDT_funding.interval_hours` | last 9 events | low | NaN; spacing is still 8 h. |
| S15 | operations | latency probes, L2 recorder | medium | All stopped since about 2026-12-08 21:02 UTC. Not restarted (needs the owner's machine on). |

Tests: the new tests in `tests/test_foundation_series.py`, `test_foundation_data_audit.py`,
`test_foundation_momentum.py` and `test_foundation_volatility.py` pass. Full suite after all changes: **397 passed, 2 xfailed** (the 2 strict xfails are the known HAR floor and article 12 stop-slippage defects). Passing tests do not make the inputs correct.

## 5. Workspace cleanup

See `research/INDEX.md`.

Moved to `research/legacy/` (54 files, original names kept, nothing deleted):
- `ict/`: articles 2–4, `run_backtest.py`, `ict_setups`, `setup_charts`, `validate.py` + `module5_report.md`, `ICT_RULES.md`.
- `orderflow/`: articles 5–6.
- `early_exploration/`: module 2.
- `eth_sol/`: ETH/SOL data-quality reports and momentum outputs.
- `results_dashboard/`: the old BTC/ETH/SOL results dashboard.

Other changes:
- `lab/data/flow.py` builds BTC only.
- Kept in place because other code imports them: article 1 (`fmt`), articles 8–9 (article 9 is used by the article 16
  checks), and the shared `lab/signals/*` modules.
- ETH/SOL processed data stays in `data/processed/` (data is never deleted).
- The active dashboard (`presession.py`) already covers only BTC, NQ, ES and GOLD.
- `trials.csv` and `trades/` are untouched.
- Article 16 / H1-R is kept separate: it is a volatility risk-management test, **not** evidence for a directional
  strategy.

## 6. Unresolved risks

1. **Old backtests (articles 1–14, T00001–T00305) may be unreliable** until their data, timestamps and shared code are
   audited against this foundation. They were not inspected, rerun or reinterpreted in this task. They are neither
   confirmed nor disproven.
2. Momentum and volatility results for NQ/ES used the loader before the S1 fix and include the unflagged early bad
   prices (S5).
3. Yahoo is the only source for NQ/ES/GC futures. Whether its daily close is the settlement price is unknown.
4. Every XAUUSDT number comes from the already-opened holdout period. GOLD has no clean out-of-sample period.
5. The volatility tails are under-stated on every asset. Stops sized at k·σ will be hit more often than a normal
   distribution implies.
6. Monitoring processes are down, so the latency evidence is not growing.

## 7. Next actions (ranked by what blocks trustworthy research)

1. **Owner decision on the NQ/ES data path.** Without intraday CME data, tiers 2–3 for NQ/ES cannot be researched.
   The options are: keep NQ/ES at daily tier 1 only, or approve a paid source (not possible without a card).
2. **Restart the L2 recorder and the latency probes** (BTC, and add XAUUSDT). L2 needs about 3 months before tier 2
   tests on limit orders.
3. **Owner rule for the bad early NQ=F/ES=F rows (S5).** Then re-run the NQ/ES momentum and volatility once with the
   fixed loader. Each run logs new trials.
4. **Recalibrate or reject EWMA 0.94 for BTC stop buffers** (σ too low). This is a new declared test, not tuning
   against today's result.
5. **Audit the old backtests' inputs** (separate task) before citing any of them.
6. GOLD: wait for ≥ 500 sessions; add a latency probe and an aggTrades audit.

## 8. Direct answers

- **How many of the four assets genuinely pass?** **None (0 of 4).** BTC and GOLD are PARTIAL; NQ and ES are BLOCKED.
- **Which assets can currently support daily research?** BTC (BTCUSDT perp, PASS). NQ/ES only on the cash index
  (^NDX/^GSPC, PASS as a signal source), plus NQ=F/ES=F futures daily as PARTIAL. GOLD is PARTIAL (one year of
  XAUUSDT).
- **Which can support the intended intraday/futures use?** BTC for OHLCV and order-flow bars, but not for
  limit-order / L2 work. NQ, ES and GOLD cannot.
- **Is momentum validated per asset?** No. It is only a calculation and display on all four assets. The one
  significant result (NQ 14 → 1 day) points the wrong way and does not replicate.
- **Are the volatility models sufficiently validated?**
  - NQ/ES GJR-N: yes for daily risk sizing on futures returns, with known tail and regime limits, and not
    independently confirmed.
  - BTC EWMA 0.94: partial, because σ is too low.
  - GOLD: not validated.
  - None is validated for intraday stops.
- **What prevents a trustworthy backtest of the current strategy?**
  - No validated directional signal (tier 1).
  - No order-book history for tier 2 (BTC has 15 hours).
  - No intraday futures data for NQ/ES.
  - Not enough XAUUSDT history.
  - Under-stated tails in the stop-buffer model.
  - Unaudited old backtest infrastructure.
