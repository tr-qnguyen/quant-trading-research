# Article 17 — Market State Board: horizon evaluation (report, 2026-12-14)

Design declared first: `research/article17/design.md`. Code: `lab/live/state.py` (math), `research/article17/run.py`
(this study), `lab/live/board.py` + `lab/live/board_calc.js` (the page). Output: `research/article17/output/*.json`.
Trials **T00340–T00342** (evaluation), **T00343–T00345** (monitoring, `opened_holdout_monitoring`).

**Data:** BTCUSDT USD-M, 15m last price, Binance. Evaluation: origins every full hour from 2022-01-01 to 2025-12-02
(~29 300 origins, 365-day burn-in from 2021-01-01). Monitoring: 2025-12-03 → 2026-12-03 (~8 780 origins). That holdout
was opened on 2026-12-07, so the monitoring sample is **not clean out-of-sample**. It is reported separately and was
not used to change anything.

This is not a strategy test. No entry, exit or direction was tested. **Nothing here says which holding period is
optimal.**

## 1. Volatility by horizon (L1): how big is the move?
QLIKE (lower is better), Diebold–Mariano B better than A (one-sided, Newey–West, Holm over 6), and mean z² = R²/σ²
(1 = the σ is the right size).

| h | QLIKE A naive | QLIKE B seasonal | Holm p (eval) | Holm p (monitor) | z² A | z² B | z² board σ (B calibrated), eval [95% CI] | z² board σ, monitor [CI] | median board σ |
|---|---|---|---|---|---|---|---|---|---|
| 15m | 1.924 | 1.788 | <0.001 | 0.020 | 1.05 | 0.96 | 1.02 [0.95, 1.11] | 1.06 [0.90, 1.22] | 0.23% |
| 1h | 1.140 | 0.935 | <0.001 | <0.001 | 1.07 | 0.93 | 1.01 [0.94, 1.09] | 1.06 [0.92, 1.21] | 0.46% |
| 4h | 0.821 | 0.621 | <0.001 | <0.001 | 1.05 | 0.88 | 1.01 [0.92, 1.10] | 1.05 [0.90, 1.21] | 0.92% |
| 24h | 0.531 | 0.407 | 0.003 | 0.011 | 1.18 | 0.95 | 1.00 [0.86, 1.14] | 1.07 [0.81, 1.42] | 2.49% |
| 72h | 0.414 | 0.332 | 0.017 | 0.088 | 1.31 | 1.10 | 1.00 [0.78, 1.25] | 1.25 [0.69, 2.05] | 4.68% |
| 120h | 0.373 | 0.304 | 0.017 | 0.088 | 1.39 | 1.17 | 1.00 [0.75, 1.30] | 1.40 [0.66, 2.47] | 6.36% |

- **Scaling daily σ by √time (A) is the wrong tool at both ends.** It loses on QLIKE at all six horizons in the
  evaluation sample. From 24h up it under-states the move (z² 1.18–1.39). Within the day it ignores sessions.
- **The seasonal model (B) is better at every horizon.** The gain is largest at 1h–4h, because the time-of-day profile
  carries the information. Raw B is a little too wide at 4h (z² 0.88) and too narrow at 72–120h (1.10–1.17), so the
  board shows the calibrated σ (c_h estimated only from windows that ended before now).
- **Uncertainty grows fast with the horizon.** The z² CI is about ±0.1 at ≤ 4h and ±0.25 at 72–120h. In the
  monitoring year, 72h and 120h fall outside tolerance (1.25 / 1.40, CI up to 2.5): only about 70 non-overlapping
  5-day windows a year, and one large shock moves the average.

## 2. Monte Carlo (L2): bands and touch probabilities
FHS 1 000 paths per origin, origins daily 07:00 and 13:00 UTC (evaluation 2 294 origins, monitoring 722).

| h | 80 / 90 / 98% coverage, eval | Kupiec p | touch ±1σ sim / real, eval | 80 / 90 / 98%, monitor | touch, monitor |
|---|---|---|---|---|---|
| 15m | 77.8 / 89.1 / 97.6 G | 0.53 G | 18 / 20 G | 80.6 / 89.1 / 97.4 G | 21 / 20 G |
| 1h | 82.6 / 90.4 / 97.8 G | 0.83 G | 28 / 25 G | 83.8 / 92.2 / 97.2 A | 32 / 28 G |
| 4h | 83.7 / 90.8 / 97.3 A | 0.31 G | 40 / 33 **A** | 84.6 / 93.1 / 97.1 A | 44 / 36 A |
| 24h | 85.0 / 91.5 / 96.8 A | 0.11 G | 51 / 38 **R** | 87.3 / 93.9 / 97.4 R | 54 / 39 R |
| 72h | 83.6 / 90.5 / 96.6 A | 0.048 A | 55 / 43 **R** | 88.1 / 92.0 / 96.5 R | 58 / 41 R |
| 120h | 82.9 / 89.7 / 95.2 R | 0.004 R | 57 / 45 **R** | 87.5 / 92.0 / 94.3 R | 59 / 38 R |

- **15m–1h: green throughout. 4h: usable** (the middle bands are slightly too wide; touch probability +7 pp too high).
- **24h and beyond: the 90% band is still right, but touch probabilities are 12–21 pp too high**, so P(stop first /
  target first) over a multi-day hold is not reliable in size. The far tail at 120h is too thin (Kupiec red).
  Likely causes, not proven: residuals drawn independently, while real 15m returns mean-revert slightly (see L3). The
  real path wanders less than the simulated one for the same end-point spread.
- The board therefore marks L2 as reliable to about 4h and shows the L5 table next to every number.

## 3. Momentum (L3): does the past move say anything about the next move?
25 cells (lookback {4h, 24h, 72h, 14d, 65d} × horizon {1h, 4h, 24h, 72h, 120h}), block bootstrap, Holm.
**Informative cells: 0/25** (rule: Holm p < 0.05, gap > 12 bps of cost, same sign in 2022–23 and 2024–25).
- Significant but too small to trade: 4h→1h, 4h→4h, 24h→1h, 24h→4h show **mild mean reversion**. After a strong
  rise, P(up) is 46–48%; after a strong fall, 53–56%; base rate 51%. The mean-return gap is −1 to +2 bps, far below
  the 12 bps cost. In monitoring only 4h→1h holds (Holm 0.025, same sign).
- 14d and 65d lookbacks over 72–120h show large differences in P(up) (for example 65d DOWN → 64% up after 120h), but
  Holm p = 1.0 and the two halves disagree. This is the same conclusion as T00299–T00304: no momentum horizon predicts
  direction.

## 4. Session structure (weekday, share of daily variance)
Evaluation 2021–2025 (UTC): Asia 00–07 **24%** (29% of the hours) · London 07–13 **21%** (25%) · New York 13–20
**39%** (29%) · late 20–24 **16%** (17%). Monitoring year: New York 47%, London 16%. The busiest 15m slots (2022–2025) are
13:30, 14:30 and 12:30 UTC, about 2.7–3.3× the average (US data releases at 08:30 ET in winter and summer, US equity open). That is why the board does not scale σ evenly over the hours.

## 5. Which trading style does this toolset support best?
Three different things that must not be mixed up:
- **Forecast horizon:** how far ahead the model still describes the *size* of a move within tolerance.
  Results: σ is good from 15m to 24h (z² ≈ 1.00–1.07 in both samples) and unreliable at 72–120h. The MC distribution is
  reliable to about 4h, its touch probabilities only to about 4h, and its 90% band to 120h.
- **Holding period:** depends on the entry/exit rule. **No entry/exit rule has passed validation**, so no holding period
  can be called optimal or recommended.
- **Setup validity:** how long the reason for the trade still holds. That belongs to the trader's own plan (order flow,
  liquidity); the board has no model for it.

Conclusion, within those limits:
1. The toolset is **most reliable for intraday trades, 15m to 4h** (for example London or NY open, closed in the same
   session). σ, bands, stop distance in σ and P(stop first) are all checked and within tolerance or close to it.
2. **Short swing (overnight, ≤ 24h):** σ and the 90% band are still right, so they work for sizing, stops and
   liquidation buffers. P(stop first / target first) over 24h runs high and is only a rough guide. Funding is charged
   (1–3 events).
3. **Swing 3–5 days:** the size of the move is uncertain (z² CI 0.75–1.30, in the monitoring year 1.25–1.40), the tails
   are thin and the touch probabilities are wrong. The board still shows the numbers, with RED in L5. Size those trades
   more conservatively than the board's σ suggests.
4. **Direction:** at no horizon does the board say anything about where the price will go. The only statistically
   significant effect is a mean reversion of a few bps over 1–4h, smaller than costs.

## 6. Deviations and limits
- **Clock (L0):** the plan said to hide the page when the local clock is off by more than 1 s. The board instead
  takes **all times from Binance serverTime**, so the 16.5 s local offset does not affect any number. The offset is
  shown as a warning with the fix (Windows Time). Bar problems (gaps, invalid OHLC, stale data) still hide every number.
- Liquidation uses tier-1 MMR 0.4% (SPEC, not checked on the account). The funding interval is measured from real
  fundingTime, and the rate is the live lastFundingRate.
- Touch and first-passage use 15m closes (wicks touch more often).
- The volatility models were frozen before the results: EWMA lags after a volatility shock. Example on 2026-12-14:
  24h realised vol fell from about 9% to about 1.9% in 10 days, while the board's 24h σ is still 5.7%. That is
  conservative, not tuned. HAR (faster, article 8) is a possible next challenger and needs its own declared test.
- BTC only. QQQUSDT / XAUUSD not run.
