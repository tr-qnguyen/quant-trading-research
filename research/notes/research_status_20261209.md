# Research status 2026-12-09: momentum validation and data readiness

Detail:
- `research/momentum_lookback/report_20261209.md` (momentum);
- `research/notes/data_readiness_20261209.md` (data, dashboard).

No order, commit or paid data was used, and article 16 was not touched.

## 1. Done

| item | result | evidence |
|---|---|---|
| Origin of 130 / 65 / 14 / 2 | midpoints of the owner's ranges, fixed before testing (article 13 feasibility §5). **Never validated as predictors** | article 13 docs |
| Exploratory lookback study | 11 lookbacks × 4 horizons × 5 assets (BTC / ETH / SOL 2021–25, NDX / SPX 1999–2025) | T00299–T00303 |
| Confirmatory test on untouched data | SPX 1950–98, NDX 1985–98, declared and hashed before download; 10 tests, Holm | T00304 |
| Pullback vs reversal | rally-in-downtrend events, P(new low ≤ 40 d) vs base | both stages |
| Independent reviews | momentum study (no look-ahead; CI too narrow → corrected); data / dashboard (live during US session) | reports §5 / §6 |
| Dashboard bugs fixed test-first | 4 (below) | tests below |

## 2. Quantitative answers

1. **Basis of 130 / 65 / 14 / 2:** none from data (§1).
2. **Alternative lookbacks:**
   - BTC: no lookback predicts the next 5–40 days. The largest |t| is 2.2 among 44 cells, and signs flip between
     2021–22 and 2023–25.
   - Out of sample (1950–98): none of the four dashboard horizons predicts 20-day returns in the continuation
     direction.
     - NDX 130 d is significantly **negative** (spread −2.4 % per 20 d, Holm p 0.035). The review judges it an era
       effect of the 1985–98 bull market, not a rule.
     - The 2–5 d index reversal keeps its sign (p 0.04–0.06) but fails Holm.
   - Long lookbacks on indices help as a long / flat **drawdown filter** (NDX 130 d Sharpe 0.61 vs 0.35, NET of
     trading costs). This was not seen on BTC (0.07 vs 0.36).
3. **Pullback vs reversal: not distinguished.** After m_14 turns up while m_130 < 0, the downtrend made a new low
   within 40 days in 50–58 % of events on every asset, about the base rate. Splits by m_65 sign or z_14 size do not
   separate the outcomes. "Sideways" (|z65| < 0.5) does not predict smaller future moves.
4. **Data readiness** (from `data_readiness_20261209.md`):

   | asset / source | status | open blocker |
   |---|---|---|
   | BTC, Binance BTCUSDT | RESEARCH-READY | live latency NOT_VALIDATED: 35 of 100 candles, weekend not yet seen |
   | NQ (^NDX daily), ES (^GSPC daily) | RESEARCH-READY | cash-session latency: 11 of ≥ 100 candles; pre-1999 history UNVERIFIED (no official cross-check) |
   | MNQ / MES via Yahoo intraday | REFERENCE-ONLY | about 10 min delayed; alternating bar versions; daily vs 15m disagree; settlement unknown without paid CME data |
   | GOLD (XAUUSDT) | REFERENCE-ONLY | model chosen on GLD; 228 of 250 forecasts for the percentile |
   | ETH, SOL | research data only | not on the dashboard; not assessed live |

5. **Bugs fixed, each with a failing test written first**

   | bug | location | effect | test |
   |---|---|---|---|
   | the page crashed on the US DST start day (and the week after) | `lab/live/presession.py` | crash on 2027-03-14 and the 7 days after | `test_levels_on_us_dst_start_day`, `test_previous_week_futures_across_dst_start` |
   | PWH/PWL counted bars, not sessions | same | a holiday bar could hide a missing session | `test_previous_week_missing_session_is_not_hidden_by_a_holiday_bar` |
   | PWH/PWL were not checked against the 15m bars | same | a live NQ PWL (26,768.25 vs 26,780.00 in 15m) was shown VALID; it is now WARNING | `test_previous_week_daily_vs_15m_disagreement_is_flagged` |
   | the same DST crash in the independent verifier | `research/article15/verify_dashboard.py` | the verifier would raise from 2027-03-14 | `tests/test_verify_dashboard.py` |
   | the study's own sigma was NaN (first return NaN) | `research/momentum_lookback/lib.py` (new code, caught by its test before any run) | — | `test_sigma_next_uses_returns_up_to_t_only` |

   Logs of the failing tests: `research/logs/presession_*_before_fix_20261209.txt` and
   `research/logs/verify_dashboard_dst_before_fix_20261209.txt`.

6. **Dashboard trust level**

   | part | can be trusted for | cannot be trusted for |
   |---|---|---|
   | Data plumbing | closed candles only (checked live in the US session); stale or missing data shown as such | — |
   | Volatility (BTC EWMA, NQ/ES GJR) | variance forecasts, as validated (article 15) | tails (calibration fails at 1 % / 0.1 %) |
   | Momentum arrows | a **description** of past moves | a forecast or timing: no tested horizon predicts direction; "2 d UP" is not a continuation signal (indices lean to reversal) |
   | Bias A / B (article 13 rule) | — | no edge (article 13, holdout included) |
   | Levels (PDH / PDL / PWH / PWL / sessions) | indices and BTC daily | futures settlement levels: Yahoo MNQ/MES are reference only |

Tests: full suite 366 passed, 0 failed (2026-12-08 ≈ 18:40 UTC), plus `tests/test_verify_dashboard.py`
(1 passed, added after that run).

## 3. Not done or not verifiable now

- Latency P90+ needs 100 or more candles:
  - Binance: about 2026-12-09 09:00 UTC, plus the 12-12/13 weekend.
  - Yahoo cash session: about 4 more sessions.
- CME events: the 12-12 policy change, the roll week 12-14 → 12-18, and the 12-24 early close.
- Futures bar truth (which version, settlement close) cannot be decided without paid CME data.
- Pre-1999 index data has not been cross-checked against an official source.
- The pullback vs reversal question **on BTC** cannot be confirmed. Untouched BTC daily history is gone, except
  2020, which is reserved for article 16. Confirming it needs future data.
- The dashboard parameters are **unchanged** (owner decision; see §4).

## 4. Next steps (owner decision needed where marked)

1. **(owner)** Relabel the momentum arrows on the page as "descriptive, not validated", or remove the "2 d timing"
   role. I recommend the label. Nothing was changed without approval.
2. **(owner)** If the momentum layer is kept, declare **one** forward test on BTC (for example the rally-in-downtrend
   event, P(new low ≤ 40 d)) and collect it with E4-style forward data. That gives about 5 events a year, so years
   are needed.
3. Re-run the latency report at ≥ 100 Binance candles and after the weekend. Then do the US-session rows and the
   CME calendar events on their dates.
4. Article 16: waiting for the owner's sign-off (`research/article16/SIGNOFF.md`).
