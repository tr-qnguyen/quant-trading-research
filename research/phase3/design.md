# Phase 3 design: momentum variants, 1–2 day volatility forecasts, momentum × volatility, price-path Monte Carlo

**Written 2026-12-10 before any number of this phase was computed. Frozen once the first phase-3 trial row is logged
(its sha256 goes in that row).** Owner brief: the 2026-12-10 "QUANT RESEARCH — TẬP TRUNG HOÀN THIỆN MOMENTUM,
VOLATILITY VÀ MONTE CARLO" message (scope BTCUSDT, QQQUSDT, XAUUSD; NQ/ES archived).

This design adds analyses. It does **not** change or re-run any frozen trial (T00315–T00324 stay the evidence for
their own questions). The XAUUSD frozen-rule trials follow `research/gold/XAUUSD_TRIAL_DESIGN.md`, not this file.

## 0. Data and labels

| asset | series | rows used | data class |
|---|---|---|---|
| BTCUSDT | `series.btc_perp(cut=True)`, UTC day, log close-to-close | 2021-01-01 → 2025-12-02 (pre-cutoff only) | (a)/(b): explored before, reused splits. Best possible label: PARTIAL |
| QQQUSDT | `series.qqqusdt_perp()`, UTC day | 2026-04-08 → 2026-12-09 (245 returns, all after the 2025-12-03 cutoff) | EXPLORATORY only, whatever the numbers |
| XAUUSD | Dukascopy BID hourly → 17:00 New York session closes (design of `XAUUSD_TRIAL_DESIGN.md` §3) | 2004-01 → 2025-12-02, only after data gate G1–G7 passes | reference evidence for gold (Family R) |

- Holdout: nothing on or after 2025-12-03 00:00 UTC is used for BTC or XAUUSD evaluation. The dashboard snapshot (§6)
  uses the latest data for display only, never to choose anything.
- Periods per year P: BTC 365, QQQUSDT 365 (24/7 contract), XAUUSD 252.
- Seeds: 20261210 everywhere (Monte Carlo origin k uses 20261210 + k).
- Status labels: VERIFIED, PARTIAL, EXPLORATORY, BLOCKED, NOT VALIDATED (owner brief §10). No result on reused data is
  VERIFIED; no result on QQQUSDT is above EXPLORATORY.

## 1. Momentum (M)

**Outcome.** y_h,t = ln(C_{t+h} / C_t), h ∈ {1, 2} (the intended 1–2 day hold). No skip: a signal known at the close
of t is filled at the next open, which equals the close for 24/7 BTC/QQQ and is one hour later for XAUUSD (the
17:00–18:00 New York break). h = 5 and 20 are reported descriptively only.

**Signals** (n ∈ {130, 65, 14, 2} rows, the 90 % valid-return rule of momentum v1.1):
- `logroc` = Σ r over t−n+1..t (= log-return momentum).
- `roc` = exp(logroc) − 1 (rate of change). Monotone in logroc, so Spearman IC, sign, hit rate, precision and recall are
  **identical by construction**. It is checked numerically and not tested separately.
- `z` = logroc / (σ_EWMA94,t √m) (volatility-adjusted, momentum v1.1).
- `pct` = percentile rank of logroc among the previous W rows (W = 365 BTC/QQQ, 252 XAUUSD; at least 120), minus
  0.5 (normalisation against its own history; sign = above / below its own median).

**Primary family per asset:** 3 signals (logroc, z, pct) × 4 n × 2 h = 24 tests. Spearman IC on the validation
segment (last 40 % of scored rows, momentum v1.1 split), moving-block bootstrap p (max over L ∈ {20, 65, 130},
B = 2000), Holm over the 24. A cell **has predictive value** only if validation IC > 0, Holm p < 0.05 and discovery
IC > 0. Otherwise NOT VALIDATED (with "underpowered" if the minimum detectable IC at 80 % power exceeds 0.10).

**Classification** (signal > 0 → predict up): accuracy vs the majority-class rate, balanced accuracy,
precision/recall of "up" and of "down", Wilson CI with N_eff = N / h.

**Forward return:** mean y_h after signal > 0 minus after signal < 0, block bootstrap CI (block 20).

**Stability:** IC per calendar year over all pre-cutoff rows; count of positive years; discovery vs validation sign.

**Persistence (M3):** Lo–MacKinlay heteroskedasticity-robust variance ratio VR(q), q ∈ {2, 5, 10, 20}, on daily
returns, discovery and validation separately; Holm over the 4 validation tests. VR > 1 = continuation, < 1 = mean
reversion.

**States (M4, descriptive, exploratory):** threshold 0.5 on z, declared here.
- UP_TREND z65 > 0.5 and z14 > 0; PULLBACK_UP z65 > 0.5 and z14 ≤ 0;
- DOWN_TREND z65 < −0.5 and z14 < 0; REBOUND_DOWN z65 < −0.5 and z14 ≥ 0; SIDEWAYS |z65| ≤ 0.5.
- Per state: n, mean y_1/y_2/y_5/y_20 with CI, hit rate, P(sign of z65 at t+20 ≠ sign at t) ("trend reversal").
- REBOUND_DOWN answers "medium negative, short positive: bounce or reversal?"; PULLBACK_UP the mirror.
- 130 vs 65 conflict: the four sign states of (logroc130, logroc65), same measures.
- Benchmarks: unconditional mean and up-share of the same rows (always-long).

## 2. Volatility (V)

- **Models:** RW30, EWMA 0.94, GJR-GARCH(1,1) normal QML (monthly expanding refit; first fit after 365 returns for
  BTC as in v1.1, 750 for XAUUSD), HAR-RV (BTC: 15m RV as in v1.1; XAUUSD: hourly BID RV per session). QQQUSDT: RW30
  and EWMA only (GJR and HAR need ≥ 365 returns: BLOCKED). BTC forecasts are read from
  `research/foundation/volatility/output_v1_1/forecasts_BTC.csv` (identical to the calculation layer), not refitted.
- **Targets:** h = 1: r²_{t+1}; h = 2: (r_{t+1} + r_{t+2})². Forecast at h = 2 = 2 × the one-step forecast for every
  model (flat term structure; shortcut, identical for all models, disclosed). BTC secondary target: 15m RV (h = 1).
- **OOS window:** BTC 2022-01-01 → 2025-12-02; XAUUSD 2013-01-01 → 2025-12-02; QQQUSDT every scored day.
- **Comparison:** mean QLIKE (primary) and MSE; DM (Newey–West, 5 lags) one-sided vs RW30; Holm over
  (models − 1) × 2 horizons per asset. Pairwise DM vs EWMA reported descriptively.
- **Selection rule:** the recommended σ model is the lowest mean QLIKE at h = 1 **and** h = 2 among models Holm-better
  than RW30. If its two-sided DM p against a simpler model is ≥ 0.05, the simpler one is recommended
  (order of simplicity: RW30 < EWMA < GJR < HAR). If none beats RW30, RW30 is recommended.
- **Calibration:** mean z², Mincer–Zarnowitz r² = a + b·h (Newey–West), per regime (LOW/NORMAL/HIGH as dashboard).
- **Prediction intervals:** central 50/80/90/95/98 % for the 1- and 2-day return, (i) Normal, (ii) empirical quantiles
  of past standardized residuals (expanding pool of scored days before t, at least 250; FHS). Coverage with Wilson CI
  (N_eff = N / h), Kupiec on the lower 1 % tail.
- **Tail:** lower 1 % VaR exceedance rate and ES ratio (v1.1 functions), Normal and FHS.
- **Reaction lag (descriptive):** event day t when realised RMS of r over t−4..t exceeds 2 × the median of that RMS
  over the previous 250 days; events ≥ 30 days apart. Lag = first k ≥ 1 with σ_{t+k} ≥ ½(σ_{t−4} + RMS_event),
  capped at 30. Median and p75 per model.
- **Stability:** QLIKE gain vs RW30 per calendar year; share of positive years.
- **Usable output:** σ_1d, σ_2d, rv_21, regime, percentile, FHS intervals, and the forecast-uncertainty band = the 10–90 %
  quantiles of realised/forecast |r|/σ over the OOS window.

## 3. Momentum × volatility (I)

- Momentum state from z65: POS > 0.5, NEG < −0.5, WEAK otherwise. Volatility from the EWMA σ (dashboard model):
  RISING if σ_t / σ_{t−5} > 1, else FALLING; HIGH if σ_t is above the median of the previous 730 forecasts (≥ 250),
  else LOW.
- Six states: POS-RISING, POS-FALLING, NEG-RISING, NEG-FALLING, WEAK-LOW, WEAK-HIGH.
- Per state, discovery and validation separately: n, mean y_1/y_2/y_5 with CI, hit rate of the momentum sign (POS/NEG),
  sd, skew, 5 % quantile of y_5, forward 20-day max drawdown of a long from C_t (median, p90).
- **Tests (Holm over 4):**
  - I-1 (h = 1, 2): IC(z65, y_h) in RISING minus FALLING, validation, paired block bootstrap.
  - I-2 (h = 1, 2): the vol direction with the higher discovery hit rate of sign(z65) is fixed in discovery; in
    validation, hit rate on that subset minus hit rate on all rows (bootstrap).
- "Combining improves" only if an I-2 test is Holm-significant with a positive difference. No new strategy is built.

## 4. Monte Carlo A: price paths

From each OOS origin t (§2 window), simulate cumulative log returns over H ∈ {1, 2, 5, 10, 20} steps, 2 000 paths.
Every input uses data ≤ t only.
- **N-EWMA:** iid Normal, σ = EWMA σ_t, constant.
- **T-EWMA:** Student-t scaled to unit variance; ν from the excess kurtosis k of past standardized residuals,
  ν = 4 + 6 / k clipped to [3.5, 60].
- **FHS-EWMA:** bootstrap past standardized residuals (same pool as §2), σ updated along the path by the EWMA
  recursion (keeps volatility clustering and heavy tails).
- **FHS-GJR:** same with the latest GJR refit's parameters (BTC, XAUUSD).
- **SBB:** stationary block bootstrap (mean block 10) of the raw past returns since the first scored day (ignores
  the current σ).
- **Metrics:** pinball loss averaged over q ∈ {0.01, 0.05, 0.1, 0.5, 0.9, 0.95, 0.99} (primary), coverage of the
  central 90 % / 98 % band, lower 1 % / 5 % VaR exceedance, ES ratio at 5 %, PIT KS distance, 20-day max drawdown
  calibration (predicted vs realised P(MDD ≥ 10 %)), touch calibration on closes (predicted vs realised
  P(min close ≤ −2σ√H)). DM on pinball vs N-EWMA at H ∈ {1, 2, 5}, Holm over all those tests.
- Paths use daily closes: touch probabilities on closes are lower bounds of intraday touches.

## 5. Monte Carlo B: trades

Only on real trade records. BTCUSDT: T00101–T00104 (already in T00323, STRATEGY_NOT_VALIDATED). Added: dependence
(Ljung–Box Q(5) on trade R, Wald–Wolfowitz runs test on win/loss), losing-streak distribution under the block-5
bootstrap, P(max drawdown ≥ 20 % / 30 %) at 0.5 % and 1 % risk. QQQUSDT and XAUUSD: no trade records → no trade
Monte Carlo (STRATEGY_NOT_VALIDATED / BLOCKED). No trade is invented and no win rate or R:R is assumed.

## 6. Dashboard status file

`research/phase3/output/dashboard_status.json`, one block per asset: momentum by horizon (roc, z, pct), directional
bias = "NONE (not validated)" unless a §1 cell passes, recommended σ model with σ_1d/σ_2d, rv_21, regime and
percentile, FHS intervals and price ranges at 1 and 2 days (probability bands, never targets), uncertainty band,
validation status per module, data freshness (last close and age in hours), and BLOCKED flags.

## 7. Trial logging and multiple testing

One trial row per asset × module (M, V, I, MCA) and one for MC-B, with params, data hash, costs line ("none: forecast
evaluation, no trades" where true), status and errors. Families are corrected inside each row as declared. Earlier
looks at the same data (T00299–T00324) are counted in the reports.

## 8. QQQUSDT data checks added (no trial)

- Funding per event (fundingTime, rate, rateType), interval histogram, the two Special events: re-read from raw.
- Spread and top-of-book depth: a short sample of the public `/fapi/v1/depth` endpoint (≈ 20 minutes), written to a new
  raw folder; slippage for a 200 USDT order = half spread + book walk.
- Fees: sensitivity over the levels found in the earlier report (0/0.025, 0/0.04, 0.02/0.05, 0.0268/0.0568 % maker/taker),
  all labelled ASSUMED; none is VERIFIED.
- MMR and liquidation: from the exchangeInfo snapshot (maintenance 2.5 %, liquidation fee 1.5 %); distance to
  liquidation per leverage in σ units.
