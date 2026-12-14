# Readiness matrix — purpose × level (2026-12-09)

Replaces the single overall PASS / PARTIAL / BLOCKED label of `REPORT.md` §1. This change follows the owner's
decision of 2026-12-09. The data thresholds are **unchanged**: they come from `NQ_ES_DATA_OPTIONS.md` §3, with an
erratum in `MOMENTUM_VOLATILITY_CLOSEOUT.md` §5.

## Levels

- **L1** indicator calculation;
- **L2** exploratory research;
- **L3** predictive validation;
- **L4** credible out-of-sample strategy backtest;
- **L5** execution simulation.

## Cell values

- **READY:** done and tested at that level.
- **VALIDATED / NOT VALIDATED / INCONCLUSIVE / BLOCKED** (L3 only):
  - **VALIDATED:** passed the rule declared before the run, on the intended instrument.
  - **NOT VALIDATED:** tested, and the rule was not met.
  - **INCONCLUSIVE:** tested, but power is too low to decide; written as "NOT VALIDATED, underpowered" when the declared rule says NOT VALIDATED (closeout §1).
  - **BLOCKED:** cannot be tested with the data available.
- **NOT READY:** the data exists, but the work has not been done or is not defensible yet.
- **BLOCKED** (any level): the data needed does not exist in the project.

Every L3 result below uses a **reused** validation segment, so none of it is fresh out-of-sample data:
- BTC, ^NDX and ^GSPC were explored in T00299–T00310.
- The NQ=F/ES=F futures correlate about 0.99 with those cash indices.
- 2025-12-03 → 2026-12-02 is an **opened (contaminated) holdout**.
- Clean out-of-sample data starts only with forward collection from 2026-12-09 on.

## Momentum (ROC / z, horizons 130 / 65 / 14 / 2, daily)

| asset (intended instrument) | L1 calc | L2 explore | L3 predictive | L4 backtest | L5 execution |
|---|---|---|---|---|---|
| BTC (BTCUSDT perp) | READY | READY | **NOT VALIDATED, underpowered** (T00319; cannot exclude IC < 0.10 at h = 1) | NOT READY: no validated signal | NOT READY |
| NQ (NQ=F futures; ^NDX reference) | READY | READY | **NOT VALIDATED** (T00320); the one Holm-significant cell is a reversal | NOT READY | BLOCKED: no settlement/contract data, single source |
| ES (ES=F; ^GSPC reference) | READY | READY | **NOT VALIDATED** (T00321) | NOT READY | BLOCKED: as NQ |
| GOLD (XAUUSDT perp) | READY (flagged: all rows are opened-holdout data) | READY (description only) | **BLOCKED** (T00322): 362 rows, about 143 for validation, all in the opened holdout | BLOCKED | BLOCKED |

## Volatility (daily σ forecast for sizing and stop buffers)

| asset (model) | L1 calc | L2 explore | L3 predictive | L4 backtest | L5 execution |
|---|---|---|---|---|---|
| BTC (EWMA 0.94) | READY | READY | **NOT VALIDATED** (T00315): beats RW30, but σ is too low (mean z² 1.156 > 1.10; 1 % VaR breached on 2.37 % of days) | NOT READY | NOT READY (intraday σ not validated) |
| NQ (GJR-N on NQ=F) | READY | READY | **VALIDATED for daily σ** (T00316), on a reused segment; tails under-stated (1 % VaR breached on 2.19 % of days, ES ratio 1.14) | NOT READY: the same segment chose the model; independent data arrives only with forward collection | BLOCKED |
| ES (GJR-N on ES=F) | READY | READY | **VALIDATED for daily σ** (T00317), same caveats (1 % VaR breached on 2.06 % of days, ES ratio 1.22) | NOT READY | BLOCKED |
| GOLD (EWMA 0.94, session clock, XAUUSDT) | READY (flagged) | READY | **BLOCKED** (T00318): 227 sessions < 500, all in the opened holdout | BLOCKED | BLOCKED |

"VALIDATED for daily σ" means the forecast is significantly better than RW30 and its level is calibrated on average.
It does **not** mean the tails are calibrated. For tail decisions, use the empirical tail ratios in the closeout
(§4.2), not a Normal multiple of σ.

## Other purposes (unchanged from `NQ_ES_DATA_OPTIONS.md`, not worked on in this task)

| purpose | BTC | NQ / ES | GOLD |
|---|---|---|---|
| Hourly momentum / volatility | L1–L2 ready (4.9 years of 15m data) | L1–L2 on Yahoo 1h (≈ 1.4 years pre-cutoff; contract flips in roll weeks); L3 NOT READY | L1–L2 (1 year) |
| OHLCV liquidity / sweep events | L2 ready; L3 needs ≈ 6–11 years of events, and BTC has 4.9 | L2 on Yahoo 1h; L3 possible only on the Dukascopy cash-index proxy **if its full history is downloaded and audited** (5 months audited so far) | L2 |
| Intraday entries | L2 | BLOCKED beyond 60 days of 5m/15m (forward collector built) | L2 |
| Order-book (L2 data) signals | L1 for 9 h of recorded data; NOT READY | BLOCKED (paid CME data) | BLOCKED |
| Proxy: Dukascopy Nasdaq-100 / S&P 500 cash-index CFD | — | L1 decoder and loader READY; hourly history partially downloaded (HTTP 429); **cash-index proxy only, never futures** | — |

---

## Scope update and L1/L2/L3 closeout (2026-12-09, later the same day)

**Scope:**
- Active scope is **BTC, NQ, ES only**.
- GOLD is removed from active scope. Its data, reports and trials (T00318, T00322) are kept unchanged, as a
  historical record.
- Order Flow, Heatmap and Liquidity are analysed manually by the owner and are not automated.

**Mission levels:** these levels are separate from L1–L5 above.
- **L1 Calculation Ready** = column L1 above.
- **L2 Research Validated** = column L3 above.
- **L3 Trading Support:** the module may feed a trading decision. This needs:
  - L2 passed;
  - realistic costs;
  - tail and drawdown checked (Monte Carlo);
  - the instrument actually traded.

| module | asset | L1 Calculation Ready | L2 Research Validated | L3 Trading Support |
|---|---|---|---|---|
| Momentum | BTC | READY | NOT_VALIDATED, underpowered (T00319) | NOT_VALIDATED: MC T00323, no variant significant (Holm p = 1.00), P(loss) 0.30–0.75 under ×2 cost |
| Momentum | NQ | READY | NOT_VALIDATED (T00320) | NOT_VALIDATED: MC T00323, best raw p 0.12; regime-dependent; XM CFD costs BLOCKED |
| Momentum | ES | READY | NOT_VALIDATED (T00321) | NOT_VALIDATED: MC T00323, best raw p 0.14; regime-dependent; XM CFD costs BLOCKED |
| Volatility | BTC | READY | NOT_VALIDATED (T00315: σ too low on average) | NOT_VALIDATED: usable only as a descriptive risk input |
| Volatility | NQ | READY | VALIDATED for daily σ on a reused segment (T00316) | INCONCLUSIVE: sizing input usable with the empirical tail ratio (closeout §4.2), but no fresh out-of-sample data (forward data starts 2026-12-09) and no XM CFD price/cost data |
| Volatility | ES | READY | VALIDATED for daily σ on a reused segment (T00317) | INCONCLUSIVE: same reasons as NQ |
| Monte Carlo G1/G2 | BTC, NQ, ES | ENGINE_READY (8 tests) | — | **ENGINE_READY — STRATEGY_NOT_VALIDATED** (`research/montecarlo/REPORT.md`) |

No cell is L3 VALIDATED.

---

## Scope revision 2 (2026-12-09, evening): BTCUSDT + QQQUSDT active; GOLD research-only; ES paused

**Scope:**
- **Active:** BTCUSDT perpetual and **QQQUSDT perpetual** (Binance). QQQUSDT replaces NQ.
- **GOLD:** Dukascopy XAUUSD is used for data recovery and research only. It is a separate instrument from XAUUSDT.
- **Paused:** ES. Its data, trials and reports are kept; no new ES work.
- **NQ:** the NQ rows above stay as history. They are **not** QQQUSDT results.

| module | asset | L1 Calculation Ready | L2 Research Validated | L3 Trading Support |
|---|---|---|---|---|
| Momentum | BTCUSDT | READY | NOT_VALIDATED, underpowered (T00319; no data change since, so not re-run) | NOT_VALIDATED (Monte Carlo T00323: no variant significant) |
| Volatility | BTCUSDT | READY | NOT_VALIDATED (T00315: σ too low on average) | NOT_VALIDATED |
| Momentum | QQQUSDT | READY (T00324, `research/qqqusdt/REPORT.md`) | **BLOCKED**: 245 daily returns, all after the cutoff | BLOCKED |
| Volatility | QQQUSDT | READY | **BLOCKED**: 215 scored days < 500 | BLOCKED |
| Monte Carlo | BTCUSDT | ENGINE_READY | — | ENGINE_READY — STRATEGY_NOT_VALIDATED |
| Monte Carlo | QQQUSDT | ENGINE_READY | — | **BLOCKED**: no QQQUSDT trade records, unverified fee tier, funding that needs per-event times |
| Momentum / Volatility | GOLD (Dukascopy XAUUSD, research only) | L1: decoder and audit READY | **BLOCKED**: no contiguous pre-cutoff history downloaded yet (`research/gold/XAUUSD_RECOVERY.md`) | out of scope (research only) |

**Data notes:**
- QQQUSDT funding has 1 h, 4 h and same-instant settlements, so any cost model must use the actual fundingTime.
- The QQQUSDT fee tier is not verified.
- XAUUSD and XAUUSDT are separate series. On 209 common days their daily return correlation is 0.9989, and they
  are never concatenated.
