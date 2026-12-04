# Module 2 — Statistical exploration

- Data: BTCUSDT 2021-01-01 → 2025-12-02; QQQ 1999-03-10 → 2025-12-02. Holdout (≥ 2025-12-03) removed by `load()`.
- BTC 4h/1d aggregated from 1h (bars missing hours dropped: BTC_1h 43128 bars, BTC_4h 10782 bars, BTC_1d 1797 bars). QQQ uses `close_adj` (split + dividend adjusted).
- Return = log return. Descriptive statistics only, **not** strategy results; not logged to `trials.csv`.
- Config: `{'acf_lags': 48, 'vol_window_days': 30, 'regime_ma': {'ma_long': 200, 'ma_mid': 50, 'slope_n': 20, 'slope_min': 0.01}, 'regime_momentum': {'n': 60, 'thr': 0.1}, 'regime_structure': {'swing_n': 2}}`

## 1. Return distribution

| | BTC_1h | BTC_4h | BTC_1d | QQQ_1d |
|---|---|---|---|---|
| n | 4.313e+04 | 1.078e+04 | 1796 | 6725 |
| mean | 2.657e-05 | 0.0001054 | 0.0006318 | 0.0003966 |
| std | 0.006441 | 0.01281 | 0.03089 | 0.01703 |
| ann_vol | 0.6029 | 0.5994 | 0.5902 | 0.2704 |
| skew | -0.1807 | -0.1281 | -0.105 | 0.006533 |
| excess_kurt | 17.18 | 8.594 | 3.74 | 6.57 |
| jarque_bera | 5.309e+05 | 3.321e+04 | 1050 | 1.21e+04 |
| jb_pvalue | 0 | 0 | 9.796e-229 | 0 |
| hill_alpha | 2.583 | 2.871 | 3.368 | 3.122 |
| min | -0.099 | -0.1098 | -0.1673 | -0.1276 |
| q0.1% | -0.03947 | -0.07605 | -0.1536 | -0.08606 |
| q1% | -0.01943 | -0.03949 | -0.08784 | -0.04923 |
| q99% | 0.01879 | 0.03828 | 0.09262 | 0.04867 |
| q99.9% | 0.03728 | 0.0674 | 0.1178 | 0.09984 |
| max | 0.1193 | 0.1374 | 0.1787 | 0.1557 |
| >3sd_obs | 837 | 223 | 33 | 116 |
| >3sd_normal | 116.4 | 29.11 | 4.849 | 18.16 |
| >4sd_obs | 371 | 84 | 8 | 46 |
| >4sd_normal | 2.732 | 0.6829 | 0.1138 | 0.426 |
| >5sd_obs | 179 | 37 | 3 | 20 |
| >5sd_normal | 0.02472 | 0.006181 | 0.00103 | 0.003855 |

`>ksd_obs` = observed count of |r − mean| > k·std; `>ksd_normal` = expected count if returns were normal. `hill_alpha` = Hill tail index (top 5% of |r|): tail P(|r|>x) ~ x^−α, smaller α = fatter tail; α < 4 means theoretical kurtosis is infinite → sample kurtosis is unstable.

![BTC_1h](fig/dist_BTC_1h.png)
![BTC_4h](fig/dist_BTC_4h.png)
![BTC_1d](fig/dist_BTC_1d.png)
![QQQ_1d](fig/dist_QQQ_1d.png)

## 2. Return autocorrelation and 3. Volatility clustering

| | BTC_1h | BTC_4h | BTC_1d | QQQ_1d |
|---|---|---|---|---|
| acf_r_lag1 | -0.003635 | -0.02849 | -0.03921 | -0.05672 |
| band_standard | 0.009438 | 0.01888 | 0.04625 | 0.0239 |
| band_robust_lag1 | 0.01844 | 0.02859 | 0.06002 | 0.0435 |
| lags outside standard band (/48) | 15 | 11 | 5 | 12 |
| lags outside robust band (/48) | 3 | 4 | 5 | 5 |
| acf_abs_r_lag1 | 0.2812 | 0.2308 | 0.1463 | 0.2958 |
| acf_abs_r_lag48 | 0.1572 | 0.1343 | 0.0902 | 0.216 |

By chance alone ~5% of lags (2.4/48) fall outside a 95% band even with no true autocorrelation. The standard band ±1.96/√n assumes i.i.d.; under volatility clustering only the robust band is valid. A positive, slowly decaying ACF of |r| = volatility clustering.

![BTC_1h](fig/acf_BTC_1h.png)
![BTC_4h](fig/acf_BTC_4h.png)
![BTC_1d](fig/acf_BTC_1d.png)
![QQQ_1d](fig/acf_QQQ_1d.png)

![rolling vol](fig/rolling_vol.png)

## 4. BTC market regimes (D1) — the three Module 3 definitions

### MA (2021-08-08 → 2025-12-02, 1578 days)

| | % of time | spells | mean length (days) | longest | mean r(t+1) % | r(t+1) std % |
|---|---|---|---|---|---|---|
| down | 14.01 | 10 | 22.1 | 85 | -0.1404 | 3.458 |
| pullback_down | 4.436 | 9 | 7.778 | 23 | -0.1652 | 3.033 |
| pullback_up | 16.79 | 35 | 7.571 | 44 | -0.1484 | 2.532 |
| range | 32.07 | 27 | 18.74 | 78 | 0.2695 | 2.948 |
| up | 32.7 | 29 | 17.79 | 73 | 0.03732 | 2.401 |

**Markov chain** (labels from `lab/signals/structure.py`, Module 3)

Transition counts (row = yesterday, column = today):

| | down | pullback_down | pullback_up | range | up |
|---|---|---|---|---|---|
| down | 211 | 9 | 0 | 1 | 0 |
| pullback_down | 7 | 61 | 0 | 2 | 0 |
| pullback_up | 0 | 0 | 230 | 17 | 18 |
| range | 3 | 0 | 12 | 479 | 11 |
| up | 0 | 0 | 23 | 6 | 487 |

P(today | yesterday) %:

| | down | pullback_down | pullback_up | range | up |
|---|---|---|---|---|---|
| down | 95.5 | 4.1 | 0.0 | 0.5 | 0.0 |
| pullback_down | 10.0 | 87.1 | 0.0 | 2.9 | 0.0 |
| pullback_up | 0.0 | 0.0 | 86.8 | 6.4 | 6.8 |
| range | 0.6 | 0.0 | 2.4 | 94.9 | 2.2 |
| up | 0.0 | 0.0 | 4.5 | 1.2 | 94.4 |

Expected dwell time 1/(1−P_ii):

| | P(stay) | 1/(1−P) days | observed mean spell (days) |
|---|---|---|---|
| down | 0.95 | 22.10 | 22.10 |
| pullback_down | 0.87 | 7.78 | 7.78 |
| pullback_up | 0.87 | 7.57 | 7.57 |
| range | 0.95 | 19.42 | 18.74 |
| up | 0.94 | 17.79 | 17.79 |

The last two columns match **by construction**, not as evidence for Markov: P_ii is estimated from those same spells, so 1/(1−P̂) = days / exits ≈ mean spell length (small gap from the unfinished last spell). The real check is the G² test below.


Markov property test (H0: first order suffices, t-2 adds no information): G² = 50.7, df = 26, p = 0.00262, n = 1576 triples.

### Momentum (2021-03-02 → 2025-12-02, 1737 days)

| | % of time | spells | mean length (days) | longest | mean r(t+1) % | r(t+1) std % |
|---|---|---|---|---|---|---|
| down | 27.92 | 37 | 13.11 | 95 | -0.08497 | 3.502 |
| range | 31.38 | 76 | 7.171 | 80 | -0.06684 | 2.665 |
| up | 40.7 | 40 | 17.68 | 99 | 0.1992 | 2.797 |

**Markov chain** (labels from `lab/signals/structure.py`, Module 3)

Transition counts (row = yesterday, column = today):

| | down | range | up |
|---|---|---|---|
| down | 448 | 36 | 0 |
| range | 37 | 469 | 39 |
| up | 0 | 40 | 667 |

P(today | yesterday) %:

| | down | range | up |
|---|---|---|---|
| down | 92.6 | 7.4 | 0.0 |
| range | 6.8 | 86.1 | 7.2 |
| up | 0.0 | 5.7 | 94.3 |

Expected dwell time 1/(1−P_ii):

| | P(stay) | 1/(1−P) days | observed mean spell (days) |
|---|---|---|---|
| down | 0.93 | 13.44 | 13.11 |
| range | 0.86 | 7.17 | 7.17 |
| up | 0.94 | 17.68 | 17.68 |

The last two columns match **by construction**, not as evidence for Markov: P_ii is estimated from those same spells, so 1/(1−P̂) = days / exits ≈ mean spell length (small gap from the unfinished last spell). The real check is the G² test below.


Markov property test (H0: first order suffices, t-2 adds no information): G² = 63.7, df = 6, p = 7.77e-12, n = 1735 triples.

### Structure (2021-01-13 → 2025-12-02, 1785 days)

| | % of time | spells | mean length (days) | longest | mean r(t+1) % | r(t+1) std % |
|---|---|---|---|---|---|---|
| down | 11.71 | 53 | 3.943 | 10 | 0.1571 | 3.066 |
| pullback_down | 16.64 | 63 | 4.714 | 14 | 0.1009 | 3.074 |
| pullback_up | 16.53 | 62 | 4.758 | 17 | 0.1671 | 3.351 |
| range | 38.88 | 119 | 5.832 | 19 | -0.01825 | 3.036 |
| up | 16.25 | 73 | 3.973 | 16 | -0.03503 | 2.785 |

**Markov chain** (labels from `lab/signals/structure.py`, Module 3)

Transition counts (row = yesterday, column = today):

| | down | pullback_down | pullback_up | range | up |
|---|---|---|---|---|---|
| down | 156 | 22 | 0 | 30 | 0 |
| pullback_down | 36 | 234 | 0 | 27 | 0 |
| pullback_up | 0 | 0 | 233 | 23 | 39 |
| range | 17 | 40 | 29 | 575 | 33 |
| up | 0 | 1 | 33 | 39 | 217 |

P(today | yesterday) %:

| | down | pullback_down | pullback_up | range | up |
|---|---|---|---|---|---|
| down | 75.0 | 10.6 | 0.0 | 14.4 | 0.0 |
| pullback_down | 12.1 | 78.8 | 0.0 | 9.1 | 0.0 |
| pullback_up | 0.0 | 0.0 | 79.0 | 7.8 | 13.2 |
| range | 2.4 | 5.8 | 4.2 | 82.9 | 4.8 |
| up | 0.0 | 0.3 | 11.4 | 13.4 | 74.8 |

Expected dwell time 1/(1−P_ii):

| | P(stay) | 1/(1−P) days | observed mean spell (days) |
|---|---|---|---|
| down | 0.75 | 4.00 | 3.94 |
| pullback_down | 0.79 | 4.71 | 4.71 |
| pullback_up | 0.79 | 4.76 | 4.76 |
| range | 0.83 | 5.83 | 5.83 |
| up | 0.75 | 3.97 | 3.97 |

The last two columns match **by construction**, not as evidence for Markov: P_ii is estimated from those same spells, so 1/(1−P̂) = days / exits ≈ mean spell length (small gap from the unfinished last spell). The real check is the G² test below.


Markov property test (H0: first order suffices, t-2 adds no information): G² = 82.1, df = 36, p = 1.87e-05, n = 1783 triples.

### How far the definitions agree (% of days, pullbacks folded into their trend)


Row = MA, column = Momentum (same label on 49% of days):

| | down | range | up |
|---|---|---|---|
| down | 10.6 | 3.3 | 0.1 |
| pullback_down | 1.6 | 1.8 | 1.1 |
| pullback_up | 2.8 | 9.7 | 4.3 |
| range | 11.0 | 9.0 | 12.0 |
| up | 0.0 | 9.6 | 23.1 |

Row = Structure, column = MA (same label on 36% of days):

| | down | pullback_down | pullback_up | range | up |
|---|---|---|---|---|---|
| down | 3.4 | 0.1 | 3.4 | 2.9 | 2.7 |
| pullback_down | 3.0 | 0.1 | 4.4 | 7.0 | 2.5 |
| pullback_up | 2.0 | 1.6 | 1.0 | 6.0 | 6.0 |
| range | 4.4 | 1.5 | 6.6 | 12.2 | 12.7 |
| up | 1.3 | 1.3 | 1.4 | 4.1 | 8.8 |

Row = Structure, column = Momentum (same label on 42% of days):

| | down | range | up |
|---|---|---|---|
| down | 4.2 | 4.9 | 3.1 |
| pullback_down | 5.5 | 7.0 | 4.4 |
| pullback_up | 4.1 | 4.1 | 8.4 |
| range | 9.5 | 13.2 | 14.5 |
| up | 2.7 | 4.1 | 10.2 |

`r(t+1)` is descriptive only: estimated from few spells, days are dependent, no test — **not** evidence of an edge.

![regimes](fig/regimes.png)
