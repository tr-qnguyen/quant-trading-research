# Research article 8 — forecasting tomorrow's volatility

## Question

Do EWMA, GARCH(1,1) or HAR-RV forecast the next day's variance better than the simple 30-day average?

## Method

Declared before any forecast was computed: `research/article8_design.md`. Data: BTCUSDT, ETHUSDT, SOLUSDT daily, 2021-01-01 → 2025-12-02 (holdout excluded); forecasts evaluated from 2022-01-01. Truth = realized variance from M15 returns. Loss QLIKE (lower = better); Diebold–Mariano vs RW30, Newey–West 5 lags, one-sided; Holm over 3 models on BTC.

## Result

| coin, model | days | mean QLIKE | MSE (×1e8) | |r| > 2σ̂ share | QLIKE gain vs RW30 | DM stat | p | p Holm (BTC) |
|---|---|---|---|---|---|---|---|---|
| BTCUSDT RW30 | 1.4e+03 | 0.589 | 117 | 0.0749 | nan | nan | nan | nan |
| BTCUSDT EWMA | 1.4e+03 | 0.492 | 105 | 0.0707 | 0.097 | 2.39 | 0.0084 | 0.0252 |
| BTCUSDT GARCH | 1.4e+03 | 0.466 | 111 | 0.0457 | 0.123 | 1.16 | 0.123 | 0.123 |
| BTCUSDT HAR | 1.4e+03 | 0.407 | 98.2 | 0.0528 | 0.182 | 1.74 | 0.0409 | 0.0818 |
| ETHUSDT RW30 | 1.4e+03 | 0.684 | 379 | 0.0728 | nan | nan | nan | nan |
| ETHUSDT EWMA | 1.4e+03 | 0.486 | 343 | 0.0735 | 0.198 | 1.41 | 0.0797 | nan |
| ETHUSDT GARCH | 1.4e+03 | 0.421 | 339 | 0.0478 | 0.263 | 1.16 | 0.123 | nan |
| ETHUSDT HAR | 1.4e+03 | 0.361 | 304 | 0.0521 | 0.324 | 1.34 | 0.0908 | nan |
| SOLUSDT RW30 | 1.4e+03 | 0.511 | 7.75e+03 | 0.0671 | nan | nan | nan | nan |
| SOLUSDT EWMA | 1.4e+03 | 0.406 | 6.9e+03 | 0.0621 | 0.105 | 3.58 | 0.000171 | nan |
| SOLUSDT GARCH | 1.4e+03 | 0.339 | 5.63e+03 | 0.0307 | 0.172 | 2.71 | 0.00332 | nan |
| SOLUSDT HAR | 1.4e+03 | 0.337 | 4.68e+03 | 0.0214 | 0.174 | 2.6 | 0.00473 | nan |

BTC GARCH parameters (monthly re-fits): α 0.028–0.073, β 0.891–0.940, persistence α+β last fit 0.977.


## Conclusion

**Beats the 30-day baseline by the declared rule:** EWMA.
 Article 9 sizes with GARCH as declared, whatever this result.
