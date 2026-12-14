# Volatility forecasts — what the models are, how they were chosen, how far to trust them (2026-12-09)

Scope: research only; no order, no strategy, no model change. Reuses article 8 and article 15 v2/v3 outputs (no model
re-estimated). One new descriptive evaluation: `research/vol_review_20261209/accuracy.py` →
`research/vol_review_20261209/output/accuracy_20261209.json`, trial **T00305** (strategy `vol_review_20261209`).
Two defects found (section E): one in the dashboard, one in the HAR-RV research code. Each is shown by a strict-xfail test in `tests/test_vol_review_20261209.py`. I did
not fix it, because another agent owns `presession.py`.

Notation: r_t = ln(C_t / C_{t−1}) of daily closes, no demeaning; h_t = variance forecast **for** day t, made at the
close of t−1; σ_t = √h_t. All σ are fractions per observation (BTC: UTC day; NQ/ES: NYSE session; GOLD: Mon–Fri
session), not annualised unless stated.

## A. Models: formula as implemented, parameters, no look-ahead, refit, estimator

The code is in `lab/signals/volatility.py` (V) and the page code in `lab/live/presession.py` (P). Every forecast series
is indexed by the day it forecasts (V:1-2).

| model | formula (as coded) | parameters, meaning, units | forecast for t+1 / why no look-ahead | refit, estimator |
|---|---|---|---|---|
| RW30 | h_{t+1} = (1/30) Σ_{i=0..29} r²_{t−i} — `rw_forecast` V:21-22 (`rolling(30).mean().shift(1)`) | n = 30 observations; h in return² per day | `shift(1)`: the value at t+1 only uses r up to t | none |
| EWMA 0.94 | h_{t+1} = λ h_t + (1−λ) x_t, x = r² (or session variance for GOLD) — `ewma_variance` V:29-37; start h_31 = mean(x_1..x_30) | λ = 0.94 (dimensionless; weight of yesterday's forecast; half-life ln 0.5 / ln 0.94 ≈ 11.2 observations) | h[t+1] uses v[t] (V:36), so the forecast for day t+1 is made at the close of t | fixed λ, no fit. Page: P:43-45, P:76-99 (one NaN slot is added for the next observation, P:98) |
| GARCH(1,1)-N | h_{t+1} = ω + α r²_t + β h_t, ω = (1−α−β)·v̄ — `_garch_path` V:187-193, `fit_garch` V:161-184 | α: reaction to yesterday's shock; β: memory; α+β: persistence; v̄ = mean r² of the training returns (variance target, return² per day); ω in return² per day | the filter runs from the first return. A fit made on day i uses x[:i] only (V:205). Only days in the fit's month are written (V:208-209) | monthly (first trading day), expanding window. Gaussian QML: coarse grid (0.01), then a fine grid (0.001), then pattern search (`grid+pattern-v2`, V:65, V:73-89). Constraints α∈[0,0.3], β≥0.5, α+β<0.999 |
| GJR-GARCH(1,1)-N (page NQ, ES) | h_{t+1} = ω + (α + γ·1[r_t<0]) r²_t + β h_t, ω = (1−α−β−γ/2)·v̄ — V:43-58, V:128-147 | γ: extra reaction to falling days; persistence α+β+γ/2 (γ/2 assumes P(r<0) = ½, V:47); other symbols as GARCH | fit on x[:i] (V:138); filter from t = 0 with the new parameters; out[t] is written only for t ≥ i, before r_t enters (V:143-146). Page: `gjr_path` P:102-125 appends a placeholder 0 return for the next session. The forecast for that session never reads it (test `test_gjr_path_is_the_article15_estimator_and_ignores_future`) | monthly expanding refit, first fit after 750 returns (P:57). Estimator grid (0.02) + fine grid + pattern search. α,γ∈[0,0.3], β≥0.5, α+β+γ/2<0.999 |
| GJR-t | same recursion; log-likelihood standardised Student-t (V:43-58, c(ν) term), ν from {4,…,60} (V:40) | ν: tail thickness of the innovations (degrees of freedom) | as GJR-N | as GJR-N, ν chosen on the grid only (no pattern search over ν) |
| EGARCH(1,1)-N | ln h_{t+1} = (1−β)(ln v̄ + c) + β ln h_t + α(\|z_t\| − √(2/π)) + γ z_t, z_t = r_t/√h_t — V:260-340 | c: shift of the long-run log variance; α: size effect; γ: sign effect (γ<0: falls raise variance; rises may lower it); β: memory. Bounds V:265 | fit on x[:i] (V:330); out[t] is written before z_t is used (V:336-339) | monthly expanding refit; coarse grid + 4-D pattern search (V:292-317) |
| HAR-RV (BTC only) | RV_{t+1} = b0 + b_d RV_t + b_w mean(RV_{t−4..t}) + b_m mean(RV_{t−21..t}); floor 1 % of mean RV — V:213-230; RV = Σ squared 15m log returns per UTC day, ≥ 90 bars (V:15-18) | b: OLS coefficients (dimensionless); RV in return² per day | the training targets end at day i−1 (V:223). Features of day t−1 predict day t (V:227-229) | monthly expanding OLS. **Defect, found while this summary was checked:** `floor = 0.01 * rv.mean()` (V:219) is the mean RV of the whole series, future days included. The floor only acts on a negative or tiny prediction. The prediction itself uses past data only. Measured: the floor never binds in the article 15 BTC forecasts (lowest HAR forecast 2.9e−4 against a floor of 9.7e−6), so no reported result changes. Not fixed here (V is another agent's file); see section E |

Losses and tests: QLIKE x/h − ln(x/h) − 1 (V:233-235, and its constant-free form x/h + ln h in
`research/article15/run.py:57-59`). The Diebold–Mariano test uses a Newey–West variance with 5 lags (V:238-250), with a
Holm correction per asset. The declared decision rule is `run.decide` (run.py:177-191).

Article 8 (BTC/ETH/SOL 2022–2025, estimator grid-v1): only EWMA beat RW30 by the declared rule (Holm p 0.025). HAR had
the best score (0.407) but Holm p 0.08. Article 9 sized momentum with GARCH (grid-v1) and did not beat buy and hold.

## B. Per asset: data, periods, comparison, tails, why chosen

Periods (design E.0, `research/article15/run.py:22-29`). EWMA-opt chooses λ on the train period only. Validation is the
decision period. The test period 2025-12-03 → 2026-12-02 is an **opened holdout**: it was used only for a declared sign
check, so it is not untouched data.

| asset | series used to choose | truth | train | validation (days) | test (days) | page series |
|---|---|---|---|---|---|---|
| BTC | BTCUSDT perp 1d, UTC days | 15m RV | 2021-02 → 2022-12 | 2023-01-01 → 2025-12-02 (1,067) | 365 | **same** (BTCUSDT 1d) |
| NQ | ^NDX cash, Yahoo | r² | 1999-02 → 2009-12 | 2010-01-04 → 2025-12-02 (4,004) | 251 | **same** (^NDX); trades MNQ futures |
| ES | ^GSPC cash, Yahoo | r² | 1999-02 → 2009-12 | same (4,004) | 251 | **same** (^GSPC); trades MES |
| GOLD | **GLD ETF** (NYSE sessions) | r² | 2004-12 → 2012-12 | 2013-01-02 → 2025-12-02 (3,250) | 251 | **different**: XAUUSDT perp, session clock |

Validation QLIKE (lower is better) / MSE of variance ×1e8; Holm p vs EWMA94 (two-sided) and vs RW30 (one-sided).
Source: `research/article15/output/v3/validation_<asset>.csv` and `test_<asset>.csv`.

| asset | RW30 | EWMA94 | GARCH-N | GJR-N | GJR-t | EGARCH-N | HAR-RV | best vs EWMA94: gain, Holm p | test gain vs EWMA94 |
|---|---|---|---|---|---|---|---|---|---|
| BTC | 0.610 / 81.5 | **0.511 / 77.5** | 0.453 / 78.7 | 0.448 / 77.7 | 0.478 / 77.9 | 0.450 / 77.9 | 0.414 / 79.6 | HAR 0.097 [−0.068, 0.262], p 1.0 | HAR +0.029 |
| NQ | 1.644 / 27.1 | 1.594 / 25.1 | 1.563 / 24.1 | **1.529 / 23.3** | 1.532 / 23.4 | 1.528 / 22.9 | — | GJR-N 0.065 [0.039, 0.090], p 2.9e−6 | GJR-N +0.045 |
| ES | 1.749 / 20.7 | 1.679 / 18.6 | 1.631 / 17.1 | **1.588 / 16.4** | 1.593 / 16.6 | 1.586 / 16.3 | — | GJR-N 0.091 [0.048, 0.134], p 1.9e−4 | GJR-N +0.113 |
| GOLD (GLD) | 1.563 / 6.51 | **1.523 / 6.37** | 1.506 / 6.34 | 1.506 / 6.34 | 1.507 / 6.34 | 1.524 / 6.34 | — | GARCH-N 0.017 [0.001, 0.033], p 0.24 | GARCH-N −0.009 |

**Beats RW30 (Holm):**
- BTC: EWMA94 p 0.20 on the RV truth, so no model is shown better than RW30 on RV. With r² as the truth, EWMA94 beats
  RW30 (p 0.014).
- NQ, ES: every model except EWMA-opt beats RW30, p < 1e−6.
- GOLD: every model beats RW30, p ≤ 0.003.

**EGARCH-N vs GJR-N** (`output/v3/egarch_vs_gjr.csv`): the two are tied.
- NQ: gain 0.0017 [−0.010, 0.014], p 0.78.
- ES: gain 0.0020 [−0.015, 0.019], p 0.81.

**Stability across periods:**
- NQ: GJR-N is better than RW30 in 14 of 16 validation years.
- ES: also 14 of 16 years.
- GOLD: GARCH-N is better than RW30 in 12 of 13 years, but worse than EWMA94 on the test year.
- BTC: every model is better than RW30 in 3 of 3 years.
- NQ sensitivity scenarios A/B/C pick GJR-N in all three (review L.2, item 10).
- Parameters:
  - NQ GJR-N latest fit (2026-12-01, 7,019 returns): α 0.0224, β 0.899, γ 0.137, persistence 0.990 (shock half-life
    ≈ 66 sessions).
  - ES: α = 0 (on the bound, in 267 of 300 refits), β 0.888, γ 0.191.
  - BTC GJR-N: β ranges 0.50–0.94 across refits (unstable).
  - BTC GARCH-t: ν = 4 (grid end) in 51 of 59 refits.

**Tail calibration.** Observed frequency divided by the frequency a normal distribution implies
(`output/v2/tail_calibration.json`, validation). The test year comes from T00305.

| asset (page model) | \|r\| > 2.576σ, validation | > 3.291σ, validation | > 2.576σ, test | > 3.291σ, test | Kupiec p (validation) |
|---|---|---|---|---|---|
| BTC (EWMA94) | 3.94× | 10.3× | 3.56× | 8.2× | 3e−13 / 2e−8 |
| NQ (GJR-N) | 1.67× | 5.0× | 1.59× | 8.0× | 9e−5 / 1e−8 |
| ES (GJR-N) | 1.65× | 5.2× | 1.20× | 12.0× (3 days) | 2e−4 / 2e−9 |
| GOLD (EWMA94 on GLD) | 2.52× | 8.6× | 3.19× | 8.0× | 3e−13 / 3e−17 |

Every model fails both tail tests. GJR-N on BTC would cut the 1 % ratio to 1.59×, but it is not the page model.

**Why each page model was chosen:**
- **BTC: EWMA94.** It was kept because no challenger is significant (Holm p 1; 1,067 days are too few). HAR-RV has the
  best score but is not significant. EWMA94 is "validated as the incumbent" only.
- **NQ and ES: GJR-N.** It beats EWMA94 by a large, significant margin on validation and has a positive test gain.
  EGARCH-N ties with it. Keeping GJR-N is an owner decision (2026-12-08), not a test result.
- **GOLD: EWMA94.** No significant winner on GLD.

**GOLD: the series that chose the model is not the series the page uses.** The choice was made on GLD (NYSE closes);
the page runs EWMA94 on XAUUSDT sessions (Saturday and Sunday are added to Monday, `gold_sessions` P:66-73). The page
correctly labels this NOT VALIDATED (P:196-197, P:159-161).

New in T00305: a short descriptive check on XAUUSDT's own history, session clock as the page uses it. It covers 226
complete sessions, 2026-01-23 → 2026-12-04. **This is a SHORT SAMPLE inside the opened period. It is one unadjusted
test, and the same period was already viewed in the gold weekend study (E.3).**

| XAUUSDT | QLIKE EWMA94 / RW30 | gain, DM p (2-sided) | mean truth/h EWMA94 / RW30 | \|r\|>2.576σ count (expected 2.26) | \|r\|>3.291σ count (expected 0.23) | coverage < 1 / 1.96 / 2.576σ (EWMA94) |
|---|---|---|---|---|---|---|
| truth: session Σr² | 1.333 / 1.394 | 0.062, p 0.017 | 1.16 / 1.25 | EWMA94 6 (2.65×), RW30 7 (3.10×) | 3 (13×) both | 72.1 / 94.3 / 97.4 % |
| truth: session 15m RV | 0.291 / 0.357 | 0.066, p 0.022 | 0.93 / 1.02 | | | |

Reading: on XAUUSDT, EWMA94 does better than a 30-day average, which matches GLD. The tails are as bad as on GLD or
worse. No GARCH-family model was evaluated on XAUUSDT (one fit would need more than 750 sessions; the perp has about
260).

## C. "How accurate is the forecast volatility, and how far can I trust it?"

All numbers are for the page model of each asset. They come from the saved out-of-sample forecasts (T00305): for every
day, the forecast was made with earlier data only. Under a normal distribution with the correct σ, |r|/σ would have
p10 0.13, median 0.67 and p90 1.64.

**(1) Current forecast for the next observation.** Source: dashboard run `data/raw/live/presession/20261208_1723/
results.json`, computed 2026-12-08 17:23 UTC; last closed daily bar 2026-12-07 for all four assets.

| asset | model | σ next | annualised | percentile in own last 730 forecasts |
|---|---|---|---|---|
| BTC | EWMA94 | **4.99 % per UTC day** | 95 % (×√365) | 99.5 (HIGH) |
| GOLD | EWMA94 | **1.77 % per session** | 28.6 % (×√260 sessions) | hidden: only 228 < 250 forecasts |
| NQ | GJR-N | **2.47 % per NYSE session** (for 12-08) | 39.2 % (×√252) | 95.3 (HIGH); long-run √v̄ = 1.73 % |
| ES | GJR-N | **1.55 % per NYSE session** (for 12-08) | 24.7 % (×√252) | 93.0 (HIGH); long-run √v̄ = 1.21 % |

I did not re-verify run 1723 independently. The last independently verified run is 20261208_0732 (review J).

**(2)–(4) Accuracy statistics.** Each cell shows validation first, then the test year (opened holdout) after the "|".

| | BTC | NQ | ES | GOLD (GLD) |
|---|---|---|---|---|
| \|r\|/σ p10 / median / p90 | 0.08 / 0.52 / 1.77 \| 0.07 / 0.52 / 1.64 | 0.10 / 0.56 / 1.57 \| 0.12 / 0.65 / 1.68 | 0.09 / 0.57 / 1.55 \| 0.10 / 0.60 / 1.54 | 0.11 / 0.59 / 1.70 \| 0.09 / 0.59 / 1.70 |
| largest \|r\|/σ | 6.8 \| 5.6 | 5.9 \| 6.0 | 7.3 \| 4.6 | 6.4 \| 6.2 |
| weekly realised vol / (σ·√k): p10 / median / p90 (ideal for a normal: k = 7: 0.64 / 0.95 / 1.31; k = 5: 0.57 / 0.93 / 1.36) | 0.52 / 0.86 / 1.62 \| 0.48 / 0.77 / 1.64 | 0.45 / 0.84 / 1.38 \| 0.49 / 0.92 / 1.48 | 0.46 / 0.82 / 1.40 \| 0.48 / 0.89 / 1.34 | 0.51 / 0.88 / 1.54 \| 0.52 / 0.89 / 1.44 |
| weeks with realised > 2× forecast | 4.6 % \| 5.9 % | 2.4 % \| 1.9 % | 3.0 % \| 3.8 % | 3.0 % \| 3.8 % |
| coverage \|r\| < 1σ (nominal 68.3 %) | 75.1 \| 75.9 | 72.5 \| 69.7 | 73.0 \| 71.3 | 71.9 \| 69.3 |
| < 1.96σ (95 %) | 92.1 \| 92.9 | 95.0 \| 93.2 | 95.2 \| 94.8 | 93.5 \| 93.6 |
| < 2.576σ (99 %) | 96.1 \| 96.4 | 98.3 \| 98.4 | 98.4 \| 98.8 | 97.5 \| 96.8 |
| MZ r² = a + b·h: slope b, R² | 0.52, 0.017 \| 0.52, 0.017 | 0.86, 0.195 \| 0.89, 0.107 | 0.85, 0.269 \| 0.98, 0.127 | 0.64, 0.034 \| 0.52, 0.018 |
| mean r² / mean h | 1.01 \| 0.97 | 0.92 \| 1.03 | 0.93 \| 0.97 | 1.01 \| 1.03 |
| corr(log weekly RV, log forecast) | 0.27 \| 0.15 | 0.64 \| 0.60 | 0.66 \| 0.55 | 0.44 \| 0.38 |
| mean r² on the 20 % highest-forecast days ÷ 20 % lowest | 2.3 \| 2.5 | 8.4 \| 3.2 | 10.6 \| 3.1 | 3.8 \| 1.9 |

Additional BTC rows (15m RV as the truth): corr(log daily RV, log forecast) 0.45 \| 0.48; mean RV / mean forecast 1.05
\| 1.01.

GOLD rows on the page's own series (XAUUSDT, 226 sessions): |r|/σ 0.12 / 0.64 / 1.62; coverage 72.1 / 94.3 / 97.4 %;
MZ slope 0.55, R² 0.021.

Note: a daily r² is a very noisy measure of that day's variance, so the low daily R² is expected. The weekly correlation
and the BTC RV correlation are the fairer measures of how well the forecast tracks the level.

**(5) Verdict in plain language:**
- **Level on average: right.**
  - Mean r² / mean forecast is 0.92–1.03 on every asset and in both periods.
  - Mean RV / forecast for BTC is 1.01–1.05.
- **Ranking: real.** Days the model calls stormy are on average 2–3× (BTC, GOLD) to 3–10× (NQ, ES) more volatile than
  days it calls calm. The weekly correlation is 0.55–0.66 for NQ/ES, 0.38–0.44 for GOLD and only 0.15–0.27 for BTC.
- **Single day: unreliable.**
  - On a typical day the move is about half of σ (median |r|/σ 0.52–0.65, below the normal value 0.67).
  - On 1 day in 10 the move is 1.5–1.8σ.
  - Moves beyond 2.58σ happen 1.6× (NQ/ES) to 3.9× (BTC) as often as a normal distribution says.
  - Moves beyond 3.29σ happen 5–12× as often.
  - The worst days were 4.6–7.3σ.
- **A week is no safer.** 2–6 % of weeks move more than 2× σ√k; with a correct normal σ this would almost never happen.
- **BTC specifically:**
  - The slope 0.52 means that after a shock EWMA94 raises σ further than the next days justify (it over-reacts).
  - The current 4.99 % is at the 99.5th percentile, where this bias is largest.
  - Read a very high BTC σ as "very risky", not as an exact number.
- **How far to trust it:** trust it to say whether today is calm, normal or stormy, and to set the rough size of a
  normal day. Do **not** use σ, 2σ or 3σ as a maximum loss, a stop distance that "will not be hit", or a risk limit.
  Plan for single days of 3–5σ, and for 7σ on equity indices.
- **GOLD:** the numbers are borrowed from GLD; XAUUSDT has less than a year of data.

## D. Four different things, kept separate

| | what it is | status in this project |
|---|---|---|
| **Volatility forecast** | σ̂ of the next day's return: how big moves are likely to be, not their direction | validated as a forecast (sections B and C). BTC: incumbent only; GOLD: proxy only |
| **Position sizing** | turning σ̂ into a size (for example, risk ÷ (k·σ̂·price)) | **not validated.** Article 9 (GARCH sizing) did not beat buy and hold. Volatility targeting as a risk control (article 16, H1-R) is preregistered, but its result (E1b) has **not** been computed. A good σ̂ does not make a sizing rule profitable or safe |
| **Directional prediction** | will the price go up or down | σ̂ contains no direction. The page's ln(1+ROC)/(σ√k) arrows are descriptive. Momentum lookbacks were not shown to predict BTC (T00299–T00304) |
| **Risk limit** | the most you accept losing | must come from fixed account rules (capital, leverage, stop by structure), not from σ̂. The tails above show why: σ̂ is not a maximum |

## E. Defects found (reported to the lead, not fixed)

**E.1 GOLD σ on weekend and Monday runs treats an incomplete Monday session as complete.** `sigma_path` (P:80-84) groups
Saturday and Sunday into Monday's session, so the variance of the session in progress is fed into EWMA as one finished
observation. The shown σ̂ is then the forecast for **Tuesday** instead of the Monday session to come.

When it happens: the page is run on Saturday or Sunday, or on Monday before 24:00 UTC (closed UTC days end on Saturday
or Sunday). The 24/7 perp keeps trading through the weekend.

Why it matters:
- Article 15 E.3 scored complete sessions only, so on these runs the page does not run the studied method.
- Effect on σ̂: the weekend carries about 4.7 % of weekly XAUUSDT variance, so the partial Monday is small and σ̂ falls by
  up to about √0.94 ≈ 3 %, labelled as the next session.
- `momentum_panel` k (P:210) also counts the partial session.

Test: `tests/test_vol_review_20261209.py::test_gold_sigma_on_a_weekend_is_the_forecast_for_the_coming_monday_session`
(xfail strict, XFAIL as expected). A fix is for the owner of `presession.py`: drop a last session that is not complete,
in the same way `gold_weekend` does in `research/article15/run.py:239`.

**E.2 HAR-RV floor uses the full-sample mean (look-ahead in code, no effect on results).** `har_forecast` sets
`floor = 0.01 * rv.mean()` (V:219), the mean of the whole series including future days. This breaks the no-look-ahead
rule in principle: later data can raise an earlier forecast. In practice it never binds in the article 15 BTC forecasts
(lowest HAR forecast 2.9e−4 against a floor of 9.7e−6). Test: `test_har_forecast_floor_uses_no_future_data` (xfail
strict). Fix for the owner of `volatility.py`: use the mean of the training targets (`train.y.mean()`).

Both tests fail on their asserts when run with `--runxfail`.

**Status update (lead, 2026-12-09):**
- E.1 is FIXED. The fix is in `presession.sigma_path`, plus the same defect found in the independent verifier
  (`verify_dashboard.gold_session_variance`). The failing outputs are in
  `research/logs/gold_sigma_weekend_before_fix_20261209.txt`. The tests are
  `test_gold_sigma_on_a_weekend_is_the_forecast_for_the_coming_monday_session` and
  `tests/test_verify_dashboard.py::test_gold_session_variance_drops_an_incomplete_monday_session`.
- E.2 is NOT fixed. `lab/signals/volatility.py` is pinned by SHA256 in the article 16 preregistration (§12), so
  editing it would break the freeze. It needs an owner decision. The defect has no effect on any result.

## F. Not validated

- BTC: no model is significantly better than EWMA94, and EWMA94 does not beat RW30 on RV after Holm (p 0.20).
- GOLD: no model was chosen on XAUUSDT. The XAUUSDT check is short-sample, inside the opened period and descriptive.
- Tails: they fail on every asset and model, so no σ-multiple is a probability statement.
- No untouched holdout remains for these choices. The test year is opened. New data after 2026-12-02 is needed, for
  example to re-test EGARCH-N against GJR-N.
- Futures vs cash: NQ/ES σ̂ is measured on ^NDX/^GSPC closes; MNQ/MES settlement-to-settlement moves were not evaluated.
- Articles 8, 9 and 12 used the older grid-v1 GARCH estimator and were not re-run.
- Multi-day σ√k for GJR ignores mean reversion (the k-step GJR forecast drifts toward v̄). The weekly ratios above use
  σ√k as the page does.
- HAR-RV (BTC research only): its forecast floor uses the mean RV of the whole series, a future leak in the code
  (section E.2). It changed no article 15 BTC forecast.
