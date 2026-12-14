# Monte Carlo barrier-hit (first-passage) probabilities for BTC perps: why FHS overstates touches, and fixes

Problem recap (from the assignment, owner's own measurement, 2022-2025, origins 07:00/13:00 UTC): FHS with EWMA-updated variance gets end-point 90% bands right (89-92% coverage) but overstates P(touch +/-1 sigma within h) by about 12-14 pp from 24h on (e.g. 120h: sim 57% vs real 45%). The 98% band at 120h has too few tail outcomes (95.2% coverage, Kupiec p = 0.004). Touches are measured on 15m closes in both sim and real.

## Q1. Theory: for a given terminal distribution, what path properties change the barrier-crossing probability?

### Takeaway
Discrete monitoring cannot explain the gap, because sim and real are both measured on 15m closes. The likeliest main cause is the shape of the h-horizon distribution. The sim aggregates i.i.d. residuals with slowly moving EWMA variance, so by the CLT it becomes close to normal at 24-120h. Real BTC returns stay peaked and fat-tailed at those horizons (a mixture across volatility regimes). A peaked, fat-tailed distribution has less probability mass beyond 1 sigma, so it touches 1 sigma less often, even though its 90% quantile is almost the same as the normal one. Mild short-horizon mean reversion (variance ratio < 1) adds a smaller effect at 1-4h. The lack of mean reversion in the EWMA variance (it is IGARCH) distorts results conditional on the starting volatility.

### Cited Findings
- Broadie-Glasserman-Kou (1997, Mathematical Finance 7(4):325-349). A barrier monitored at discrete times spaced Delta t apart can be priced with the continuous-monitoring formula once the barrier is shifted away from the start by a factor exp(beta*sigma*sqrt(Delta t)), with beta = -zeta(1/2)/sqrt(2*pi) ≈ 0.5826. Discrete monitoring therefore touches less often than continuous monitoring. — [EconPapers record](https://econpapers.repec.org/RePEc:bla:mathfi:v:7:y:1997:i:4:p:325-349); [Howison & Steinberg, Oxford](https://people.maths.ox.ac.uk/howison/papers/discbarrier.pdf)
- The same correction carries over to jump-diffusion models (Dia & Lamberton). — [core.ac.uk](https://core.ac.uk/download/48350773.pdf)
- Lo-MacKinlay variance-ratio test: under a random walk, the variance of q-period returns is q times the one-period variance, so VR(q) = 1. — [Lo & MacKinlay 1988, RFS 1(1):41-66, MIT page](https://web.mit.edu/Alo/www/Papers/lo-mackinlay-88.html); [NBER w2168](https://nber.org/papers/w2168)
- EWMA (RiskMetrics) is a special case of IGARCH(1,1), which is a GARCH(1,1) with alpha + beta = 1. It "has neither variance nor mean-reversion", so it may be unsuitable for long-horizon forecasting, and its decay should depend on the horizon. RiskMetrics itself recommends lambda = 0.97 for one-month forecasts, against 0.94 for daily. — [arXiv 2105.14382](https://pdf.arxiv.org/pdf/2105.14382)
- In integrated models the mean-reverting term is missing, "so the long-term mean volatility depends on the initial conditions". GARCH(1,1) and IGARCH fail to reproduce the power-law decay of volatility autocorrelation. — [arXiv physics/0603024](https://arxiv.org/pdf/physics/0603024)
- RiskMetrics multi-period forecasts made with the square-root-of-time rule lose quality as the number of periods grows. — [arXiv cond-mat/0103107](https://arxiv.org/pdf/cond-mat/0103107)
- Pritsker (FEDS 2001-27; JBF 2006). FHS is "promising" but needs refinement, including the choice of historical sample length. In his preliminary finding, 2 years of daily data may not contain enough extreme outliers to compute a 10-day 1% VaR with FHS. This is the same kind of tail undercoverage as the owner's 98% band at 120h. — [Federal Reserve](https://www.federalreserve.gov/econres/feds/the-hidden-dangers-of-historical-simulation.htm); [paper PDF](https://federalreserve.gov/Pubs/feds/2001/200127/200127pap.pdf)
- FHS original: GARCH-filtered historical simulation, which resamples standardized residuals and rescales them with the current conditional volatility. — [Barone-Adesi, Giannopoulos & Vosper 1999, J. Futures Markets 19(5):583-602](https://ideas.repec.org/a/wly/jfutmk/v19y1999i5p583-602.html)

### Inferences
These are my derivations and standard results. They are not taken from a single source and should be checked numerically on the owner's data.
- **Reflection principle (driftless Brownian motion):** P(max over [0,h] >= b) = 2*P(S_h >= b). The touch probability is therefore pinned to the terminal tail mass beyond the barrier, not to the 90% quantile. For a normal distribution, P(|Z| > 1) = 0.317, so a two-sided touch of 1 sigma under continuous monitoring is roughly 0.55-0.63. Discrete monitoring and two-sided overlap reduce this, which fits the sim's 57% at 120h.
- **Shape explains the coverage paradox:**
  - For a Laplace (double-exponential) distribution with the same standard deviation, P(|X| > 1 sigma) = exp(-sqrt 2) = 0.243, against 0.317 for the normal. The ratio is 0.77, close to the observed real/sim ratio at 120h (45/57 = 0.79).
  - The two-sided 90% half-width is 1.628 sigma for Laplace and 1.645 sigma for the normal, almost identical. A 90% coverage test cannot tell the two shapes apart.
  - At 98% the half-widths are 2.77 sigma (Laplace) and 2.33 sigma (normal). A near-normal sim should then show too few tail outcomes at 98%, which is exactly the Kupiec failure.
  - This is consistent with "the sim's h-horizon distribution is too normal": too much mass in the 1-2 sigma shoulders, too little in the center and the far tails. This hypothesis comes first.
- **Why the sim becomes too normal:** with lambda = 0.94 per day, the per-15m decay is about 0.94^(1/96) ≈ 0.99936. Each simulated shock moves the variance very little, so the sim's volatility-of-volatility over 1-5 days is much smaller than BTC's real regime shifts (jumps, liquidation cascades, weekend lulls). Summing about 480 i.i.d. residuals then brings the distribution close to normal. Real BTC keeps a variance mixture at that horizon, and a mixture of normals is leptokurtic.
- **Effect of stochastic volatility:** for a fixed terminal variance, more variance dispersion across paths makes the terminal distribution more peaked and fat-tailed. That *lowers* P(|S_h| > 1 sigma) and therefore the touch probability. So the sim has too little stochastic volatility, not too much. A stronger EWMA feedback is not the fix, because it would also remove mean reversion (see below).
- **Lack of mean reversion in EWMA (integrated variance):** E[v_{t+k}] = v_t, so a high-volatility origin stays high on average in the sim, while in reality it decays toward the long-run level. A low-volatility origin works the other way. Pooled coverage can look right while conditional coverage is wrong in opposite directions. Coverage and touch rates should be checked by origin-volatility tercile.
- **Serial correlation and variance ratio < 1:**
  - With lag-1 autocorrelation rho, VR(q) ≈ 1 + 2*rho for small rho.
  - For a fixed one-step variance, negative rho lowers the variance at horizon h and the running maximum. Real paths then touch less than an i.i.d. sim built from the same 15m variance.
  - For a fixed *terminal* variance, mean reversion makes the path rougher (more variance inside the path than at the endpoint), which raises touches. The sign of the net effect therefore depends on how sigma in "+/-1 sigma" is defined. If it is the model's sqrt(sum of 15m variances), the i.i.d. sim overstates both the dispersion and the touches.
  - With rho around -0.02 to -0.05, VR ≈ 0.90-0.96 and the sigma ratio ≈ 0.95-0.98, a few pp of touch at most. Plausible for part of the 4h gap (40 vs 33), not enough for 12-14 pp at 24-120h.
- **Discretisation:** for touches checked on 15m closes against a 24h-sigma barrier, the BGK shift is 0.5826 × sqrt(1/96) ≈ 0.06 sigma_24h. It matters only when comparing close-based with wick-based or continuous touches. The owner monitors closes in both arms, so this is not the cause. If the live tool is used with real stop orders, which fire on wicks or the mark price, *real* touch rates will be higher than close-based rates. Measure on the 15m high/low, or mark-price klines, in both arms.
- **Diagnostic that separates the causes:** for each h and each side, compute R = P(touch b) / P(S_h beyond b), in both sim and real.
  - If R is similar and only P(S_h beyond 1 sigma) differs, the cause is the terminal shape (mixture or tails).
  - If R differs, the cause is the path dependence (autocorrelation or intra-horizon volatility dynamics).
  - Also compare the kurtosis of the standardized h-horizon returns S_h/sigma_h, sim against real.

### Gaps
- No source directly proves "an IGARCH-updated FHS overstates the long-horizon touch probability". This is derived above and needs the owner's numerical check.
- How sigma is defined in the owner's "+/-1 sigma" (model forecast vs realized) was not given. The sign of the autocorrelation effect depends on it.

## Q2. Empirical evidence on BTC intraday autocorrelation, variance ratios and short-horizon mean reversion

### Takeaway
Several studies find small but significant negative autocorrelation (reversal) at 10m-4h horizons for BTC. Over several hours there is weak persistence (H > 0.5), and the effect has weakened over time. The magnitudes are small, and the cost-adjusted edge is below fees. I found no paper that reports intraday Lo-MacKinlay variance ratios for BTC perps over 2021-2025.

### Cited Findings
- De Nicola (Ledger, 2021) finds significant negative first-order autocorrelation of BTC returns at 1h, 2h and 4h horizons ("systematic mean reversion"). Larger moves are followed by stronger reversals. The author attributes this to overreaction and leveraged liquidation cascades. The data appear to be 1-minute exchange data; a secondary summary puts the sample at about 2015-2018, which I did not confirm on the page. No coefficient values appear in the abstract. — [Ledger article](https://ledger.pitt.edu/ojs/ledger/article/view/213)
- Tang et al. (arXiv 2402.11930, 2024/25) use 10-minute BTC/USD data from Reuters, in two periods: Apr 2019 to Dec 2020 and Jan 2021 to May 2022.
  - Autocorrelation is negative at short lags (anti-correlation), oscillating around zero between about 30 and 200 minutes.
  - The Hurst exponent is below 0.5 at short intervals (0.415 for P1, about 0.48 for P2), so short-horizon anti-persistence weakens over time. It is above 0.5 (0.61-0.65) at longer intervals up to about 5h, which means trending.
  - The paper gives inconsistent H values for P2 (0.486 vs 0.465). — [arXiv HTML](https://arxiv.org/html/2402.11930v2)
- Kitron & Wengrowicz (arXiv 2608.21888, Aug 2026), on 183 Binance pairs vs 187 US stocks and ETFs at a 15-minute horizon, 2021 onward:
  - 90% of Binance pairs show significant directional reversal, against 2.7% of equities.
  - Lag-1 autocorrelation is "near zero on the major coins".
  - The gross edge is about 1.3 bp per trade, below a 5 bp round-trip cost.
  - This is a preprint, not peer reviewed. — [arXiv abs](https://arxiv.org/abs/2608.21888)
- Corbet & Katsiampa (2018) report asymmetric mean reversion in BTC at minute, hourly, daily and weekly frequencies (Jun 2010 to Feb 2018), per a search-result summary; I did not read the full text. — [SHU repository](https://shura.shu.ac.uk/23470/1/Asymmetric_Mean_Reversion_of_Bitcoin_Price_Returns.pdf)
- On daily data, variance-ratio results for BTC are mixed, and that paper concludes the market is near-efficient. — [Scientific Reports 2023](https://www.nature.com/articles/s41598-023-31618-4.pdf)

### Inferences
- The owner's own observation (slight negative 15m autocorrelation, mild mean reversion over 1-4h) is consistent with the literature, which also describes the effect as small and fading. It can explain part of the 1-4h touch gap, not the 24-120h gap.
- The evidence for H > 0.5 at several hours (Tang et al.) means the VR curve may not stay below 1 out to 24h. Estimate VR(q) for q = 4, 16, 96 and 480 on the owner's own 15m data, by year, before choosing a block length.

### Gaps
- I found no peer-reviewed intraday variance-ratio estimates for Binance BTCUSDT perps over 2022-2025 with numbers that could be cited.
- The De Nicola sample period was not visible on the abstract page.

## Q3. Fixes: block bootstrap, mean-reverting variance, empirical touch tables, recalibration, high/low data

### Takeaway
In order of robustness for a solo tool:
1. An empirical, volatility-normalized touch table built walk-forward from the owner's own history. It is non-parametric and directly measures the target quantity.
2. Optionally, isotonic recalibration of the FHS probabilities, fitted on past origins only.
3. Model fixes inside the simulation: a GARCH with mean reversion instead of the EWMA recursion, plus a stationary block bootstrap of the residuals. These are more work and only fix the mechanisms they target.

Whichever is chosen, measure touches on high/low (or mark price) if the tool is used for real stops.

### Cited Findings
- Stationary bootstrap (Politis & Romano 1994, JASA 89(428):1303-1313). It resamples blocks of random, geometrically distributed length, so the resampled series is stationary (the moving-block bootstrap is not), and it is consistent for weakly dependent data. — [UCY record](https://gnosis.library.ucy.ac.cy/handle/7/57533)
- Automatic block-length selection (Politis & White 2004, Econometric Reviews 23(1):53-70) uses flat-top lag-window spectral estimation. Patton, Politis & White (2009) corrected the stationary-bootstrap constant (D_SB = 2 g(0)^2), and the corrected selector performs better. Corrected MATLAB code and an R port are available. — [Correction PDF](https://public.econ.duke.edu/~ap172/Patton_Politis_White_2009.pdf); [IDEAS 2004](https://ideas.repec.org/a/taf/emetrv/v23y2004i1p53-70.html); [R code](https://public.econ.duke.edu/~ap172/ppw.R.txt)
- EWMA/IGARCH has no mean reversion. A GARCH(1,1) with alpha + beta < 1 reverts to the long-run variance. RiskMetrics uses a higher lambda for longer horizons. — [arXiv 2105.14382](https://pdf.arxiv.org/pdf/2105.14382)
- Pritsker: FHS needs care in choosing the historical sample length and may lack extreme outliers for multi-day tails. Relevant to drawing from only 365 days of residuals. — [Fed paper](https://federalreserve.gov/Pubs/feds/2001/200127/200127pap.pdf)
- Recalibration (Niculescu-Mizil & Caruana, ICML 2005) compared Platt scaling (a sigmoid) and isotonic regression (monotone, non-parametric) for correcting biased probabilities. Both improve calibration; isotonic regression is more flexible but needs more data. — [mlanthology](https://mlanthology.org/icml/2005/niculescumizil2005icml-predicting); [scikit-learn calibration docs](https://scikit-learn.org/0.23/modules/calibration.html)
- BGK correction, for converting between close-monitored and continuous or wick-monitored touch probabilities: shift the barrier by 0.5826 × sigma × sqrt(Delta t). — [Howison & Steinberg](https://people.maths.ox.ac.uk/howison/papers/discbarrier.pdf)

### Inferences
- **Fix A, empirical touch table (recommended first):**
  - At each historical origin t (07:00 and 13:00 UTC), compute sigma_h(t) from data up to and including t only, for example sqrt(sum of EWMA x periodicity forecasts).
  - Record whether the 15m path, using high/low or closes to match the live tool, touched +k*sigma_h or -k*sigma_h within h, and which side it touched first.
  - Estimate P(touch | k, h, vol-regime bucket) from an *expanding window of origins whose full horizon ended before t*. This purge stops overlapping outcomes from leaking.
  - It captures autocorrelation, vol-of-vol, regime shape, jumps and wick behaviour automatically. There is no simulation and the code is short.
  - Cost: small samples. 2022-2025 gives about 2,900 origins, but at h = 120h the effective number of independent outcomes is about 4 × 365 / 5 ≈ 290. The standard error on p ≈ 0.45 is then about 3 pp, wider again per vol bucket. Use at most 3 regime buckets (terciles of sigma_t relative to its 1-year median).
- **Fix B, isotonic or Platt recalibration of the FHS output:** fit a map from p_sim to observed touch frequency on past origins only (walk-forward), and apply it to new origins. It is simple and keeps the FHS machinery. It fixes the average bias but not condition-specific errors unless volatility regime is added as a feature. With only about 300 effective outcomes per horizon, Platt (2 parameters) is safer than isotonic.
- **Fix C, model fixes:**
  - (i) Replace the EWMA recursion inside the paths with a GARCH(1,1) or GJR model with alpha + beta < 1, fitted on the training window. This fixes the conditional bias from high- or low-volatility origins.
  - (ii) Draw residual blocks with the stationary bootstrap (mean block length from Politis-White, probably a few hours of 15m bars). This preserves short-lag reversal.
  - (iii) Draw residuals from a longer window than 365 days, or add a regime or jump component. This fattens the tails at 98%.
  - Neither (i) nor (ii) alone is guaranteed to cut the 24-120h overstatement if the cause is the missing cross-day vol-of-vol. Validate each change separately against the R-ratio and kurtosis diagnostics in Q1.
- **High/low:** if stops are wick- or mark-price-triggered (the project's EXECUTION REALISM rule), touches must be measured on 15m high/low (mark-price klines if available) in both arms. Close-based results understate real stop hits, by about the BGK margin plus intra-bar jumps.

### Gaps
- I found no published head-to-head comparison of these fixes for crypto barrier-touch forecasting. Which one wins on Brier score must be tested on the owner's data.
- Whether Binance mark-price 15m klines exist for the full 2022-2025 period was not checked here.

## Q4. How to validate barrier and touch probabilities (calibration, Brier, reliability)

### Takeaway
Treat each (origin, k, h, side) as a binary probability forecast. Score it with the Brier score, a strictly proper rule, and its calibration/refinement decomposition. Plot reliability diagrams, comparing binned predicted p with observed frequency. Compare models on Brier differences with confidence intervals that respect overlapping horizons.

### Cited Findings
- Proper scoring rules (Gneiting & Raftery 2007, JASA) assess calibration and sharpness together, and a strictly proper rule is optimized only by the true distribution. The Brier score (p - y)^2 is strictly proper for binary events. — [Gneiting & Raftery PDF](https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jrssb.pdf); [tech report](https://apps.dtic.mil/sti/pdfs/ADA454828.pdf)
- The Brier score decomposes into calibration and refinement components; refinement is related to discrimination (AUROC). — [arXiv 2203.07835](https://arxiv.org/pdf/2203.07835)
- Gneiting, Balabdaoui & Raftery (2007) propose PIT histograms and marginal calibration plots for probabilistic forecasts. A PIT histogram also checks the full h-horizon distribution, which is a stronger test than 90%/98% coverage alone. (Per a search summary; I did not read the paper.) — [DTIC](https://apps.dtic.mil/sti/pdfs/ADA459827.pdf)
- When evaluating forecasts of extreme events, conditioning on outcomes biases the comparison ("forecaster's dilemma"); use proper scores on all cases. — [arXiv 1512.09244](https://arxiv.org/pdf/1512.09244)

### Inferences
Recommended protocol, with no look-ahead:
1. Freeze the evaluation window, use 2022-2025 only, and do not use the holdout, per CLAUDE.md rule 9.
2. Walk forward. At origin t, every model input (the residual pool, GARCH parameters, the empirical table, the recalibration map) uses only data whose outcomes are fully known by t, which means purging origins whose horizon has not ended.
3. For each model (current FHS, FHS + Platt, empirical table, FHS with GARCH and block bootstrap), compute:
   - the Brier score per h and its decomposition;
   - a reliability diagram with about 5-10 bins;
   - the mean predicted vs observed touch rate per vol tercile;
   - the PIT histogram of terminal returns.
4. Compare models on the per-origin Brier difference, using a stationary-bootstrap or HAC (Diebold-Mariano style) confidence interval, because 120h outcomes from twice-daily origins overlap heavily.
5. Log every variant as a trial in research/trials.csv, which counts toward multiple testing.
- Accept a model only if it beats the current FHS on Brier at 24h, 72h and 120h with a CI excluding zero. Its reliability curve must lie within the binomial bands, and its 98% Kupiec test must not reject.

### Gaps
- I did not find a documented validation method from a commercial risk vendor specific to barrier-touch probabilities. The calibration-scoring approach above is the standard one from the forecasting literature.

## Recommendation summary (owner's tool)
1. First run the diagnostics on existing outputs, which needs no new model: the R-ratio (touch / terminal exceedance) and the kurtosis of S_h/sigma_h, sim vs real, plus coverage and touch rates by origin-volatility tercile. These show whether the cause is shape, path, or conditional variance.
2. Simplest robust fix: a walk-forward empirical touch table normalized by the forecast sigma_h, with 3 volatility buckets and high/low-based touches. Use FHS only for the end-point bands, where it already passes at 90%.
3. If FHS must stay as the single engine, add Platt recalibration per horizon, fitted walk-forward, and replace the EWMA recursion with a mean-reverting GARCH. Add the stationary block bootstrap only if the R-ratio shows a path effect.
4. Judge the result with the Brier score, reliability diagrams and Kupiec at 98%, with overlap-robust CIs, never on the holdout.
