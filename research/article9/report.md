# Research article 9 — daily momentum sized by GARCH volatility

## Hypothesis

Holding each coin long or short by the sign of its 20/60/120-day return, sized to a 40% annual volatility target with the GARCH forecast, earns a positive return after costs and funding, with a higher Sharpe than buy & hold.

## Method

Declared before any momentum return was computed: `research/article9/design.md`. Data BTCUSDT, ETHUSDT, SOLUSDT daily, trading 2022-02-01 → 2025-12-02 (holdout ≥ 2025-12-03 excluded). Costs 0.05% + 0.01% per unit traded, real funding. Paired block bootstrap of days (block 20, 10000 draws, seed 0). The coin results were recomputed and matched the saved logs exactly.

## Result

| coin — arm | CAGR | ann vol | Sharpe | max DD | worst month | final equity × | days | turnover / yr | cost paid | funding paid | long share | short share | mean |w| | worst intraday | liquidations | IS Sharpe | OOS Sharpe | trial |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT — momentum | 8.5% | 28.0% | 0.431 | -34.0% | -12.7% | 1.37 | 1401 | 37.8 | 8.7% | 10.0% | 55.5% | 44.5% | 0.498 | -16.2% | 0 | 0.543 | 0.33 | T00082 |
| BTCUSDT — vol-target long | 17.6% | 35.9% | 0.631 | -45.7% | -21.3% | 1.86 | 1401 | 6.77 | 1.6% | 20.8% | 100.0% | 0.0% | 0.733 | -16.2% | 0 | 0.421 | 0.826 | T00082 |
| BTCUSDT — buy & hold | 16.4% | 51.9% | 0.551 | -67.6% | -37.5% | 1.79 | 1401 | 0 | 0.1% | 28.2% | 100.0% | 0.0% | 1 | -18.2% | 0 | 0.257 | 0.887 | T00082 |
| ETHUSDT — momentum | 4.3% | 28.1% | 0.289 | -38.7% | -14.7% | 1.17 | 1401 | 30 | 6.9% | 7.7% | 50.6% | 49.4% | 0.392 | -9.2% | 0 | 0.0197 | 0.525 | T00083 |
| ETHUSDT — vol-target long | 8.8% | 38.6% | 0.409 | -45.8% | -21.2% | 1.38 | 1401 | 7.08 | 1.7% | 16.8% | 100.0% | 0.0% | 0.585 | -18.4% | 0 | 0.344 | 0.467 | T00083 |
| ETHUSDT — buy & hold | -3.9% | 70.0% | 0.291 | -71.8% | -44.8% | 0.857 | 1401 | 0 | 0.1% | 26.4% | 100.0% | 0.0% | 1 | -27.5% | 0 | 0.159 | 0.419 | T00083 |
| SOLUSDT — momentum | 7.0% | 26.7% | 0.386 | -40.4% | -11.0% | 1.3 | 1401 | 24.9 | 5.8% | 12.2% | 50.0% | 50.0% | 0.251 | -9.9% | 0 | 1.11 | -0.384 | T00084 |
| SOLUSDT — vol-target long | 20.0% | 34.6% | 0.7 | -45.1% | -17.7% | 2.02 | 1401 | 10.7 | 2.5% | 1.8% | 100.0% | 0.0% | 0.38 | -16.1% | 0 | 0.89 | 0.512 | T00084 |
| SOLUSDT — buy & hold | 15.5% | 103.8% | 0.648 | -90.5% | -45.2% | 1.74 | 1401 | 0 | 0.1% | -23.3% | 100.0% | 0.0% | 1 | -60.4% | 0 | 0.748 | 0.53 | T00084 |
| portfolio (equal weight) — momentum | 7.8% | 23.1% | 0.44 | -30.9% | -9.8% | 1.33 | nan | nan |  |  |  |  | nan |  | nan | 0.678 | 0.217 | T00085 |
| portfolio (equal weight) — vol-target long | 16.6% | 33.4% | 0.626 | -41.6% | -17.7% | 1.8 | nan | nan |  |  |  |  | nan |  | nan | 0.6 | 0.65 | T00085 |
| portfolio (equal weight) — buy & hold | 16.3% | 68.9% | 0.562 | -77.1% | -35.9% | 1.78 | nan | nan |  |  |  |  | nan |  | nan | 0.512 | 0.627 | T00085 |

**Tests (momentum)**

| coin (momentum) | p (mean ≤ 0) | Sharpe diff vs B&H | diff CI low | diff CI high | p (Sharpe ≤ B&H) |
|---|---|---|---|---|---|
| BTCUSDT | 0.183 | -0.121 | -1.26 | 1.26 | 0.527 |
| ETHUSDT | 0.261 | -0.00212 | -1.39 | 1.5 | 0.458 |
| SOLUSDT | 0.214 | -0.262 | -1.51 | 0.972 | 0.635 |
| portfolio (equal weight) | 0.16 | -0.122 | -1.31 | 1.22 | 0.532 |

BTC primary tests, Holm over 2: p = 0.367 (mean ≤ 0), 0.527 (Sharpe ≤ buy & hold).


## Conclusion

**Not supported on BTC** by the declared rule (both Holm p < 0.05 required). No parameter is changed.

Four years of daily data is a short sample for a trend strategy; the result is reported as it is.
