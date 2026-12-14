# Foundation audit — momentum (Tier 1 Directional Bias, SPEC section 11, C1, RQ-B1/B2/B3)

Written 2026-12-09 ~03:00 UTC, **before any predictive statistic was computed** in this study. Run once by
`python -m research.foundation.momentum.run`; outputs in `research/foundation/momentum/output/`.

## 0. Question and scope

Do the dashboard's four momentum horizons (130 / 65 / 14 / 2 observations) carry information about the next
1 / 5 / 20 observations on the four target assets, on the instrument that would actually be traded? Or are they
only a description of the recent past?

| asset | intended instrument (inference) | reference only (labelled, never validates the intended one) |
|---|---|---|
| BTC | `BTC` = BTCUSDT perp, UTC day | — |
| NQ | `NQ_FUT` = NQ=F, roll sessions NaN | `NQ_CASH` = ^NDX |
| ES | `ES_FUT` = ES=F, roll sessions NaN | `ES_CASH` = ^GSPC |
| GOLD | `GOLD_PERP` = XAUUSDT perp (descriptive only, see §8) | `GOLD_FUT` = GC=F (roll NOT modelled), `GOLD_ETF` = GLD |

Series come only from `research/foundation/series.py` `LOADERS`, with `cut=True` (data after the holdout cutoff
2025-12-03 removed). XAUUSDT exists only after the cutoff (2025-12-11 →); that whole series is post-cutoff data and
is labelled so. BTC 2020 (`data/processed/h1r_pre2021`) is reserved for article 16 and not loaded.

### Prior exploration (disclosed)
`research/momentum_lookback/` (T00299–T00304) already measured these horizons on BTC (2021–2025), ^NDX and ^GSPC
(1999–2025) and pre-1999 NDX/SPX. NQ=F / ES=F track the cash indices with daily return correlation ≈ 0.99. So
**BTC, NQ and ES are not fresh data**: a "confirmation" here is a re-measurement on data whose answer was already
seen, and is weaker than a test on untouched data. GC=F, GLD and XAUUSDT were not used by that study.

## 1. Dashboard computation (documented, not changed)

`lab/live/presession.py` `momentum_panel` (horizons `HORIZONS = {long 130, mid 65, short 14, very_short 2}`):
- series: BTC/GOLD = Binance perp daily closes (UTC day); NQ/ES = Yahoo **cash index** ^NDX / ^GSPC daily
  closes (not futures);
- `roc = C_t / C_{t-n} - 1` by position (n rows back);
- `z = ln(1 + roc) / (sigma * sqrt(k))`, sigma = last value of `sigma_path` (forecast for the next observation
  from returns ≤ t: EWMA 0.94 for BTC; EWMA 0.94 on a session clock for GOLD; GJR-GARCH(1,1) for NQ/ES);
  k = n (GOLD: number of sessions spanned);
- arrow UP / DOWN / FLAT at |z| > 0.5 (`Z_SHOW`, display only); direction = sign(ROC_65);
  bias A / B = `lab/signals/momentum.py` `mtf_direction` (sign of simple ROC).

This study uses one sigma model for all series (EWMA 0.94, §2) so that the measure is the same everywhere; the
sign of z equals the sign of ROC whatever sigma is, so sign-based results apply to the dashboard directly.

## 2. Formulas (fixed)

Let r_t = log return close_{t-1} → close_t from the loader (NaN on roll / post-gap sessions). A row is one
observation of the series: a UTC day for BTC and XAUUSDT, a trading session for futures, cash indices and GLD.
- **ROC_n,t** = sum of valid r over rows t-n+1 … t; NaN if fewer than ceil(0.9 n) are valid (n = 2: both).
  This is a log ROC; on futures it skips roll gaps (roll-adjusted momentum).
- **sigma_t** = sqrt of EWMA variance, λ = 0.94: v_t = λ v_{t-1} + (1-λ) r_t² using returns ≤ t; a NaN return
  leaves v unchanged; start = mean of the first 30 valid r², sigma NaN before. sigma_t is the forecast for t+1
  known at close t.
- **z_n,t** = ROC_n,t / (sigma_t · sqrt(m)), m = number of valid returns in the window.
- **Closed-candle rule:** signal at close t uses rows ≤ t. Outcome **skips one observation**:
  y_h,t = sum of r over rows t+2 … t+1+h (from close t+1 to close t+1+h), NaN if < ceil(0.9 h) valid
  (h = 1: the one return must be valid). Skipping one observation makes the measure implementable for every
  series (decide at close t, trade during t+1); it is conservative for BTC.
- Outcome horizons h ∈ {1, 5, 20} observations. Signal horizons n ∈ {130, 65, 14, 2}.
- Missing data: never filled; the 90 % rule above. Extreme observations: **no winsorising** of signal or outcome.
  Spearman IC is rank-based and so not driven by single extreme days; the sign-slope and the trading rule use raw
  returns.
- Market closures / RQ-B3: horizons count rows of each series, as the dashboard does. 130 BTC rows = 130
  calendar days ≈ 93 weekday sessions; 130 futures rows ≈ 6 calendar months. RQ-B3 is **not** resolved here.

## 3. Predictive measures

- **IC** (primary) = Spearman rank correlation of z_n,t with y_h,t (Pearson correlation of within-segment ranks).
  Spearman of z ≠ Spearman of ROC (sigma varies), so the **ROC IC is reported too** (secondary, not in the family).
- **Inference for IC:** moving-block bootstrap of (rank z, rank y) pairs, B = 2000, seed 20261209, block lengths
  L ∈ {20, 65, 130} rows. Two-sided p = share of |IC* − IC| ≥ |IC|. **Primary p = the largest p over the three
  L** (sensitivity table shows all three). 95 % CI = percentile CI at L = 65.
- **Sign-slope** (secondary): OLS of y on sign(ROC_n) (`research/momentum_lookback/lib.py sign_slope`), spread =
  mean(y | +) − mean(y | −), Newey-West t with lag n + h (both signal and outcome overlap).

## 4. Out-of-sample protocol (no parameter is tuned)

- Fixed chronological split per series: **discovery = first 60 % of the series rows, validation = last 40 %**.
  The split date is printed. Signals near the boundary may use discovery prices (that is fine: nothing is fitted).
- The confirmatory statistic is the IC on **validation**; the discovery IC must have the same sign.
- Walk-forward by calendar year: IC per year (full sample); report the share of years with IC > 0.

## 5. Benchmarks and costs (NET)

Rules use the same timing: position p_t decided at close t is held over return r_{t+2} (one observation skipped).
- **Always-long** (= buy & hold of the continuous series; futures roll gaps excluded): p = 1.
- **Long / flat**: p = 1 if ROC_n > 0 else 0. **Long / short**: p = sign(ROC_n). NaN signal → flat.
- Cost per side, charged on |Δp|; always-long pays entry and exit:
  - BTC: taker fee 0.05 % + slippage 0.01 % = 0.06 % (`lab/backtest/daily.py` CFG; SPEC §4 fee schedule);
    funding: actual `BTCUSDT_funding` events, rate × position, an event at time τ charged to the return whose
    UTC day contains τ (positive rate: longs pay).
  - NQ_FUT / ES_FUT (one micro contract MNQ / MES): commission 0.62 USD / point value (2 / 5) + 1 tick (0.25
    points), converted to a fraction of close_t (`lab/backtest/futures_d1.py` CFG). Each roll / gap session held
    with p ≠ 0 costs one side (≈ one round trip per quarterly roll). No financing (carry is in the futures price;
    the roll gap itself is excluded).
  - NQ_CASH / ES_CASH: the same cost as the futures (proxy), labelled.
  - GOLD_PERP / GOLD_FUT / GOLD_ETF: 0.06 % per side (XAUUSDT schedule). **Funding of XAUUSDT is not modelled →
    NET OF TRADING COSTS ONLY.** GC=F roll gaps are inside returns (not modelled by the loader).
- Report GROSS and NET mean (annualised), Sharpe (√365 for BTC / XAUUSDT, √252 otherwise), on discovery and
  validation, and NET at 2× costs. Annualisation is for reading only.

## 6. Regimes (descriptive, full sample, no Holm)

- Volatility tercile of sigma_t among its own history ≤ t (expanding percentile, ≥ 250 past values): low < 1/3,
  mid, high > 2/3.
- Up / down market: ROC_250,t > 0 / ≤ 0 (90 % valid rule).
- Sub-periods: BTC 2021–2022, 2023–2025; other series 2000–2007, 2008–2015, 2016–2025 (GLD from 2004-11).
- IC of z per regime and sub-period.

## 7. Multiple testing and decision rule

- **Family I (intended instruments):** BTC, NQ_FUT, ES_FUT × 4 n × 3 h = **36 validation ICs**, Holm at 5 %.
- **Family R (references):** NQ_CASH, ES_CASH, GOLD_FUT, GOLD_ETF × 4 × 3 = 48 validation ICs, Holm separately.
  A Family-R result never validates an intended instrument.
- **"Directional signal with demonstrated predictive value"** for asset × n requires, on the intended instrument,
  for at least one h: validation IC > 0 with Holm p < 0.05 (Family I), discovery IC > 0, **and** long / short
  NET mean on validation > 0. A significant **negative** IC is reported as reversal evidence, not as a momentum
  bias. Otherwise: **"descriptive market-state indicator only"**.
- Every other number (ROC IC, sign-slope, regimes, years, references) is descriptive. Any extra look not listed
  here is labelled EXPLORATORY.
- Trials: one `log_trial` row per family (BTC, NQ, ES, GOLD), including failed runs.

## 8. XAUUSDT

~361 returns (2025-12-12 → 2026-12-08), all after the holdout cutoff. Descriptive statistics only (distribution
of ROC and z, last values, full-sample IC shown without inference). Independent windows are counted as
floor(N / n): 2 for n = 130 and 5 for n = 65, so the sample is insufficient. Conclusion fixed in advance:
**NOT VALIDATED**. GC=F / GLD results do not validate XAUUSDT.

## 9. Outputs

`output/summary.json` (all cells), `output/cells.csv` (one row per series × n × h), `output/momentum_stats.csv`
(count, mean, sd, quantiles 1/5/25/50/75/95/99 %, skew, excess kurtosis of ROC and z per series × n),
`output/last_values.csv` (last 20 observations per series × n with dates, ROC, z, sigma).
