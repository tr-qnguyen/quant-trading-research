# Momentum & volatility closeout — Milestones A (Calculation Ready) and B (Research Validated), 2026-12-09

Scope: momentum and volatility only, for BTC, GOLD, NQ, ES. Earlier audits are not overwritten. This document builds
on `REPORT.md`, `NQ_ES_DATA_OPTIONS.md`, and the `momentum/` and `volatility/` folders.

Purpose × level statuses: `READINESS_MATRIX.md`.

Nothing in this task did any of the following:
- placed an order;
- created an account;
- bought data;
- registered a scheduled task or started a background collector;
- committed to git;
- changed a frozen file. Article 16 v1.1 and all six of its hashes are unchanged; E1b was not run.

## 1. Status: 8 asset × module pairs

| asset (intended instrument) | module | Milestone A | Milestone B | key evidence |
|---|---|---|---|---|
| BTC (BTCUSDT perp) | momentum | **DONE** | **NOT VALIDATED, underpowered** | 12 cells, validation n 698–717, best IC +0.079 [−0.20, 0.24] (14 → 20), every Holm p = 1.0; hit rate below the share of up days in 11 of 12 cells (65 → 20: 0.546 vs 0.529); cannot exclude IC < 0.10 at h = 1 (< 0.5 at h = 20); trial T00319 |
| BTC | volatility (EWMA 0.94) | **DONE** | **NOT VALIDATED** (for sizing and stop buffers) | beats RW30 (QLIKE +0.076, Holm p 0.003), but σ is too low: mean z² 1.156 [1.00, 1.32]; 1 % VaR breached on 2.37 % of days; ES ratio 1.20 [1.08, 1.34]; trial T00315 |
| NQ (NQ=F futures) | momentum | **DONE** | **NOT VALIDATED** | the only Holm-significant cell is 14 → 1, IC −0.069 (Holm p 0.036, Holm over these 36 tests only): **reversal**, discovery IC −0.002; 0 positive validation ICs; trial T00320 |
| NQ | volatility (GJR-N) | **DONE** | **VALIDATED for daily σ** (reused segment, tails under-stated) | QLIKE +0.129, Holm p 4.8e-8; mean z² 0.969 [0.91, 1.04]; 1 % VaR breached on 2.19 %; ES ratio 1.14 [1.08, 1.20]; trial T00316 |
| ES (ES=F futures) | momentum | **DONE** | **NOT VALIDATED** | all 12 validation ICs negative (−0.019 to −0.140); lowest Holm p 0.105 (14 → 1, IC −0.062); trial T00321 |
| ES | volatility (GJR-N) | **DONE** | **VALIDATED for daily σ** (same caveats) | QLIKE +0.186, Holm p 1.1e-7; mean z² 0.988 [0.92, 1.06]; 1 % VaR breached on 2.06 %; ES ratio 1.22 [1.14, 1.30]; trial T00317 |
| GOLD (XAUUSDT perp) | momentum | **DONE** (every row flagged as opened-holdout data) | **BLOCKED** | 362 rows, about 143 validation rows, all after the cutoff: no clean or sufficient sample; GLD/GC=F not transferred; trial T00322 |
| GOLD | volatility (EWMA 0.94, session clock) | **DONE** (flagged) | **BLOCKED** | 227 sessions < 500 declared minimum, all in the opened holdout; mean z² 1.14 [0.76, 1.45]; trial T00318 |

Label rule (one definition for both documents): a status is the rule declared in `design_v1_1.md` §4. Where that rule
says NOT VALIDATED but the validation sample cannot detect the effect size of interest, the label gets the suffix
"underpowered". INCONCLUSIVE in `READINESS_MATRIX.md` means exactly this case.

NQ/ES volatility "VALIDATED" is on the same 2010–2025 window on which GJR-N was chosen (article 15, T00290–T00294),
so it is a confirmation on reused data, not a fresh test.

Notes on the momentum statuses:
- **NOT VALIDATED** means the declared rule (positive validation IC, Holm p < 0.05 over 36 tests, positive discovery
  IC, NET long/short > 0) was not met. It does **not** prove the absence of a small effect. With the validation
  sample, the smallest IC detectable at 80 % power is:
  - NQ/ES h = 1: 0.056 (0.081 with Holm over 36);
  - BTC h = 1: about 0.10;
  - h = 20: 0.25 or more.

  Smaller effects can be neither confirmed nor excluded (§5).
- On NQ/ES, **the point estimates are mostly negative**, so the data lean against, not toward, momentum at these
  horizons. Part of the negative ICs at n = 65–130 is the overlap bias measured in `momentum/null_check.py` (T00310).

## 2. Milestone A — calculation

### 2.1 Definitions (A1)

| item | definition |
|---|---|
| return | r_t = ln(C_t / C_{t−1}), close-to-close of consecutive **valid** rows of one instrument. NaN when the previous close is missing, on a futures roll session, the session after a roll, or a session failing the cash cross-check (§3.1). Never filled. |
| ROC_n,t | Σ r over rows t−n+1 … t; NaN if fewer than ⌈0.9·n⌉ returns are valid. n = 130 / 65 / 14 / 2 **rows**: calendar days for BTC and XAUUSDT (24/7), sessions for NQ/ES/GLD/GC=F. The difference is an open research question (RQ-B3); the dashboard uses the same convention. Unit: log return. |
| z_n,t | ROC_n,t / (σ_t · √m), with σ_t the EWMA(0.94) of returns ≤ t (start: mean of the first 30 r²), and m the number of valid returns in the window. Unit: standard deviations. Sign(z) = sign(ROC). |
| σ forecast | variance forecast for observation t+1, known at the close of t (`available_at` < `close_time` is tested). BTC: EWMA 0.94 of daily r². GOLD (XAUUSDT): EWMA 0.94 of session sums of r², with Saturday and Sunday folded into Monday (dashboard session clock). NQ/ES: GJR-GARCH(1,1), normal QML, variance targeting, refit on the first session of each month on an expanding window, first fit after 750 returns (`lab.signals.volatility.garch_family_forecast`). Unit: daily (session) sd of log return. |
| dashboard | `lab/live/presession.py` computes NQ/ES momentum and σ on ^NDX/^GSPC **cash** (labelled as cash). The calculation layer's NQ_FUT/ES_FUT rows therefore differ from the dashboard (roll exclusion, 17:00 vs 16:00 close). |
| annualisation | σ_ann = σ_daily · √P, with P = 365 (BTC), 252 (NQ, ES, GLD, GC=F, XAUUSDT sessions). |
| realised volatility | rv_21 = √(mean r² over the last 21 valid observations ≤ t). Looks back; known at the close of t. Never used as a forecast. |
| timestamps | `close_time` = UTC end of the observation: BTC/XAUUSDT 00:00 UTC of the next day; NQ=F/ES=F/GC=F 17:00 New York (CME session close, DST-aware); ^NDX/^GSPC/GLD 16:00 New York. |
| unclosed bars | dropped by the loaders: Binance/Yahoo bars whose close time is after the raw file's fetch time (file mtime, a documented shortcut). |
| futures roll | Yahoo NQ=F/ES=F are front-month continuous and not back-adjusted. The return of the expiry session (last session on or before the third Friday, so holiday expiries are included) and of the next session is excluded. GC=F roll is **not** modelled (reference only). |
| corporate actions | GLD: Yahoo dividend/split-adjusted close. Indices and futures: none. |
| holdout | every instrument with pre-cutoff data is cut at 2025-12-03 00:00 UTC. XAUUSDT exists only after the cutoff; its rows carry `data_quality = ok_post_cutoff_opened_holdout`. |

### 2.2 Output (A3)

- `python -m research.foundation.calculate` writes `research/foundation/output/calc/indicators.parquet` (one long
  table), `latest.csv` and `loader_notes.json`.
- Schema: `asset, instrument_key, instrument, source, role, timeframe, close_time, available_at, indicator, parameter,
  value, unit, periods_per_year, data_quality`.
- Rows: 8 series.
  - Targets: BTC, NQ_FUT, ES_FUT, GOLD_PERP.
  - Labelled references: NQ_CASH, ES_CASH, GOLD_ETF, GOLD_FUT. Their `role` column says "reference: cash index, not
    futures" or "proxy: …, not XAUUSDT".
- The forecasts in the calculation layer are **identical** (max relative difference 0.0) to the research forecasts of
  `volatility/run_v1_1.py` for BTC (1,766 days), NQ_FUT (5,355) and ES_FUT (5,375).

### 2.3 Data validation (A2): what changed today

| item | evidence | action |
|---|---|---|
| Yahoo NQ=F 2000–2001 bad rows (REPORT S5) | Per-year futures–cash return correlation (0.94 NQ 2000, ≥ 0.96 after). Lag-±1 correlations about 0, so there is no date shift. Large gaps are isolated: 2000-11-29 (−4.2 % vs −0.7 %), 2000-11-30 (0.0 vs −3.8 %, stale), 2000-12-08 / 12-11 (+2.6 / +8.5 % vs +6.3 / +2.6 %). The 117 NQ (30 ES) days with gap > 1 % cluster in 2000–02 and 2008 (crisis; the futures close 1 h after cash). | New rule `series.reference_flags`: exclude a futures return if |r_fut − r_cash| > 3 %, or if the futures close is unchanged while the cash index moved > 0.5 %. The return after a stale close is also excluded, because it spans two sessions (counter-review). Excludes NQ 9 sessions, ES 2, all before 2010, so outside every validation segment. Cash is never substituted for a price. Test first. |
| Holiday-expiry rolls, unclosed bar, cash cut, GOLD post-cutoff flag (REPORT S1–S4) | — | fixed earlier today, tested |
| Yahoo continuous 1h in roll weeks | On 2025-09-16, NQ=F 1h flips between two contracts every hour (≈ 250 pt jumps, 15 hours > 40 bp off), found by the Dukascopy comparison | Recorded. No hourly loader exists yet; any hourly study must drop roll-week hours or use single contracts. |
| Dukascopy USATECHIDXUSD / USA500IDXUSD | §6 | decoder, loader, tests; partial audit |
| Yahoo intraday forward collector | §6 | built, tested, one manual pull |
| NQ/ES z₁₄ availability | Every expiry blanks two returns, and the 90 % rule needs 13 of 14 valid returns. So futures z/ROC at n = 14 is NaN for about 13 sessions after each quarterly expiry (20.6 % of NQ_FUT sessions since 2010; n = 2: 4.9 %; cash: 0 %). The n = 14 validation cells therefore use a calendar-selected sample (val n 1,942 vs 2,462). ^NDX 14 → 1 on the full sample gives IC −0.058, so the reversal is not created by this. | Disclosed. A roll-aware validity rule or back-adjusted roll returns is an owner decision; not changed here. |
| ES=F 2008-03-25 return exactly 0.0 | cash moved −0.1 %, below the stale threshold | kept (threshold declared before looking at its effect) |

Remaining data limits that cannot be fixed with current data:
- Yahoo is the only source for NQ=F/ES=F/GC=F, so settlement is unverified.
- 24 / 10 / 441 invalid-OHLC daily rows (closes kept; OHLC ranges are not used here).
- XAUUSDT is one year long, all of it after the cutoff.

## 3. Milestone B — methods

Common to both modules:
- Designs written before running: `momentum/design_v1_1.md` and `volatility/design_v1_1.md`.
- Changes from v1.0: the loader fixes only, plus the added measures below. Horizons, formulas, splits and decision
  rules are unchanged.
- Runs: `momentum/run_v1_1.py` and `volatility/run_v1_1.py`, run once each, exit 0, trials **T00315–T00322**.
- **Data classes:**
  - (a) exploratory / contaminated: every pre-cutoff period of BTC, ^NDX/^GSPC, and via correlation NQ=F/ES=F,
    explored in T00299–T00310;
  - (b) the v1.0 validation segments, **reused**, so not fresh out-of-sample;
  - (c) opened holdout ≥ 2025-12-03, never used as clean out-of-sample (XAUUSDT lives only there);
  - (d) forward data: none yet. The collector starts it.

**Momentum:**
- Target: y_h,t = log return from close t+1 to close t+1+h, for h = 1 / 5 / 20. The one-day skip is conservative;
  the no-skip ICs differ by ≤ 0.021.
- Split: first 60 % discovery, last 40 % validation (NQ/ES split at 2015-10-19; BTC at 2023-12-16).
- Measures:
  - Spearman IC with block-bootstrap CI;
  - Holm over 36 tests on the traded instruments;
  - hit rate vs the share of up days (Wilson CI);
  - conditional mean return after ROC > 0 vs ROC < 0 (bootstrap CI, Cohen's d);
  - rolling origin: each calendar year after a 5-year burn-in, compared with a shuffled-return null IC that corrects
    the overlap bias;
  - sensitivity (z vs ROC, skip vs no skip);
  - regimes (volatility terciles from past data, up/down market, sub-periods).
- Benchmarks: always-long (no signal) and TSMOM-252 (sign of the 252-day return).
- Costs: NET with the project cost config (perp taker 0.05 % + 0.01 % slippage per side, with funding for BTC; MNQ/MES
  commission + 1 tick).

**Volatility:**
- Models: RW30 benchmark, EWMA 0.94, GJR-N, EGARCH-N, and HAR-RV (BTC, 15m RV).
- Segments: in-sample (NQ/ES 1999–2009) and validation (NQ/ES 2010-01-04 → 2025-12-02; BTC 2022-01-01 → 2025-12-02).
- Loss and comparison: QLIKE (primary) and MSE; Diebold–Mariano with Newey–West (5 lags) and Holm over 6 primary
  tests; secondary challenger family.
- Calibration: mean z² with CI, Mincer–Zarnowitz, and by regime.
- Tails:
  - VaR 1 % / 5 % exceedances with Kupiec and Christoffersen tests (Holm over a 24-test VaR family);
  - Expected Shortfall ratio (realised mean loss beyond VaR ÷ model ES) with bootstrap CI, and Acerbi–Szekely Z2;
  - 0.1 % z quantiles.
- Parameter stability: persistence α + β + γ/2 per monthly refit.

## 4. Milestone B — results

### 4.1 Momentum, validation segment (full table: `momentum/output_v1_1/cells_v1_1.csv`)

| series | n | h | val n | IC [95 % CI] | p | Holm p | hit rate vs up share | mean after ROC>0 − ROC<0, bp [CI] | L/S NET Sharpe vs always-long |
|---|---|---|---|---|---|---|---|---|---|
| BTC | 65 | 20 | 698 | +0.052 [−0.24, 0.21] | 0.66 | 1.0 | 0.546 vs 0.529 | +343 [−304, +743] | +0.45 vs 0.63 |
| BTC | 14 | 20 | 698 | +0.079 [−0.20, 0.24] | 0.53 | 1.0 | 0.500 vs 0.529 | +128 [−320, +474] | −0.34 vs 0.63 |
| BTC | 130 | 20 | 698 | −0.202 [−0.58, 0.05] | 0.39 | 1.0 | 0.453 vs 0.529 | −249 [−883, +281] | −0.43 vs 0.63 |
| NQ_FUT | 14 | 1 | 1,942 | −0.069 [−0.11, −0.03] | 0.001 | **0.036** | 0.509 vs 0.563 | −7.2 [−20.0, +4.7] | −0.10 vs 0.73 |
| NQ_FUT | 130 | 1 | 2,462 | −0.014 [−0.05, 0.02] | 0.46 | 1.0 | 0.558 vs 0.560 | +6.3 [−7.8, +19.3] | +0.65 vs 0.73 |
| NQ_FUT | 65 | 20 | 2,523 | −0.110 [−0.25, 0.02] | 0.13 | 1.0 | 0.611 vs 0.676 | −45 [−277, +174] | +0.17 vs 0.73 |
| ES_FUT | 14 | 1 | 1,942 | −0.062 [−0.10, −0.02] | 0.003 | 0.105 | 0.511 vs 0.544 | −6.6 [−17.7, +6.1] | −0.15 vs 0.69 |
| ES_FUT | 130 | 5 | 2,286 | −0.092 [−0.17, −0.03] | 0.018 | 0.59 | 0.590 vs 0.619 | −11 [−72, +41] | +0.33 vs 0.69 |
| ES_FUT | 2 | 5 | 2,160 | −0.061 [−0.10, −0.02] | 0.004 | 0.15 | 0.521 vs 0.620 | −18 [−36, +0.3] | −0.07 vs 0.69 |
| GOLD_PERP | all | — | 124–143 | — | invalid at this size | — | — | — | BLOCKED |

- Rolling origin (NQ/ES, 20 years): the share of years whose IC beats the shuffled null is 10–40 %, binomial p
  0.87–1.0. Not one cell shows persistent positive skill.
- TSMOM-252 NET Sharpe in validation: BTC 0.61, NQ 0.62, ES 0.16, against always-long 0.63 / 0.73 / 0.69. The simple
  momentum benchmark does not beat holding either.
- Sensitivity: skip vs no-skip changes ICs by ≤ 0.021; z vs raw ROC by ≤ 0.049 (BTC 0.049, ES 0.045, NQ 0.041). No
  sign or verdict changes.
- Rolling-origin caveat: the test counts years whose IC beats the shuffled-null **mean** against Binomial(0.5); the
  median is the correct reference. Results are far from significance, so nothing changes.
- References (not transferred): GOLD_FUT rolling-origin binomial p 0.021 (outside any family, roll not modelled).
  ^NDX/^GSPC behave like the futures.

### 4.2 Volatility, validation segment (`volatility/output_v1_1/metrics_v1_1.json`)

| instrument (model) | n | QLIKE gain vs RW30, Holm p | mean z² [CI] | 1 % VaR rate [Wilson CI], Kupiec p | 5 % VaR rate | ES ratio at 1 % [CI] | z 0.1 % quantile | status |
|---|---|---|---|---|---|---|---|---|
| BTC (EWMA94) | 1,432 | +0.076, 2.7e-3 | 1.156 [1.00, 1.32] | 2.37 % [1.70, 3.30], 9.0e-6 | 5.52 % | 1.20 [1.08, 1.34] | −5.07 | NOT VALIDATED |
| NQ_FUT (GJR-N) | 3,875 | +0.129, 4.8e-8 | 0.969 [0.91, 1.04] | 2.19 % [1.78, 2.70], 1.1e-10 | 5.34 % | 1.14 [1.08, 1.20] | −4.78 | VALIDATED for daily σ |
| ES_FUT (GJR-N) | 3,875 | +0.186, 1.1e-7 | 0.988 [0.92, 1.06] | 2.06 % [1.66, 2.56], 5.7e-9 | 5.08 % | 1.22 [1.14, 1.30] | −5.12 | VALIDATED for daily σ |
| NQ / ES as deployed (cash-fitted GJR → futures returns) | 3,872 | +0.128 / +0.184 | 0.951 / 0.984 | 2.07 % / 2.14 % | — | — | — | VALIDATED; indistinguishable from futures-fitted (Holm p 1.0) |
| GOLD_PERP (EWMA94, sessions) | 227 | +0.054, 0.020 | 1.14 [0.76, 1.45] | 2.2 % [0.9, 5.1], 0.12 | 6.17 % | 1.18 [0.97, 1.53] | — | BLOCKED |

Tail and calibration findings:
- **Every model under-states extreme moves.** The 1 % VaR is breached about twice as often as nominal, Holm-significant
  for all instruments with enough data. Losses beyond it are 14–22 % larger than the model's ES. Acerbi–Szekely Z2 is
  −1.49 to −1.86 (p < 2e-4: 0 of 5,000 simulations). The 0.1 % z quantile is −4.8 to −5.1 against −3.09 under a Normal.
- **5 % VaR is calibrated** (5.1–5.5 %, Kupiec p ≥ 0.33).
- Breaches do not cluster (Christoffersen p 0.11–0.83).
- **By regime:**
  - σ is too low after calm periods (LOW-regime mean z²: BTC 1.35, NQ 1.07, ES 1.10);
  - σ is too high after turbulent ones (HIGH: 0.79 / 0.84 / 0.86).
- **Parameter stability (persistence α + β + γ/2):**
  - NQ GJR: 0.986–0.999 (mean 0.993; half-life about 97 days);
  - ES GJR: 0.981–0.996 (half-life about 54 days);
  - BTC GJR is unstable (0.60–0.98), but it is a challenger, not the dashboard model.
- Challengers: none beats the dashboard model on QLIKE; EWMA 0.94 is significantly worse than GJR on NQ/ES.
- **BTC challengers, descriptive (not a declared decision):** GJR-N and HAR-RV have a calibrated 1 % tail (1.14 %,
  Kupiec p about 0.6 in the LOW regime; z 0.1 % quantile −3.8), but σ that is too high on average (mean z² 0.80 / 0.83)
  and no QLIKE gain over EWMA (Holm p 1.0 / 0.28). The BTC GJR parameters are unstable. This is a candidate for a
  separately declared BTC risk-model test. The model is not switched on the basis of this run.
- In-sample 2003–2009 (descriptive): mean z² 0.95 / 0.96; 1 % tail breached on 1.4–1.6 % of days.
- **Use:** σ is a risk estimate of the typical next move. It is not a maximum loss. For stop buffers or tail limits,
  scale by the empirical tail ratios above (or use the empirical z quantiles), not by Normal multiples.

## 5. Sample-size claims (B1 audit, `sample_size_audit.py` → `output/sample_size_audit_output.txt`)

- **"31–87 years"** is `sample_size.n_needed`: years = ((z_{0.975} + z_{0.80}) / SR_annual)².
  - SR 0.5 → 31.4 years; SR 0.3 → **87.2** years (87.1 elsewhere was a rounding slip). With Holm over 36 tests:
    65.2 and 181.2 years.
  - It is the sample for a t-test of a rule's **mean return (Sharpe)** with i.i.d. returns. It is **not** the sample
    for a directional predictive signal.
- **Directional (IC) test:** n = ((z_a + z_b) / atanh(IC))² + 3 independent observations, with N_eff = N/h for
  overlapping h-day outcomes.
  - IC 0.05 needs 3,137 (12.9 years of NQ/ES daily data at h = 1; 64.6 years at h = 5; 258 at h = 20).
  - IC 0.10 needs 783.
  - With the data available: the minimum detectable IC at h = 1 is 0.036 on the full NQ/ES sample and 0.056 on the
    validation segment.
- So "momentum NQ/ES needs 31–87 years" is true only for proving a single-rule Sharpe of 0.3–0.5. A directional IC of
  ≥ 0.06 at the 1-day horizon **is** testable on the existing validation data, and was tested: not found. Longer
  horizons need far more data because the outcomes overlap.
- **Erratum to `NQ_ES_DATA_OPTIONS.md` §1:** the squared-return ACF at lag 20 does **not** support "about one bear
  market every 5 years".
  - It measures volatility clustering on a 1–2 month scale: half-life 30 (NQ), 14 (ES), 2 (BTC) lags; the geometric
    fit gives 31 / 23.5 / 10.
  - The ACF at about 5 years is ≈ −0.02.
  - The bear count is a separate empirical count (symmetric 20 % filters, now on **close prices**). The earlier count
    used a return-cumulated index with zeroed roll returns, which invented an ES "2024" bear (price fall only −18.5 %).
    Corrected counts: NQ_FUT 12 episodes, ES_FUT 9, ^NDX 13, ^GSPC 6. The futures–cash gap on ES (2011, 2018 counted
    on futures only) shows the count is sensitive to the 20 % threshold and to roll jumps in unadjusted prices.
    Episodes cluster in 2000–02 and 2008–09.
  - "Fewer independent regimes" is a statement about those counts, not about the ACF.

## 6. Data infrastructure added (supporting A2)

- **Dukascopy** (`research/foundation/dukascopy.py`, audit `dukascopy_audit.py` → `output/dukascopy_audit_output.txt`).
  Partial: 9 monthly hourly files.
  - The free datafeed returned HTTP 429. The alternative it points to is a requester-pays S3 bucket (needs a paid AWS
    account), so it was not used.
  - Format verified: LZMA, 24-byte records open/close/low/high/volume, price ÷ 1000. The feed fills empty hours with
    flat zero-volume bars; the loader drops them.
  - Findings:
    - CFD vs ^NDX 16:00 close: ±7 bp, daily return correlation 0.9996 (84 days).
    - vs NQ=F 1h: correlation 0.9994 in cash hours and 0.9888 overnight once Yahoo's roll-week contract flips are
      removed.
    - Spread about 0.5 bp (Nasdaq-100) and 0.7 bp (S&P 500).
    - Hours: CME Globex hours in 2025–26, but only 02:00–17:00 New York in 2016.
    - The basis to futures shrinks toward expiry (+84 → +12 bp).
  - It tracks the **cash index**, not futures.
  - History back to at least 2006 at daily level; the **hourly history is not verified**.
  - Verdict: usable only as a labelled cash-index proxy (hourly volatility, price structure). Never for futures
    execution, roll or volume.
- **Yahoo forward collector** (`lab/data/yahoo_collect.py`):
  - Coverage: NQ=F/ES=F/MNQ=F/MES=F plus the front and next contracts; 1h / 15m / 5m / 1m.
  - Safety: exclusive-create raw files with a manifest (fetch time, sha256); the merge drops bars not closed at fetch
    time, keeps the first-seen OHLC and logs revisions without applying them.
  - One manual pull today: 84/84 HTTP 200, 48 stores, 0 revisions; 13,717 1h bars equal yesterday's file.
  - Not scheduled.

## 7. Multiple testing: total exposure of these questions

The Holm corrections above cover one run's family only. The same questions were touched by:
- T00299–T00303: 220 exploratory momentum cells;
- T00304: 10 confirmatory tests on 1950–98 data. The 5 → 5 reversal tests C1/C2 failed (Holm 0.38 / 0.44); NDX 130 → 20
  reversal passed (Holm 0.035);
- v1.0 (T00306–T00313) and v1.1 (T00315–T00322): 96 momentum cells each, plus the overlap null check (T00310);
- article 15 (T00290–T00294): selected GJR-N for NQ/ES on the 2010–2025 window used here.

So the single Holm-significant momentum cell (NQ 14 → 1 reversal) is one of several hundred looks at the same data,
with a discovery IC of −0.002. It is not evidence of a usable reversal effect.

## 8. Counter-review (independent subagent, read-only) and actions

No BLOCKER. Findings and what was done:

| # | severity | finding | action |
|---|---|---|---|
| 1 | MAJOR | sensitivity claim "≤ 0.01" was false (real: ≤ 0.049) | corrected (§3, §4.1) |
| 2 | MAJOR | NQ/ES z₁₄ NaN 20.6 % of sessions after expiries; undisclosed calendar-selected sample | disclosed (§2.3); rule change left to the owner |
| 3 | MAJOR | INCONCLUSIVE defined differently in matrix and design; BTC is underpowered | one definition (§1); BTC labelled "NOT VALIDATED, underpowered" |
| 4 | MAJOR | collector could freeze a bar Yahoo had not finished (data lag about 10 min) | `CLOSED_MARGIN` 30 min, test first; store rebuilt from raw (old store kept as `data/processed/yahoo_collect_pre_margin_20261209/`); 1h bar counts unchanged |
| 5 | MINOR | bear count used zeroed roll returns (ES "2024" artifact) | counted on close prices, test first; audit rerun (§5) |
| 6 | MINOR | BTC hit-rate claim wrong for one cell | corrected (§1) |
| 7 | MINOR | the return after a stale close was kept | also excluded, test first; NQ 6 → 9, ES 1 → 2 sessions, all pre-2010; calc output rebuilt |
| 8 | MINOR | total multiple testing not disclosed; vol window = model-selection window | §7 and §1 |
| 9 | MINOR | rolling-origin compares to null mean, not median | disclosed (§4.1) |
| 10 | MINOR | matrix cites wrong section; Z2 p = 0 from 0/5000 sims; data hash covers raw files only | fixed; Z2 p reported as "< 2e-4 (0/5000)"; hash limit noted in §9 |
| 11 | MINOR | dashboard uses ^NDX/^GSPC cash, not futures | disclosed (§2.1) |

The v1.1 trials (T00315–T00322) ran before fixes 5 and 7. Fix 7 changes three pre-2010 returns, which sit in the GJR
expanding fit window but in no validation sample. The trials were not rerun (that would add trials for a cosmetic
change).

## 9. Fixes, tests and results

- Fixed today, each with a test written first:
  - `series.roll_flags` (holiday expiries);
  - `series.futures_daily` / `gold_etf` (unclosed bar);
  - `series.cash_index` (cut);
  - `series.xauusdt_perp` (post-cutoff flag);
  - `series.reference_flags` (bad futures rows, new rule).
- Calculation layer: one bug found while writing it (realised volatility carried the forecast's availability time,
  one bar early). Fixed before any output was used; tests now enforce `available_at`.
- Mutation check: a one-bar look-ahead injected into ROC is caught by `test_no_value_changes_when_later_data_is_removed`.
- New or extended tests:
  - `test_foundation_series.py` (10);
  - `test_foundation_calculate.py` (14): synthetic formulas, boundaries, missing data, look-ahead, determinism,
    saved-output reproduction, an independent GJR refit;
  - `test_foundation_momentum.py` and `test_foundation_volatility.py` (28);
  - `test_foundation_dukascopy.py` (6);
  - `test_yahoo_collect.py` (8);
  - `test_foundation_sample_size.py` (5).
- Full-suite result after the counter-review fixes and the calc rebuild: **446 passed, 2 xfailed** (`pytest -q`, 4 min 54 s).

## 10. Limits that current data cannot remove

- No clean out-of-sample data for BTC, NQ or ES: every pre-cutoff period has been explored, and the holdout was opened.
  The first clean data is what the forward collector gathers from 2026-12-09 on.
- XAUUSDT: one year, all inside the opened holdout. GOLD stays BLOCKED for L3 until about 500 sessions exist after a
  declared start: roughly 2028-12 if counted from today, or earlier if the owner declares the existing year
  exploratory and the rest as fresh.
- NQ/ES futures: single unofficial source; settlement unverified; no intraday history beyond 60 days (5m/15m) or about
  2 years (1h).
- Momentum effects below the minimum detectable IC (§5) can be neither confirmed nor excluded with any data in the
  project.
- Tail calibration at 0.1 % needs about 32 years per asset (sample_size.py) and is out of reach.
- The trial data hash covers raw files only, not loader code: v1.0 and v1.1 trials show the same hash although loaders
  changed. The loader version is identified by the design document and the run date.

## 11. Blockers that need the owner (manual action)

1. **Forward collection:** run `.venv/Scripts/python.exe -m lab.data.yahoo_collect --pull` then `--merge` at least
   weekly (1m needs < 8 days between pulls), or allow a Task Scheduler entry. This is the only source of clean future
   data.
2. **Dukascopy history:** the download is throttled (HTTP 429). Resume manually when the limit clears:
   `.venv/Scripts/python.exe -c "from research.foundation import dukascopy as dk; dk.download()"`
   It resumes and never overwrites; about 830 files, roughly 10 hours. Then rerun `dukascopy_audit`. The datafeed
   terms could not be read: www.dukascopy.com is DNS-blocked on this machine; check the DNS filter.
3. **GOLD:** decide whether the existing XAUUSDT year is declared exploratory, so that validation can start on data
   collected after a fixed date.
4. **Article 16:** review `research/article16_preregistration.md` and sign `research/article16/SIGNOFF.md` if you
   accept v1.1. Not signed; E1b not run.

## 12. Re-run commands

```
.venv/Scripts/python.exe -m research.foundation.calculate                 # Milestone A output (~26 min, GJR refits)
.venv/Scripts/python.exe -m pytest -q tests/test_foundation_series.py tests/test_foundation_calculate.py tests/test_foundation_momentum.py tests/test_foundation_volatility.py tests/test_foundation_dukascopy.py tests/test_yahoo_collect.py tests/test_foundation_sample_size.py
.venv/Scripts/python.exe -m research.foundation.sample_size_audit
.venv/Scripts/python.exe -m research.foundation.dukascopy_audit
# research evaluation: each run LOGS NEW TRIALS; run only for a declared reason
.venv/Scripts/python.exe -m research.foundation.momentum.run_v1_1
.venv/Scripts/python.exe -m research.foundation.volatility.run_v1_1
.venv/Scripts/python.exe -m pytest -q                                      # full suite (~10 min)
```

---

## 9. Mission closeout: L3 and Monte Carlo (2026-12-09)

- **Scope:**
  - BTC, NQ and ES only;
  - GOLD is frozen as history, with nothing deleted;
  - no automation of order flow, heatmap or liquidity.
- **Monte Carlo:**
  - built in `lab/validation/montecarlo.py` (G1 iid / block bootstrap with cost stress; G2 regime-conditional,
    with regimes known at signal time);
  - 8 tests, all on synthetic data, which checks the software only;
  - run on the real trade records T00101–T00112, logged as trial T00323;
  - report in `research/montecarlo/REPORT.md`.
- **Momentum results:**
  - no momentum variant has mean net R significantly above 0 after Holm correction across 12 variants;
  - doubling the costs raises P(final loss) by 7–31 percentage points;
  - trade-level ES5 is between −1.14 R and −1.80 R;
  - max drawdown p99 is 21–55 % at 1 % risk;
  - results depend strongly on regime: losses come from down-trend regimes. This split was exploratory, made after
    seeing the trades.
- **Volatility:**
  - NQ and ES keep L2 VALIDATED for daily σ (reused segment);
  - L3 is INCONCLUSIVE until data after 2026-12-09 (forward collection) gives fresh out-of-sample data and XM CFD
    costs exist.
- **Status:** see the matrix in `READINESS_MATRIX.md`, section "Scope update". No cell is L3 VALIDATED. The Monte
  Carlo status is ENGINE_READY — STRATEGY_NOT_VALIDATED.
- **Known defect carried forward:** the NQ/ES trade records T00105–T00112 were generated before the futures
  reference-check fix. Re-running them is cheap, but it adds trials, so it is an owner decision.

## 10. Scope revision 2 (2026-12-09 evening)

- **BTCUSDT:** nothing re-run. No data or code changed for BTC since T00315, T00319 and T00323, which remain the
  evidence.
- **QQQUSDT:**
  - new loader `QQQ_PERP` and audit, trial T00324, report `research/qqqusdt/REPORT.md`;
  - listed 2026-04-06, so there are 245 daily returns, all after the cutoff;
  - L1 READY; L2 and L3 BLOCKED by sample size;
  - no NQ result is transferred.
- **Monte Carlo:** applicable to BTCUSDT only (real trade records). For QQQUSDT it is BLOCKED: there are no trade
  records, the fee tier is unverified, and funding needs per-event times.
- **GOLD (XAUUSD Dukascopy):** recovery is PARTIAL (`research/gold/XAUUSD_RECOVERY.md`).
- **ES:** paused.
- **Dashboard:** `lab/live/presession.py` now shows QQQUSDT. NQ and ES panels are unchanged, pending an owner
  decision.
- **Tests:**
  - full suite 456 passed, 2 xfailed;
  - the later Dukascopy timeout fix and the GOLD-audit test add 2 tests; `tests/test_foundation_dukascopy.py`
    has 8 passed.
