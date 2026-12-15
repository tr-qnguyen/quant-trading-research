# FINAL SYSTEM READINESS — 2026-12-09

This document is meant to be read by the owner and by another AI reviewer (for example ChatGPT) without reading the
code. All numbers come from files in this repo. Each section links to the detailed artifact.

The session ran on 2026-12-08 from about 17:40 to 18:15 UTC (2026-12-09 00:40–01:15 Vietnam time). Research only: no orders, no commit, no paid data, article 16 not
touched, no scheduled task.

## 1. Executive summary

| asset | status | one-line reason |
|---|---|---|
| **BTC** (Binance BTCUSDT USD-M perp) | **CONDITIONAL** | Data is research-ready and the volatility forecast is well calibrated in level. **No direction or entry rule has an edge.** Paper trading is acceptable only as a **process test**. Live latency is PROVISIONAL (37 of 100 candles). With about $200, the minimum order size forces about 2.6 % risk per trade at a 3σ stop. |
| **NQ** (MNQ futures) | **NO-GO** | Research used the ^NDX cash index, not futures. No free futures data is research-grade: Yahoo MNQ is reference-only, about 10 min late, with revisions and only 60 days of 15m bars. No strategy edge. |
| **ES** (MES futures) | **NO-GO** | Same as NQ (^GSPC cash index, MES reference-only). Also ^GSPC opens before 2006 equal the previous close (fills not realistic). |
| **GOLD** (Binance XAUUSDT perp) | **NO-GO** | 363 days of history. The volatility model was chosen on GLD, not XAUUSDT; XAUUSDT's own check covers only 226 sessions. Percentile hidden (< 250 forecasts). Latency never measured. Funding is every 4 h. No strategy tested. |

**The most important fact:**
- 304 trials over 14 articles. **No trading strategy has shown an edge after costs.**
- The only validated component is the **volatility forecast**. It measures risk; it does not predict direction.
- The momentum panel is **descriptive, not validated**, and is now labelled so on the dashboard.

## 2. Architecture

```
raw data (immutable, data/raw/)
  └─ lab/data/*           download + normalise → data/processed/*.parquet  (UTC, holdout filter in lab.data.store.load)
       └─ lab/signals/*   momentum (ROC), volatility (RW30, EWMA, GARCH family, HAR), structure, liquidity, FVG
            ├─ lab/backtest/*   engine.py (M15 setups), daily.py (daily weights), stops.py (daily + stop), futures_d1.py
            │     └─ lab/backtest/trials.py → research/trials.csv  (every run logged, 305 rows)
            └─ lab/live/presession.py  dashboard (WAIT only; never orders) + research/article15/verify_dashboard.py (independent recomputation)
research/articleN/  design.md (declared first) → run.py → report.md
research/article16/ H1-R preregistration (frozen, awaiting owner sign-off) + E4 forward paper collector
```

## 3. Data source matrix

Detail: `research/notes/data_source_matrix_20261209.md` and `research/notes/data_readiness_20261209.md`.

| asset | instrument in research | instrument on dashboard | source | history | daily / intraday rule |
|---|---|---|---|---|---|
| BTC | BTCUSDT USD-M perp, last price, real funding events | same | Binance Vision archive + public REST (`fapi`) | 2021-01 → (2020 reserved for article 16 E1b; 2019 REST) | UTC day 00:00–24:00; closed only when the day has ended; 15m open-time stamps |
| NQ | **^NDX cash index** (Yahoo) | momentum + σ: ^NDX; price, ATR, levels: **single MNQ contract** (Yahoo `MNQZ26.CME`; roll by volume crossover) | Yahoo chart API | ^NDX 1999 → (pre-1999 downloaded today for one test); MNQ: 6 months daily, 60 days 15m | NYSE session for the index; CME session 18:00–17:00 New York for futures |
| ES | **^GSPC cash index** | ^GSPC / single MES contract | Yahoo | ^GSPC 1999 → (1950–98 for one test) | same as NQ |
| GOLD | **GLD ETF** (model choice, article 15) | **XAUUSDT perp** (Binance, listed 2025-12-11) | Binance REST; Yahoo for GLD | XAUUSDT 363 days | UTC days; Saturday and Sunday folded into Monday's session for σ |

Key measurements:
- **BTC.** Daily bars equal the 15m aggregate on 1,797 / 1,797 days (OHLC). There are 5,391 funding events, all 8 h
  apart, with 0 missing, 0 duplicate and 0 NaN. Mark-price 1d disagrees with 15m on 6 days, so stops must use 15m mark
  bars.
- **NQ / ES futures (Yahoo `NQ=F` / `ES=F`).**
  - Not back-adjusted.
  - They roll on the expiry day, not on volume: 66 of 69 jumps; median jump 97 bp for NQ and 46 bp for ES.
  - Free 15m history is 60 days only.
  - There is no free independent CME price source.
- **GOLD.** XAUUSDT daily returns correlate with PAXG at 0.991, with GLD at 0.921 daily and 0.995 weekly (closing-time
  gap), and with GC=F at 0.836 (Yahoo roll flip-flops). Funding is every **4 h**, with one event missing
  (2026-06-24 04:00), left missing.
- **Latency (all PROVISIONAL, n < 100)** (`research/article15/output/latency_snapshot_20261208_1757_agent1.json`):

  | series | n | median | max |
  |---|---|---|---|
  | BTC 15m | 37 | 3.17 s | 8.17 s |
  | ^NDX / ^GSPC cash session | 13 each | ≈ 0.02 min | 1.02 min |
  | MNQ / MES | — | ≈ 10 min | 15 min |
  | XAUUSDT | not measured | — | — |

  P95 needs at least 100 candles; Binance reaches that around 2026-12-09 09:00 UTC, plus one weekend.

## 4. Data readiness and blockers

| asset / use | daily research | intraday research | dashboard | paper trading |
|---|---|---|---|---|
| BTC | READY | READY (15m last; mark from 15m) | READY, latency PROVISIONAL | conditional: the latency tail is not yet measured |
| NQ / ES cash index | READY | not usable (no stored intraday) | READY for momentum and σ | not tradable |
| MNQ / MES futures (Yahoo) | not usable | not usable | REFERENCE-ONLY | not usable |
| XAUUSDT | REFERENCE-ONLY | REFERENCE-ONLY | REFERENCE-ONLY | not usable |

Blockers, with the minimum condition to clear each:
1. **Latency tail:** ≥ 100 candles per series plus one weekend (12-12/13); ≥ 200 for P95.
2. **No free CME price truth:** paid CME data, or a free settlement source whose terms allow automated use. None is
   known.
3. **Futures intraday history:** record it ourselves from 2026-12 on, and treat the first 6–12 months as the only
   sample.
4. **Futures continuous series:** build it from single contracts with a declared volume roll and back-adjustment. Needs
   contract-level history.
5. **XAUUSDT:** ≥ 250 forecasts (late Dec 2026) for the percentile; one declared comparison on a UTC-day gold series
   (PAXG has 721 days); add XAUUSDT to the latency probe.
6. **Calendars:** NYSE holidays 2026–2027 only; CME table PROVISIONAL after 2026-12-22.

## 5. Formulas, with a worked example from real data

All examples use BTCUSDT daily closes up to the bar of 2026-12-03 (`data/processed/BTCUSDT_last_1d.parquet`, read
with `include_holdout=True` for illustration).

### 5.1 Momentum (`lab/live/presession.py: momentum_panel`, `lab/signals/momentum.py: roc`)

- ROC_n = C_t / C_{t−n} − 1
  - C_t: close of the last **closed** daily bar;
  - n: lookback in bars;
  - unit: fraction.
- Normalised momentum: m̃_n = ln(1 + ROC_n) / (σ̂_{t+1} · √k)
  - σ̂_{t+1}: the daily volatility forecast (§5.2);
  - k: number of variance observations in the window (= n for BTC; trading sessions for GOLD).
  - Unitless.
  - **This is not a probability z-score.**
- Arrow: UP if m̃ > 0.5, DOWN if m̃ < −0.5, FLAT otherwise. The 0.5 is a display choice, not validated.
- Example, 2026-12-03, close 52,825.0:

  | n | C_{t−n} (date) | ROC | m̃ |
  |---|---|---|---|
  | 130 | 65,375.1 (2026-07-26) | −19.2 % | −0.56 |
  | 65 | 83,624.5 (2026-09-29) | −36.8 % | −1.71 |
  | 14 | 61,959.3 (2026-11-19) | −14.7 % | −1.28 |
  | 2 | 59,668.0 (2026-12-01) | −11.5 % | −2.58 |

  with σ̂ = 3.34 %/day.

### 5.2 Volatility (`lab/signals/volatility.py`; per model, see `research/notes/volatility_summary_20261209.md` §A)

- **EWMA (BTC, GOLD on the page):** h_{t+1} = λ h_t + (1 − λ) r_t².
  - r_t = ln(C_t / C_{t−1});
  - λ = 0.94 (half-life ≈ 11 days);
  - seed = mean of the first 30 r²;
  - σ̂ = √h, in fraction per day;
  - annualised: σ̂ · √365 for crypto, √252 for indices.
  - Example: h_t = 4.271e−4 and r_t = ln(52,825 / 58,900.2) = −0.1089, so
    h_{t+1} = 0.94 × 4.271e−4 + 0.06 × 0.01185 = 1.113e−3.
    That gives σ̂ = 3.34 %/day (63.7 %/yr).
  - The forecast for t+1 uses data up to t only (tested).
- **GJR-GARCH(1,1) normal (NQ, ES on the page):**
  - h_{t+1} = ω + (α + γ · 1[r_t < 0]) r_t² + β h_t, with ω = (1 − α − β − γ/2) · v̄ (variance targeting).
  - Refit monthly on an expanding window from 1999.
  - Latest fit (NQ, 2026-12): α 0.022, β 0.899, γ 0.137.
- Others compared: RW30 (mean of the last 30 r²), GARCH(1,1), GJR-t, EGARCH-N and HAR-RV (BTC 15m realised variance).

### 5.3 H1-R sizing (article 16, not yet evaluated)

- w = min((0.40 / √365) / σ̂_daily, 1).
- Example: σ̂ = 3.34 % gives w = 0.02094 / 0.03336 = **0.628**. This matches the E4 paper ledger for 2026-12-04
  (0.627703), an independent cross-check.

### 5.4 Fixed-risk sizing (`lab/backtest/stops.py`, journal)

- qty = (risk % × equity) / stop distance; stop distance = 3 σ̂ × price (article 12).
- Example:
  - equity $200, risk 1 %, so risk = $2;
  - stop distance = 3 × 0.0334 × 52,825 = **$5,286 per BTC**;
  - qty = 0.00038 BTC.
- **Binance minimum is 0.001 BTC** (exchangeInfo, read 2026-12-08). The smallest possible trade therefore risks
  **$5.29 = 2.6 % of $200** at this stop. With this capital, 1 % risk per trade on BTC needs a stop within about
  1.2 σ̂.
- XAUUSDT minimum: 0.001 oz (≈ $4), so it is not binding.

### 5.5 Costs (`lab/backtest/daily.py`, `engine.py`)

- Fee 0.05 % taker plus slippage 0.01 % on each traded notional.
- Funding: each real event costs rate × position notional. It is paid by the position held at fundingTime: events
  before open + 1 min belong to the old position. The funding interval is read from the data, never hard-coded.
- Funding valuation error of weight × rate vs mark notional: ≤ 0.01 %/yr on BTC
  (`research/h1r/h1r_funding_precision_audit.md`).

## 6. Origin of the parameters

| parameter | value | origin | validated? |
|---|---|---|---|
| momentum lookbacks | 130 / 65 / 14 / 2 | midpoints of the owner's ranges (article 13 feasibility §5); fixed before testing | **no** (§7) |
| arrow threshold | 0.5 | display choice (RQ-B1) | no |
| EWMA λ | 0.94 | RiskMetrics standard; article 8 chose EWMA on BTC | yes for BTC (article 8), but weak against RW30 later |
| GJR (NQ, ES) | fitted monthly | article 15 comparison | **yes** |
| σ target | 40 %/yr | article 9 | for article 16 only (not run) |
| stop | 3 σ̂ | article 12 design | backtest only, no edge |
| fee / slippage | 0.05 % / 0.01 % | Binance taker fee; slippage estimate | slippage not measured live |
| volatility regime bands | 20th / 80th percentile of own 730 forecasts | dashboard design (C3) | descriptive |

## 7. Momentum validation (`research/momentum_lookback/report_20261209.md`)

- **Exploratory** (T00299–T00303; data already used):
  - BTC, ETH and SOL show no stable predictive lookback (BTC: largest |t| 2.2 among 44 cells).
  - Indices: 2–5 day momentum reverses over the next 5 days (negative in every period).
  - Long lookbacks are unstable (positive 1999–2015, negative 2016–2025).
- **Confirmatory** (T00304; SPX 1950–98 and NDX 1985–98, declared and hashed before download; Holm over 10 tests):
  - **None of 130 / 65 / 14 / 2 predicts 20-day returns in the continuation direction.**
  - NDX 130 d is significantly negative (Holm p 0.035). The independent review calls it an era effect of the 1985–98
    bull market, not a rule.
  - The short-term reversal is not confirmed (p 0.04–0.06 raw, Holm 0.38–0.44).
- **Pullback vs reversal** (m14 turns up while m130 < 0): a new low followed within 40 days in 50–58 % of events on all
  5 assets, about the base rate. **Not distinguished.**
- **Sideways** (|m̃65| < 0.5) does not predict smaller future moves.
- Status: **Descriptive, not validated.** Now shown on the dashboard. No parameter was changed.
- What it can say: how far price has moved, relative to volatility, over each window. What it cannot say: where price
  goes next.

## 8. Volatility model comparison (`research/notes/volatility_summary_20261209.md`)

| asset | page model | compared | evidence | validated on the page's instrument? |
|---|---|---|---|---|
| BTC | EWMA 0.94 | RW30, GARCH, GJR-N / t, EGARCH, HAR | **weak**: no challenger significant (Holm p 1); vs RW30 on realised variance p 0.20 | yes (BTCUSDT) |
| NQ | GJR-N | EWMA, GARCH, GJR-t, EGARCH | **strong**: beats EWMA (Holm p 3e−6), better in 14 of 16 years; EGARCH-N tied (p 0.78) | on ^NDX cash, **not MNQ** |
| ES | GJR-N | same | **strong**: Holm p 2e−4; EGARCH tied (p 0.81) | on ^GSPC cash, **not MES** |
| GOLD | EWMA 0.94 | chosen on GLD; descriptive XAUUSDT check today (T00305) | XAUUSDT, 226 sessions: EWMA beats RW30 (QLIKE p 0.017) | **short sample only** |

### "How accurate is the predicted volatility, how far can I trust it?"

Current forecasts (dashboard run 2026-12-08 18:00 UTC, last closed bar):

| asset | σ̂ next day | annualised | own percentile |
|---|---|---|---|
| BTC | 4.99 % | 95 % | 99.5 (extreme) |
| NQ | 2.47 % | 39 % | 95 |
| ES | 1.55 % | 25 % | 93 |
| GOLD | 1.77 % | 28.6 % | not shown (too few forecasts) |

Accuracy on the validation period:

| measure | BTC | NQ | ES | GOLD | meaning |
|---|---|---|---|---|---|
| mean r² / mean σ̂² | 0.92–1.03 (all assets) | | | | **the level is right on average** |
| days within ±1σ̂ (normal 68 %) | 75 % | 72 % | 73 % | 72 % | typical days are a bit calmer than σ̂ |
| days within ±1.96σ̂ (normal 95 %) | 92 % | 95 % | 95 % | 93 % | about right |
| days beyond 2.58σ̂ vs normal | 3.9× | 1.6× | 1.6× | ~2.6× | **big days come too often** |
| days beyond 3.29σ̂ vs normal | 5–12× (all assets) | | | | crashes are under-forecast; tail tests FAIL |
| top-20 % vs bottom-20 % forecast days, realised variance ratio | 2.3× | 8–11× | 8–11× | 3.8× | it does **rank** calm vs stormy days |
| Mincer–Zarnowitz slope (1 = ideal) | 0.52 | 0.86 | 0.85 | 0.64 | BTC EWMA over-reacts after shocks, and BTC is at an extreme now, so today's 4.99 % is likely a bit high |

**Plain answer:**
- Trust σ̂ for the **size of a normal day** and for "today is riskier than last month".
- Do **not** trust it as a worst case. On BTC, a move beyond 2.6σ̂ happens about 4 times as often as a normal
  distribution says, and 5–7σ̂ days occur.
- Never use σ̂ as a maximum-loss limit.

Four separate things:
- **Volatility forecast:** the size of moves. Validated for NQ / ES, weak for BTC.
- **Position sizing:** the forecast turned into quantity. Not validated as an improvement (article 16 not run).
- **Directional prediction:** none validated.
- **Risk limit:** a fixed rule the owner sets (risk %, maximum loss per day). It is not derived from σ̂.

## 9. Session levels (`lab/live/presession.py: levels`, verified by `research/article15/verify_dashboard.py`)

| level | definition | timezone / calendar | check |
|---|---|---|---|
| PDH / PDL | high / low of the last **closed** daily bar, which must be the expected previous session | BTC / GOLD: UTC day; NQ / ES: CME session (18:00–17:00 New York) of the active contract | missing session: INSUFFICIENT DATA |
| PWH / PWL | high / low of the Monday-start week before the current one; every session present, counted by **sessions** (fixed today); cross-checked against 15m bars (fixed today, WARNING if they disagree) | NYSE / CME calendars (`lab/data/us_calendar.py`, `cme_calendar.py`) | a holiday is not counted as missing |
| Asia H/L | last completed 20:00–00:00 New York window | New York time, DST-aware (fixed today for the DST start day) | every 15m slot must hold a finite bar |
| London H/L | last completed 02:00–05:00 New York window | same | same |
| H4 swings | last confirmed fractal swings | — | — |

Verification: the dashboard run 20261208_1800 was recomputed independently, and every compared value matches. Rows
without a match have a reason: NQ PWL withheld as WARNING, GOLD percentile withheld, GJR fit diagnostics.

## 10. Risk management

- The dashboard never gives an order. The status is always **WAIT**, and any trade is discretionary and must be logged
  in `research/journal/trade_journal.csv` **before** entry.
- Sizing: §5.4. Volatility units are per day (per session for GOLD); annualised only for display.
- Costs: §5.5. NQ / ES CFD financing and micro-futures commissions are estimates.
- Blocks marked INSUFFICIENT DATA, STALE DATA or INCOMPLETE CANDLE show no number. Missing data is never filled.
- **Not yet defined by the owner** (needed before paper trading): maximum loss per day and per week, maximum open
  trades, a stop-trading rule after N losses. SPEC §11 gives 0.25–3 % per trade and 1–2 trades a day per asset.

## 11. Backtest methodology and results (`research/notes/backtest_summary_20261209.md`)

| strategy | trials | data / periods | rules | edge NET? | evidence |
|---|---|---|---|---|---|
| ICT FVG grid (module 5) | T00005–64 | BTC 15m 2021–25 | `research/ICT_RULES.md` | **no** | mean NET R −0.32 to −0.02; Holm p 1 |
| ICT articles 1–4 | T00065–77 | BTC (+ETH / SOL) | design files | **no** | Holm p ≥ 0.65; pooled −0.005 R [−0.07, +0.05] |
| Article 9: momentum + volatility target | T00082–85 | BTC / ETH / SOL 2022–25 | daily weights | **no** | BTC Sharpe 0.43 NET vs 0.61 GROSS; buy & hold 0.55; p 0.37 / 0.53 |
| Article 12: momentum + 2 % risk stop | T00098–100, T00298 | NQ / ES 2000–25, BTC 2022–25 | stop 3σ̂ | **no** | NQ Sharpe 0.00, ES 0.07 NET (financing 33–38 % of equity); BTC 0.63, p 0.087 |
| Article 13: multi-horizon momentum (130 / 65 / 14 / 2) | T00101–178 | BTC, NQ, ES, holdout included | design §3–4 | **no** | Holm p 1 for all 12; ±20 % sensitivity null |
| Article 14: entry event study | T00149–197 | BTC 15m | price / volume proxies | **no, not even GROSS** | 4 h means −8 to +9 bp < 12 bp cost |

- Engine conventions:
  - fill at the next open after a closed signal bar;
  - stop before TP when both are touched in the same bar (≤ 0.85 % of trades ambiguous);
  - funding at real fundingTime (bugs B1 / B2 fixed 2026-12-08).
- Benchmarks: buy & hold, and constant exposure.
- Total 305 trials; no strategy reaches t ≈ 3.
- **Not tested:**
  - the owner's layer-2 setups (Absorption Rejection, Liquidity Breakout), which have no exact entry / exit rules
    (RQ-E1–E7 open) and L2 data only from 2026-12-07;
  - article 14 step 2;
  - article 13 layers 2 / 3 / 7;
  - H1-R (waiting for sign-off).
- No untouched holdout is left for BTC price ideas, except 2020 (reserved) and future data.

## 12. Models vs benchmarks (summary)

| component | benchmark | result |
|---|---|---|
| NQ / ES volatility GJR-N | EWMA 0.94 | better, strong evidence |
| BTC volatility EWMA | RW30, GARCH, HAR | no significant difference |
| Momentum lookbacks | unconditional mean | no predictive power out of sample |
| Every strategy | buy & hold / zero | none better after costs |

## 13. Bugs fixed in this session and today, with the tests that prove them

| bug | file | test | failing log |
|---|---|---|---|
| funding charged before the entry fill (B1) | `lab/backtest/engine.py` | `tests/test_backtest.py::test_funding_at_the_entry_bar_open_is_not_paid_by_a_position_not_yet_filled` | `research/logs/h1r_engine_tests_before_fix_20261208.txt` |
| all 3 funding events charged to the overnight position (B2) | `lab/backtest/stops.py`, `research/article12/run.py` | `tests/test_stops.py` (+5) | same |
| funding precision script double-counted day d−1 | `research/h1r/funding_precision.py` | `tests/test_funding_precision.py` | — |
| article 16 decision failed open on NaN; weights accepted a gap; forward-collector issues | `research/article16/*.py` | `tests/test_article16.py`, `tests/test_h1r_forward.py` | `research/logs/h1r_review_fixes_tests_before_20261208.txt` |
| dashboard crashed on the US DST start day | `lab/live/presession.py` | `test_levels_on_us_dst_start_day`, `test_previous_week_futures_across_dst_start` | `research/logs/presession_dst_week_before_fix_20261209.txt` |
| PWH / PWL counted bars, not sessions | same | `test_previous_week_missing_session_is_not_hidden_by_a_holiday_bar` | `research/logs/presession_pw_crosscheck_before_fix_20261209.txt` |
| PWH / PWL not cross-checked with 15m | same | `test_previous_week_daily_vs_15m_disagreement_is_flagged` | same |
| verifier crashed on the DST start day | `research/article15/verify_dashboard.py` | `tests/test_verify_dashboard.py::test_session_start_on_us_dst_start_day_does_not_raise` | `research/logs/verify_dashboard_dst_before_fix_20261209.txt` |
| **GOLD σ on weekend / Monday runs used an incomplete Monday session** (σ about 3 % low, wrong session) | `presession.sigma_path` + verifier | `tests/test_vol_review_20261209.py::test_gold_sigma_on_a_weekend_…`, `tests/test_verify_dashboard.py::test_gold_session_variance_drops_an_incomplete_monday_session` | `research/logs/gold_sigma_weekend_before_fix_20261209.txt` |
| momentum not labelled | `presession.py` (`MOMENTUM_LABEL`, `momentum_heading`) | `tests/test_presession.py::test_momentum_is_labelled_descriptive_not_validated` | `research/logs/momentum_label_before_fix_20261209.txt` |
| study sigma NaN (caught before any run) | `research/momentum_lookback/lib.py` | `test_sigma_next_uses_returns_up_to_t_only` | — |

Known and **not fixed** (strict xfail tests document them):
- **HAR-RV floor uses the full-sample mean** (`lab/signals/volatility.py:219`; `test_har_forecast_floor_uses_no_future_data`).
  - Effect: it never binds, so no result changes.
  - Not fixed because `volatility.py` is pinned by the article 16 freeze hash. It needs an owner decision.
- **Article 12 stop fills have no slippage** (`lab/backtest/stops.py:91–94`; `tests/test_backtest_review_20261209.py`).
  - Effect: about 0.003 R per trade.
  - Fixing it would change the article 12 results, which needs a new trial.

**Test status:** full suite **370 passed, 2 xfailed (the two above), 0 failed** (2026-12-08 ≈ 18:05 UTC).

## 14. Unresolved limits

- Latency tails (all assets); futures price truth (NQ / ES); XAUUSDT model validation and latency.
- Pre-1999 index data not cross-checked with an official source.
- Engine risks:
  - Sharpe and drawdown come from realised equity (ICT figures look smoother than they were);
  - TP fills on a touch;
  - the margin check ignores unrealised losses;
  - `daily.py` flags a liquidation but does not apply the loss;
  - `stops.py` and `futures_d1.py` have no margin model.
- ^GSPC opens before 2006 equal the previous close, which affects some ES fills in articles 12 and 13 (EV similar).
- BTC daily volatility at the 99.5th percentile now, the regime where EWMA is least accurate (slope 0.52).

## 15. Decisions and the owner's ten questions

1. **BTC ready for paper trading?** **CONDITIONAL.**
   - The data and volatility forecast are adequate.
   - Paper trading as a process test is allowed (journal before entry, measure slippage and latency, follow written
     rules).
   - It is **not** a test of a proven edge.
   - Conditions: latency ≥ 100 candles plus a weekend; written setup rules; daily / weekly loss limits; the minimum
     order size problem in §5.4.
2. **NQ?** **NO-GO** for futures paper trading. Futures data is reference-only; the cash index gives context only.
   (Article 13 also found that about $200 cannot place a valid MNQ stop.)
3. **ES?** **NO-GO**, same reasons.
4. **GOLD?** **NO-GO.** Too little history, the model was not validated on XAUUSDT, there is no percentile, and
   latency was never measured.
5. **Is the data reliable for the timeframe used?**
   - BTC: yes, daily and 15m.
   - NQ / ES: daily cash index yes; futures intraday no.
   - GOLD: reference only.
6. **Models with good evidence:** GJR-N volatility for NQ / ES (on the cash index). BTC EWMA level calibration
   (adequate, not better than simple alternatives).
7. **Descriptive only:** momentum (all four horizons), bias A / B, the arrows, the volatility regime bands, the session
   levels (they are facts, not predictions).
8. **Backtested with an edge after costs:** **none.**
9. **Not yet tested:** the owner's layer-2 setups, H1-R, article 13 layers 2 / 3 / 7, and any intraday NQ / ES rule.
10. **What the owner must do before paper trading:**
    1. Write the exact entry / SL / TP / no-trade rules for the setup to paper-trade, and keep them fixed for the
       whole paper period.
    2. Set daily and weekly loss limits and a maximum number of trades.
    3. Decide the risk per trade **given the BTC minimum order size** (about 2.6 % at a 3σ stop with $200), or use a
       tighter structural stop, or paper-trade with a notional account.
    4. Wait for the latency report at ≥ 100 candles (after about 2026-12-09 09:00 UTC) and after the weekend.
    5. Optionally, sign article 16 (`research/article16/SIGNOFF.md`) so the H1-R sizing test can run once.
    6. Decide on the two open defects (HAR floor vs the freeze hash; article 12 stop slippage).
    7. Expect about 100 trades before any conclusion. 2–3 months of paper trading tests the process, not the edge.

## Files created or changed in this session (paths from the repo root)

- **Created**
  - this file;
  - `research/notes/data_source_matrix_20261209.md`;
  - `research/notes/volatility_summary_20261209.md`;
  - `research/notes/backtest_summary_20261209.md`;
  - `research/vol_review_20261209/accuracy.py` and `research/vol_review_20261209/output/accuracy_20261209.json`
    (trial T00305);
  - `tests/test_vol_review_20261209.py`, `tests/test_backtest_review_20261209.py`, `tests/test_verify_dashboard.py`
    (+1 test);
  - `research/article15/output/latency_snapshot_20261208_1757_agent1.json`;
  - raw files under `data/raw/yahoo/agent1_20261209/` and `data/raw/binance_api/agent1_20261209/`.
- **Changed**
  - `lab/live/presession.py` (GOLD session σ, momentum label);
  - `research/article15/verify_dashboard.py` (GOLD session σ);
  - `tests/test_presession.py` (+1).
- **Earlier on 2026-12-08 / 09**
  - `research/notes/research_status_20261209.md`;
  - `research/momentum_lookback/*`;
  - `research/notes/data_readiness_20261209.md`;
  - `research/article16_preregistration.md` (frozen);
  - `research/h1r_*.md`.
