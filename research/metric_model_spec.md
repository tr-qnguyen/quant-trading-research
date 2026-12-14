# Pre-session dashboard — Metric & Model Specification (audit)

Audit date: 2026-12-07/08. Scope: `lab/live/presession.py` (the dashboard) and every function it calls. No code was
changed. Every statement below was checked against the source at the line numbers given, unless it is marked.

Evidence labels used throughout:

| label | meaning |
|---|---|
| **CODE** | read in the source and traced line by line |
| **DATA** | checked on the raw files the dashboard saved on 2026-12-07 (`data/raw/live/presession/20261207_1254/`) |
| **UNIT** | a test in `tests/` asserts it |
| **RESEARCH** | measured in a declared research article (numbers quoted from its report) |
| **UNKNOWN** | could not be verified from code, data or reports in this repository; do not rely on it |

---

## 0. Findings first (implementation issues found by this audit)

Ranked by how much they can mislead a decision.

**Status 2026-12-08:** F1, F3, F4 FIXED in `lab/live/presession.py` (tests: `test_previous_week_on_monday_is_the_week_just_finished`, `test_previous_week_futures_sunday_evening`, `test_running_session_is_not_shown_as_completed`). F2 partly: session hours now come from `entry.CFG` (shared with article 14); the weekly rule is still a separate function but a test asserts it equals `entry._weekly_levels` for BTC. F4: futures daily range 1mo -> 6mo (~125 bars). F5-F10 open. Live cross-check 2026-12-07 17:08 UTC: BTC/GOLD PWH/PWL equal Binance 1w klines, NQ/ES PWH/PWL equal Yahoo 1wk bars, BTC PDH/PDL, Asia/London H/L, EWMA sigma and ROC re-computed independently from the raw files and equal; Yahoo NQ=F vs ^NDX shows roll-day jumps of 1.1-1.5 % on 2026-06-22 and 2026-09-21 (F5 confirmed).

| # | finding | evidence | effect |
|---|---|---|---|
| F1 | **PWH/PWL are one week too old during the first day of each week.** `levels()` takes "this week" from the last *closed* daily bar (`presession.py:83-86`). On Monday (UTC) the last closed BTC/GOLD bar is Sunday, whose week started the previous Monday, so the just-finished week is treated as "this week" and the levels come from the week before it. Same for NQ/ES until Monday's session bar closes. | CODE + DATA: run at 2026-12-07 12:54 UTC (a Monday) shows BTC PWH 64,572.8 / PWL 57,256.5 = week 23–29 Nov; the true previous week (30 Nov–6 Dec) is 61,479.0 / 40,797.1. On Tuesday the values are correct. | Wrong weekly levels, and wrong "distance in ATR", every Monday. |
| F2 | **Rule 5 (one signal function for research and live) is broken for weekly levels.** Research uses `lab/signals/entry.py:_weekly_levels` (known from Monday 00:00, correct); the dashboard re-implements it (F1). PDH/PDL are also re-implemented (`presession.py:87`) instead of `liquidity.daily_levels`. | CODE | Live levels can differ from what article 14 tested. |
| F3 | **"Last completed" Asia/London levels can be a session still in progress.** `session_levels` sets `known_from` = close of the last bar present (`liquidity.py:242`). With live data cut at `now`, an unfinished session's latest bar passes `known_from <= now`, so a partial range is shown as "London H/L". | CODE + DATA: at 2026-12-07 08:00 UTC (03:00 New York, London 02:00–05:00 NY running) "London H" = 48,367.0 = high of 07:00–08:00 UTC only. | Partial session range labelled as a finished level. Not a look-ahead (it only uses past data), but mislabelled. Asia 20:00–00:00 NY = 08:00–12:00 Vietnam (winter), so a morning run in Vietnam hits this. |
| F4 | **ATR(14, D1) for NQ/ES is not a converged Wilder ATR.** Futures daily bars are fetched with `range=1mo` (`presession.py:141`): 20 bars, 19 after dropping the open one. `ewm(adjust=False)` seeds with the first true range (which is high−low, no previous close), so that single bar still carries weight (13/14)^18 ≈ **0.26** in the last value. | CODE + DATA (NQ=F daily file has 20 rows) | ATR and every "distance in ATR" for NQ/ES depend on which day the 1-month window starts. BTC/GOLD use 1,100 days, so they are converged. |
| F5 | **NQ=F / ES=F are continuous front-month series with no roll adjustment.** Quarterly roll (mid-March/June/Sept/Dec) inserts a price jump into ATR's true range and into PDH/PWH. | CODE (no adjustment anywhere); roll dates: **UNKNOWN** how Yahoo stitches NQ=F | ATR spikes around roll week; prior-day levels may belong to the expiring contract. December roll is this week. |
| F6 | **Gold perp trades 24/7 but the underlying does not.** XAUUSDT daily bars exist on Saturday/Sunday with a median high–low range of 0.31 % (Sat) and 0.91 % (Sun) vs 1.99–2.32 % on weekdays. EWMA treats them as normal days. | DATA (362 daily bars 2025-12-11 → 2026-12-07) | Daily σ is per *calendar* day (understates weekday risk); σ drops ≈ 6 % over each weekend (0.94² decay with near-zero returns), so the percentile has a weekly cycle. Horizons 2/14/65/130 are calendar days for gold, trading sessions for NQ/ES. |
| F7 | **Gold percentile uses 331 days, not 730**, and its earliest values still carry the EWMA start-up value. | CODE + DATA | Shown on the page as "own last 331d", so not hidden, but the percentile is less stable than BTC's. |
| F8 | **No gap check on bars.** ROC and swings count bars by position (`momentum.py:151`, `structure.py:16`). Yahoo rows with any NaN are dropped (`presession.py:129`) and nothing re-indexes to a calendar; `lab.data.quality.check_candles` is not called. | CODE | A missing day silently changes the horizon by one bar. Frequency in practice: **UNKNOWN**. |
| F9 | **Staleness is checked on the 15m bars only.** The daily series that drive momentum and volatility have no age check; only "Last daily close used" is printed. | CODE | A lagging Yahoo daily series would not be flagged. |
| F10 | Yahoo's last 15m row is a live, partial row stamped at `regularMarketTime` (e.g. 07:44:45 NY). It is excluded only because `index + 15 min > now`. | DATA | Safe while the snapshot is fresher than 15 minutes; if Yahoo serves a delayed feed (delay: **UNKNOWN**), a partial row older than 15 min would be treated as a closed bar. |

What is **correct** and verified: no look-ahead in σ, ROC, z, methods A/B, ATR, swings (CODE + UNIT, plus the article 13
independent audit); daily-bar closing rules for each market (CODE + DATA + UNIT); time zones (UTC internally, DST by
`zoneinfo` names).

---

## 1. Data inputs (where every number comes from)

| market | momentum + volatility | levels, ATR, price | timestamps (verified) | closed-bar rule |
|---|---|---|---|---|
| BTC | Binance USDⓈ-M `BTCUSDT` 1d klines (last price), `/fapi/v1/klines`, last 1,100 days (`presession.py:135`) | same 1d + 15m klines, last 10 days | open time, UTC days 00:00 | 1d kept if `open + 1D <= now` (`:76`); 15m kept if `open + 15m <= now` (`:138`) |
| GOLD | Binance `XAUUSDT` perp, same calls; listed 2025-12-11 | same | open time, UTC, 7 days/week (DATA) | same |
| NQ | Yahoo `^NDX` (cash Nasdaq-100 price index) 1d, range 5y (`:140`) | Yahoo `NQ=F` 1d (range 1mo) and 15m (range 10d) | `^NDX` bars stamped 09:30 New York of the session date; `NQ=F` daily stamped 00:00 New York of the session date (session opens 18:00 the evening before) (DATA) | bar kept if its New York date < session date, session date = date of (New York time + 6 h) (`:77-78`), UNIT `test_closed_daily_drops_bar_still_trading` |
| ES | Yahoo `^GSPC` 1d | Yahoo `ES=F` 1d / 15m | as NQ | as NQ |

- Raw responses are saved, never overwritten (`qqq.fetch_raw`, `binance._api_json`) — CODE.
- Yahoo's chart endpoint is unofficial, without SLA; its delay for CME futures is **UNKNOWN**.
- NQ/ES mix sources: momentum/σ from the **cash index** (close-to-close includes the overnight gap, no weekend), price/levels/ATR from **futures**. Same proxy choice as article 13 (design §1).
- Between 16:00 and 18:00 New York the day's cash bar is complete but excluded (conservative, 2 h).

---

## 2. Metric-by-metric mathematical reference

Notation: C_t = close of the last closed daily bar t; r_t = ln(C_t / C_{t−1}).

### M1. Daily log return
- Formula: r_t = ln C_t − ln C_{t−1}. Code: `np.log(close).diff().dropna()` (`presession.py:34`).
- Units: per bar (BTC/GOLD: per UTC calendar day; NQ/ES: per trading session, Friday→Monday counted as one step).
- Missing data: none expected after `dropna`; a NaN inside the series would propagate through EWMA forever (no guard).

### M2. EWMA volatility (σ / day)
- Formula (RiskMetrics): h_{t+1} = λ h_t + (1 − λ) r_t², λ = 0.94; σ_{t+1} = √h_{t+1}. Zero mean assumed (r², not (r − μ)²).
- Code: `volatility.ewma_forecast` (`lab/signals/volatility.py:23-29`), called by `presession.sigma_path` (`presession.py:32-36`), which appends an empty slot dated last day + 1D so that the last value is the forecast for the **next** session, using returns up to the last closed day only.
- Initialisation: h at position 30 = mean of the first 30 r² (`n0=30`); the first 30 positions are NaN and dropped. Influence of the start value after k days = 0.94^k: 0.21 % after 100 days, negligible for BTC/NQ/ES (≥ 1,000 days), not negligible for the first ~50 of gold's 331 values (F7).
- Memory: weights (1 − λ)λ^k; half-life ln 0.5 / ln 0.94 ≈ **11.2 days**; mean age λ/(1 − λ) ≈ 15.7 days.
- Output: daily σ as a fraction (page shows %). Not annualised. For BTC/GOLD per calendar day; for NQ/ES per session.
- Threshold: none. λ = 0.94 is the RiskMetrics (1996) daily default; it was **not tuned** on our data (good: no selection bias).
- Look-ahead: none (CODE; UNIT `test_forecasts_use_only_past[ewma]`, `test_sigma_path_last_value_is_next_session_forecast`).
- Assumptions: conditional variance is an exponentially weighted average of past squared returns; no mean-reversion to a long-run level (forecast for every future horizon = h_{t+1}, flat term structure); symmetric (no leverage effect); no weekend/holiday treatment (F6).

### M3. Volatility percentile and regime
- Formula: p = 100 × #{j in last N forecasts : σ_j < σ_now} / N, with N = min(730, available) and σ_now itself inside the window (so p ∈ [0, 99.9]). Regime: LOW if p < 20, HIGH if p > 80, else NORMAL.
- Code: `presession.vol_panel` (`presession.py:62-68`), constants `VOL_LOW, VOL_HIGH = 20, 80` (`:28`).
- Window: 730 bars = 2 calendar years (BTC), ≈ 2.9 years of sessions (NQ/ES), 331 days (GOLD, F7).
- Units: rank in percent; describes where today's *forecast* sits in the asset's own recent *forecasts* (SPEC C3), not in realized volatility.
- Thresholds 20/80: a convention; **no test** chose or evaluated them (not in any article). Strict `<` means ties count against p.
- Implementation risks: EWMA forecasts are strongly autocorrelated, so a 2-year window holds few independent regimes; the percentile moves with the window (a 2022-type crash falling out of the window raises p without any change today).

### M4. ROC (rate of change)
- Formula: ROC_n = C_t / C_{t−n} − 1, n ∈ {long 130, mid 65, short 14, very_short 2} bars (`presession.py:26`, `momentum.py:149-151`; panel `presession.py:45`).
- Units: simple return over n bars of the asset's own calendar (BTC/GOLD calendar days; NQ/ES sessions: 65 sessions ≈ 3 months, 130 ≈ 6 months).
- Warm-up: needs n + 1 closes (≥ 131). Missing bars: counted by position (F8).
- Horizons: "article 13 defaults" chosen as the middle of the owner's ranges, declared before results (`research/article13/design.md` §3), sensitivity ±20 % run (T00113–T00148), none tuned on outcomes.
- UNIT: `test_roc`, `test_momentum_panel_bias_matches_research_rule` (mid ROC value).

### M5. Volatility-normalised momentum z
- Formula: z_n = ln(1 + ROC_n) / (σ_{t+1} √n) = ln(C_t / C_{t−n}) / (σ_{t+1} √n) (`presession.py:46`).
- Interpretation: ln(C_t/C_{t−n}) = Σ of the last n daily log returns. If returns were i.i.d. with known variance σ² and zero mean, z ~ N(0, 1). It is the **t-statistic of the mean daily return over the window, with the sample standard deviation replaced by the current EWMA forecast**.
- Important: σ is today's forecast, not the volatility that prevailed during the window. If volatility rose recently, long-horizon z is shrunk; if it fell, z is inflated. Returns are fat-tailed and z on consecutive days overlaps (n − 1 of n returns are shared), so day-to-day z values are not independent.
- Units: dimensionless "standard deviations of an n-day move under a random walk with today's σ".
- UNIT: **none** asserts the z value. Article 13 notes that dividing by σ > 0 does not change the sign, so z does not affect methods A/B (design §3, CODE confirms: A/B use `np.sign(roc)`).

### M6. Arrow (UP / FLAT / DOWN)
- Rule: UP if z > 0.5, DOWN if z < −0.5, else FLAT (`presession.py:27, 47`).
- Threshold 0.5: display-only, explicitly "not a validated rule (RQ-B1)" in the code comment.
- What it means statistically: under pure noise (zero drift) P(|z| > 0.5) = 2(1 − Φ(0.5)) ≈ **0.62**. So about 62 % of the time an arrow would show UP or DOWN even with no trend at all. The arrow is not evidence of a trend.

### M7. Direction (mid horizon)
- d = sign(ROC_65) ∈ {−1, 0, +1} (`presession.py:49-50`). Shown as LONG / SHORT / NONE. No threshold, so any positive 65-bar return is "LONG".

### M8. Methods A and B (article 13 bias) and the long filter
Code: `momentum.mtf_direction` (`momentum.py:154-167`), default config `MTF_CFG` (`:145-146`); the dashboard calls it with `long_filter=True` for both methods (`presession.py:57-58`) and re-computes the displayed checks (`:49-55`).

With s_k = sign(ROC_k) and d = s_mid:
- **A (agreement):** s_short = d and s_very_short = d and d ≠ 0.
- **B (pullback, then resume):** d ≠ 0, ∃ k ∈ {0, 1, 2, 3}: s_short(t − k) = −d (short momentum against the mid trend now or in the last 3 bars), and s_very_short = d.
- **Long filter (both, as displayed):** s_long = d. Output: d if all conditions hold, else 0 ("NONE").
- Note: in B the past short signs are compared with **today's** d (not d at t − k). Same in research and live (CODE).
- Edge case: in the displayed check list, if d = 0 the "pulled back" check can read "yes" (0 = −0); the bias is still NONE because d ≠ 0 is required.
- UNIT: `test_direction_method_a_needs_agreement_and_b_needs_a_pullback`, `test_direction_long_filter`, `test_setups_have_no_lookahead`, `test_momentum_panel_bias_matches_research_rule` (B only). Independent loop re-derivation in `research/article13/audit.py` matched every day (12 combinations).

### M9. ATR(14, D1)
- Formula: TR_t = max(H_t − L_t, |H_t − C_{t−1}|, |L_t − C_{t−1}|); ATR_t = ATR_{t−1} + (TR_t − ATR_{t−1})/14 (Wilder smoothing, α = 1/14) (`structure.py:6-10`).
- Initialisation differs from Wilder's textbook: Wilder seeds with the simple mean of the first 14 TRs; the code seeds with **TR_0 = H_0 − L_0** (pandas `adjust=False`) and hides the first 13 values (`min_periods=14`). Converged for BTC/GOLD; **not** for NQ/ES (F4).
- Input: the market's daily bars used for levels (BTC/GOLD perp; NQ=F/ES=F futures, not the cash index).
- Units: price points (USD for BTC/GOLD, index points for NQ/ES). Used to express level distances: (level − price)/ATR.
- UNIT: `test_atr_constant_range`, no-look-ahead parametrised test.

### M10. Liquidity levels (`presession.levels`, `:81-108`)
| level | definition in code | known from |
|---|---|---|
| PDH / PDL | high / low of the last closed daily bar (`d1.iloc[-1]`) | that bar's close |
| PWH / PWL | max high / min low of daily bars in the latest Monday-start week before the week of the last closed bar | see **F1** |
| Asia H / L | high / low of 15m bars 20:00–00:00 New York (previous evening) | close of the last bar present — see **F3** |
| London H / L | high / low of 15m bars 02:00–05:00 New York | same |
| H4 swing H / L | 15m bars resampled to 4h UTC bins (00, 04, …), fractal with n = 3 (high strictly above 3 bars each side), latest confirmed one | confirming bar closed (`sw.confirmed + 4h <= now`) |
| distance % | (level / price − 1) × 100, price = last closed 15m close | — |
| distance ATR | (level − price) / ATR(14, D1) | — |

- Only 10 days of 15m data are fetched, so H4 swings older than ~10 days are never shown.
- Session hours are New York time with DST; ICT "killzones" (SPEC §9 / C6). Same hours as article 14 (`entry.py:CFG`).
- These are **definitions, not forecasts**. They make no claim about future price; any claim that price reacts at them is a separate hypothesis (article 14).
- UNIT: `test_daily_levels_known_after_close`, `test_session_levels_asia_wraps_previous_evening`, swings tests. `presession.levels` itself has **no test** (that is how F1 and F3 survived).

### M11. Data status
- Age = now − (open of last 15m bar + 15 min), minutes; STALE if > 30 (BTC, GOLD) or > 45 (NQ, ES) (`presession.py:29, 150-153`). Thresholds: judgement, not tested.

### M12. Position size calculator (JavaScript in the page, `:307-329`)
- Crypto: q = risk / (|entry − stop| + 2 × fee × entry + 0.0002 × entry): fee on both sides plus a fixed 0.02 % slippage allowance; funding not included.
- Futures: contracts = floor(risk / (|entry − stop| × point value + 2 × commission + 1 tick × point value)). Commission $0.62 default is UNVERIFIED (article 13 design §5).
- No test (JavaScript).

---

## 3. Why each method, what it assumes, and alternatives

| metric | problem it solves | why it fits a multi-hour to multi-day horizon | assumptions / limits | alternatives (pros / cons) |
|---|---|---|---|---|
| ROC | "Has price gone up or down over n bars?" | Daily bars, 2–130 days covers timing to trend | Only end points; one outlier day dominates short horizons; not comparable across assets | Log return (additive, symmetric; same sign as ROC); regression slope (uses all points, less end-point sensitive, needs choice of window); EMA slope (smooth, adds lag) |
| z (vol-normalised) | Compare momentum across horizons and assets in "σ units" | Makes 2-day and 130-day moves comparable | Uses today's σ for the whole window; normal i.i.d. reference; overlapping | Divide by realized σ over the window (matches the period); regression t-stat with HAC errors (honest about autocorrelation); robust z (median/MAD, resists outliers) |
| EWMA σ | One-day-ahead risk for sizing and buffers | Reacts within days (half-life 11 days); beat the 30-day average on BTC (article 8) | No mean reversion, symmetric, λ fixed, close-to-close only | Rolling std (simple, slow, ghost effects); GARCH (mean reversion, multi-step term structure; must be estimated); HAR-RV (uses intraday data, best mean QLIKE on BTC but not significant); implied vol (forward-looking, needs options data) |
| percentile | "Is today calm or wild for this asset?" without one absolute cut-off (C3) | Same scale for BTC and ES | Window-dependent; autocorrelated; 20/80 untested | Ratio σ_now / long-run σ (continuous, no window edge); z-score of log σ; regime models (Markov switching: principled, heavy) |
| ATR | Price-unit range including gaps, for stop buffers and distances | Includes overnight gaps (via previous close), in the same units as the order | Wilder smoothing is slow (≈ 14-day memory); seed issue (F4) | σ × price (consistent with M2); Parkinson / Garman-Klass range estimators (more efficient than close-to-close, assume no drift/continuous trading) |
| Levels | Where stops/limit orders are believed to cluster | Prior day/week/session extremes are observable reference points | Belief, not measured here (no order book history) | Volume profile (needs volume at price), L2 order-book depth (being recorded since 2026-12), equal highs/lows |
| A / B | Turn four horizons into one allowed direction | Daily decision, next-session entry | Sign-only: loses magnitude; 3-bar window, horizons = owner's ranges | Single TSMOM sign (article 9, simpler); weighted vote of z's; regression slope t-stat with threshold |

---

## 4. Alternative-model comparison

### 4.1 Momentum
| method | formula | appropriate when | caution |
|---|---|---|---|
| ROC | C_t/C_{t−n} − 1 | Readable, cheap; sign is all that is used | End-point noise |
| Log-return momentum | ln(C_t/C_{t−n}) | Summing across periods; same sign as ROC, so A/B identical | Same end-point issue |
| Regression slope + t | OLS of ln C on time over n bars; t with Newey–West SE | Want "strength" with an uncertainty measure | Residuals autocorrelated → naive t inflated; window still arbitrary |
| EMA slope | Δ EMA_k / EMA_k | Smooth trend display | Lag; two parameters |
| Time-series momentum (Moskowitz–Ooi–Pedersen 2012) | sign of past 12-month (or n-day) return, vol-scaled position | The tested academic form; article 9 used it (20/60/120 days) | Article 9: not supported on BTC (Holm p 0.367) |
| Robust z | (x − median)/(1.4826 MAD) | Fat tails, single-day outliers | Fewer textbook results; needs a window |

Adding any of these is only worth it with a pre-declared comparison; none is "better" without out-of-sample evidence on our data.

### 4.2 Volatility
| model | uses | appropriate when | our evidence |
|---|---|---|---|
| Rolling std (RW30) | last 30 r² equally weighted | Baseline; stable periods | Article 8 baseline; worst mean QLIKE on all 3 coins |
| EWMA (λ 0.94) | all past r², exponential weights | Fast, no estimation, 1-day horizon | **Beats RW30 on BTC**, Holm p 0.025; QLIKE lower on ETH, SOL |
| GARCH(1,1) | ω + α r² + β h; mean-reverting | Multi-day horizons (term structure), sizing over holding period | Lower mean QLIKE than EWMA on BTC (0.466 vs 0.492), not significant vs RW30 (p 0.123); persistence α+β 0.977 |
| GJR-GARCH / EGARCH | asymmetry: negative returns raise vol more | Equity indices (leverage effect is well documented there) | **Not tested.** For BTC the asymmetry is weaker/unstable in literature — no claim here |
| HAR-RV | daily, weekly, monthly mean of intraday RV | Intraday data available (BTC has M15) | Best mean QLIKE on all 3 coins; BTC Holm p 0.082 (not significant) |
| Realized volatility | Σ intraday squared returns | Measuring past volatility accurately; the "truth" in article 8 | Measurement, not a forecast |
| Implied volatility (DVOL, VXN, VIX, GVZ) | option prices | Forward-looking, prices scheduled events | **Not tested**; includes a variance risk premium (usually above realized) |

### 4.3 Risk simulation
| method | what it adds | when appropriate | caution |
|---|---|---|---|
| Monte Carlo | Distribution of P&L / drawdown paths from a model | Sizing, drawdown and ruin questions | Only as good as the model it simulates; not a forecaster |
| Student-t innovations | Fat tails | Stop-out / tail-loss probabilities; BTC |r| > 2σ̂ on 7.1 % of days vs 4.6 % under normal (article 8, EWMA) | Degrees of freedom must be estimated out of sample |
| Jump-diffusion (Merton) | Discrete jumps (gaps, liquidations) | Gap risk through stops, event days | Jump intensity/size poorly identified with few jumps |
| Stochastic volatility (Heston etc.) | Volatility with its own randomness | Option pricing, long-horizon risk | Heavy estimation; little gain for a 1-day sizing decision |
| Block bootstrap of realized R (already used, articles 9/13) | Keeps real dependence and tails | Risk-per-trade questions from an actual trade list | Needs enough trades (≥ 100 declared); degenerate with < block length (article 13 holdout) |

---

## 5. Evidence table (what has and has not been shown)

Columns: (1) formula correct in code, (2) unit-tested, (3) empirically measured behaviour, (4) out-of-sample predictive
performance, (5) statistically significant improvement, (6) trading utility after fees, slippage, funding.

| component | (1) | (2) | (3) | (4) | (5) | (6) |
|---|---|---|---|---|---|---|
| EWMA σ — BTC | yes | yes | yes, art. 8 | yes, 2022-01-01→2025-12-02 (expanding, not the holdout) | **yes vs RW30**, Holm p 0.025; **not** vs GARCH/HAR (never tested) | **not shown**: art. 9 sized with GARCH, not EWMA |
| EWMA σ — ETH, SOL | yes | yes | yes | yes | SOL p 0.00017 (raw); ETH p 0.080 (raw); no Holm (robustness only) | no |
| EWMA σ — GOLD, NQ, ES | yes | yes | **no** | **no** | **no** | **no** |
| Vol percentile + 20/80 | yes | **no** | no | no | no | no |
| ROC, sign | yes | yes | — (definition) | — | — | — |
| z, arrow 0.5 | yes | **no** | no | no | no | no |
| Methods A/B + long filter | yes | yes + audit | yes, art. 13 | in-sample train/validation split + holdout (T00167–T00178) | **no**: Holm p = 1 for all 12; holdout < 100 trades, no rule passes | **no edge**: NET EV −0.05…+0.15R in-sample, none significant |
| ATR(14, D1) | yes for BTC/GOLD; seed issue NQ/ES (F4) | yes | no (as a forecast) | no | no | not separately |
| Levels (PDH…H4 swings) | yes except F1, F3 | parts (`liquidity` yes, `levels()` no) | art. 14 event study on BTC (13,747 levels) | holdout T00180–T00197 | **no**: Holm p = 1 for 18 variants | **no**: GROSS means below the 12 bps cost hurdle |
| Data status / stale | yes | partly (`closed_daily`) | no | — | — | — |

Datasets and protocol behind the table:
- Article 8: BTC/ETH/SOL perps, daily 2021-01-01→2025-12-02, forecasts scored 2022-01-01→2025-12-02 (~1,430 days), truth = M15 realized variance, loss QLIKE (+ MSE, 2σ exceedances), one-sided Diebold–Mariano with Newey–West 5 lags, Holm over 3 models on BTC. Benchmark RW30. Not a trading test (no trial).
- Article 9: TSMOM 20/60/120 sized by GARCH to 40 % vol, 2022-02-01→2025-12-02, costs + real funding, paired block bootstrap, Holm over 2. Not supported.
- Article 13: train/validation split (BTC 2021–2023 / 2024–2025-12-02; NQ/ES 2000–2017 / 2018–2025), block bootstrap, Holm over 12, sensitivity 36 runs, holdout opened once on 2026-12-07.
- Multiple testing: 197 trials logged in `research/trials.csv`; Holm within each article; a reference t ≈ 3 after 112 trials is quoted in article 13.
- Holdout 2025-12-03→2026-12-02: **opened** for articles 13–14; per `research/holdout.md` it is no longer a holdout for price/volume ideas on BTC, NQ, ES. Article 8's volatility comparison has **not** been run on it.

### Untested assumptions and claims that cannot currently be verified
1. EWMA with λ 0.94 is adequate for gold, NQ, ES (never measured).
2. 20/80 percentile bands separate meaningfully different next-day risk (never measured).
3. z > 0.5 means "trend" (contradicted by the 62 % noise rate in M6).
4. Price reacts at PDH/PWH/session/H4 levels (article 14 found no evidence on BTC; NQ/ES/GOLD never tested).
5. Methods A/B give a useful direction (no evidence; article 13).
6. ATR(14) is the right buffer unit (RQ-P3, open).
7. Yahoo futures delay, roll stitching, and completeness: **UNKNOWN**.
8. Dashboard σ uses close-to-close returns, while article 8 *scored* against M15 realized variance; the calibration of σ as "expected size of tomorrow's close-to-close move" is only shown for crypto (|r| > 2σ̂ on 7.1 % of BTC days, i.e. the normal 4.6 % understates tails).

---

## 6. Intraday forecasting: volatility for the rest of today

Three different quantities — keep them apart:
- **Historical measurement** — what volatility *was*: realized variance so far today, RV_{0→τ} = Σ r²_i over closed 15m bars (`volatility.realized_variance` computes it per full day).
- **Conditional forecast** — what a model *expects* from data ≤ now: E[RV_{τ→end} | F_τ].
- **Implied expectation** — what the *options market prices*: σ_implied, risk-neutral, includes a variance risk premium and scheduled events.

| approach | how it would work | data we have | strength | caution |
|---|---|---|---|---|
| Intraday RV so far | RV_{0→τ}; scale-up naive estimate RV_day ≈ RV_{0→τ} / s(τ), s(τ) = typical share of daily variance done by τ | BTC M15 since 2021 (Binance), NQ/ES 15m only 60 days (Yahoo) | Pure measurement, no model | Scaling by time without seasonality is wrong (variance is not uniform in the day) |
| Intraday seasonality | s(τ) estimated as mean share of RV per 15m slot of day, per weekday, DST-aware (NY open, London open, CME break) | BTC yes; NQ/ES too short | Removes the strongest predictable pattern | Must be estimated out of sample; shifts with DST and over years |
| HAR-RV updating | Daily HAR forecast (article 8) × share of the day remaining, then blend with the partial-day RV (e.g. regress RV_{τ→end} on RV_{0→τ}, RV_{t−1}, weekly, monthly) | BTC yes | Best mean QLIKE in article 8 | The partial-day regression is a new model: needs its own declared test |
| GARCH/EWMA updating | Same recursion on 15m returns after deseasonalising | BTC yes | Simple, reacts within the day | Without deseasonalising, it chases the open/close pattern |
| Options implied vol | BTC: Deribit DVOL (30-day); NQ: VXN; ES: VIX; gold: GVZ | **Not downloaded**; free availability and history length **UNKNOWN** (memory note says it was not checked) | Forward-looking, knows about FOMC/CPI dates | 30-day horizon ≠ rest of today; risk premium → biased high; needs calibration |

A rest-of-day forecast is a conditional forecast and must be evaluated like article 8 (declared design, QLIKE on
RV_{τ→end}, DM vs a simple baseline such as "seasonal share × EWMA"), on data not already used.

---

## 7. Glossary

| term | meaning in this dashboard |
|---|---|
| Bar / candle | OHLC summary of one interval; indexed by **open** time (Binance; Yahoo intraday) or session date (Yahoo daily) |
| Closed bar | a bar whose interval has ended before `now`; only closed bars feed metrics |
| Log return | ln(C_t/C_{t−1}); additive over time |
| ROC | rate of change, C_t/C_{t−n} − 1 |
| Horizon (long/mid/short/very_short) | 130 / 65 / 14 / 2 daily bars of the asset's own calendar |
| z (vol-normalised) | n-bar log return divided by σ_EWMA √n |
| σ (sigma) | standard deviation of the daily log return; here the EWMA forecast for the next session |
| Variance | σ² |
| EWMA | exponentially weighted moving average; λ = weight on yesterday's estimate |
| λ (lambda) | decay 0.94; half-life ≈ 11.2 days |
| RiskMetrics | J.P. Morgan 1996 methodology that set λ = 0.94 for daily data |
| Percentile | share of the last N forecasts below today's, × 100 |
| Regime LOW / NORMAL / HIGH | percentile < 20 / 20–80 / > 80 |
| ATR | average true range, Wilder smoothing, 14 bars |
| True range | max(H − L, \|H − C_prev\|, \|L − C_prev\|) |
| Wilder smoothing | EMA with α = 1/n |
| PDH / PDL | previous day high / low |
| PWH / PWL | previous week high / low (Monday-start weeks, UTC) |
| Asia / London session H/L | high / low of 20:00–00:00 / 02:00–05:00 New York time |
| Killzone | ICT term for these session windows |
| Fractal swing (n) | bar whose high (low) is strictly above (below) the n bars on each side; confirmed n bars later |
| H4 | 4-hour bars (UTC bins) |
| Direction | sign of the 65-bar ROC |
| Method A | short and very-short momentum agree with mid |
| Method B | short was against mid in the last 0–3 bars, very-short agrees with mid |
| Long filter | long-horizon sign must equal mid |
| Bias | output of method A or B: LONG / SHORT / NONE |
| Stale | last 15m bar closed longer ago than 30 (crypto) / 45 (futures) minutes |
| Perp / perpetual | futures without expiry; funding payments keep it near spot |
| Funding | periodic payment between longs and shorts on perps (not in any dashboard metric) |
| Cash index (^NDX, ^GSPC) | the index itself, trades 09:30–16:00 New York |
| Front-month future (NQ=F, ES=F) | Yahoo continuous series of the nearest contract, not roll-adjusted |
| MNQ / MES | micro futures: $2 / $5 per index point |
| R | planned risk of a trade = \|entry − stop\| incl. costs |
| GROSS / NET | before / after fees, slippage, funding |
| Look-ahead bias | using information not available at decision time |
| Holdout | data reserved for one final test |
| QLIKE | loss L = RV/h − ln(RV/h) − 1; robust ranking of variance forecasts under noisy truth |
| Realized variance (RV) | sum of squared intraday returns |
| Diebold–Mariano (DM) | test of equal forecast accuracy using the loss differential with HAC (Newey–West) variance |
| Holm correction | step-down multiple-testing correction controlling family-wise error |
| Block bootstrap | resampling blocks of consecutive observations to keep dependence |
| GARCH(1,1) | h_{t+1} = ω + α r_t² + β h_t |
| HAR-RV | RV_{t+1} regressed on daily, weekly (5), monthly (22) mean RV |
| Implied volatility | volatility that makes an option model price equal the market price |
| Variance risk premium | implied minus subsequently realized variance, usually positive |

---

## 8. Prioritised research roadmap (no code was changed; each item needs the owner's approval)

1. **Fix F1 and F3, and make the dashboard call the research level functions (F2, rule 5).** Add a test for `presession.levels` (Monday case; session in progress). Highest priority: the page shows wrong numbers today.
2. **Fix F4/F5 for NQ/ES ATR**: longer futures history or ATR from the cash index; decide how to treat roll days. Owner decision on the data choice.
3. **Data integrity checks on the live inputs (F8, F9)**: gap detection on daily bars and a daily-series age check, re-using `lab.data.quality.check_candles`.
4. **Decide gold's calendar (F6)**: weekday-only returns vs calendar days. Owner decision (RQ-B3 is the same question for BTC vs futures).
5. **Extend article 8 to GOLD, NQ, ES** (EWMA vs RW30 vs GARCH vs HAR where RV exists) under a declared design. Only data not yet used: NQ/ES before 2025-12-03 are usable as in-sample; a final check needs data after 2026-12-07.
6. **Evaluate the percentile regime (SPEC C3, bands 20/80)**: does HIGH predict larger next-day RV / larger stop-outs than NORMAL beyond what σ already says? Declare before looking. If not, show σ only.
7. **Calibration of σ for stops**: exceedance rates and a Student-t or empirical-quantile adjustment, evaluated by coverage tests (Kupiec / Christoffersen), not by eye.
8. **Implied vol as a forecast** (DVOL/VXN/VIX/GVZ vs EWMA, QLIKE + DM). First verify free availability and history length (UNKNOWN).
9. **Rest-of-day volatility for BTC** (section 6), only after 5–7, with seasonality estimated out of sample.
10. **Do not** add momentum variants (slope, EMA, robust z) or risk simulators until a declared question needs them: articles 9 and 13 found no directional edge, and more variants would add trials without a hypothesis.

Every new test is a trial for multiple-testing purposes (rule 6) and needs a holdout that has not been opened.
