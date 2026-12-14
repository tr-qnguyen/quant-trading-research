# Monte Carlo G1 / G2: design, validation, results (2026-12-09)

**Status: ENGINE_READY — STRATEGY_NOT_VALIDATED.** Trial T00323. Code: `lab/validation/montecarlo.py`,
runner `research/montecarlo/run.py`, output `research/montecarlo/output/results.json`, tests `tests/test_montecarlo.py`.

## 1. Design

- **Input:** real per-trade net R (profit / initial risk, after fees, slippage and funding as modelled in the source
  trial). Source: the 12 `mtf_momentum` layer-1 trade records **T00101–T00112**:
  - BTC on the BTCUSDT perpetual: T00101–T00104;
  - NQ=F: T00105–T00108;
  - ES=F: T00109–T00112;
  - each with method A/B × long filter on/off.

  All 12 are reported, so none is picked out. The 12 are a family of tests, corrected with Holm.
- **Data window:** trades enter 2000-09 to 2025-11 and exit by 2025-12-02, so all of them are before the holdout
  cutoff. The holdout is not used.
- **Sizing:** fixed-fractional at 1 % risk per trade. equity_k = equity_{k-1}·(1 + 0.01·R_k), floored at 0.
  Path length equals the number of historical trades; 10 000 paths; seed 20261209.
- **G1, trade-level:**
  - iid bootstrap;
  - circular block bootstrap with block 5, which keeps loss streaks;
  - costs at ×1, and stressed at ×2, where cost_R = gross_R − net_R.
- **G2, conditional:** each trade gets a regime known at its signal time. The regime uses closes with close_time ≤
  signal_time only:
  - 20-day realised vol above or below its expanding median (needs at least 250 days of history);
  - sign of the 130-day log return.

  Two runs:
  - *historical mix:* the observed regime sequence, with draws only from same-regime trades;
  - *stress:* every trade drawn from the worst regime pool that has at least 10 trades.
- **Metrics:**
  - final return: p05, p50, p95, and P(final < 0);
  - max drawdown: p50, p95, p99, and P(drawdown ≥ 50 %);
  - longest losing run;
  - trade-level ES5 (mean of the worst 5 % of trade R);
  - one-sided t-test of mean net R > 0, with Holm correction across the 12;
  - first-half vs second-half mean R, as a crude stability check.

## 2. Validation of the software

The tests use synthetic data only. They check the software, not any strategy. 8 tests pass:
- draws come only from observed values;
- blocks stay consecutive;
- conditional draws come only from their own regime's pool;
- an empty regime raises an error;
- equity and drawdown match hand calculations, with the start equity counted as a peak;
- a wipe-out floors equity at 0;
- the longest losing run is counted correctly;
- ×2 cost stress gives the right numbers;
- a zero-edge input gives a mean of about 0 and a final-return band that spans 0;
- the regime label at time t does not change when only data after t is changed (look-ahead test).

## 3. Results (block-5, 1 % risk)

| trial | mkt | method / filter | n | mean net R | Holm p | P(loss) cost ×1 | P(loss) cost ×2 | DD p95 |
|---|---|---|---|---|---|---|---|---|
| T00101 | BTC | B / on | 59 | +0.106 | 1.00 | 0.30 | 0.44 | 0.17 |
| T00102 | BTC | B / off | 69 | +0.102 | 1.00 | 0.30 | 0.45 | 0.19 |
| T00103 | BTC | A / on | 74 | −0.050 | 1.00 | 0.63 | 0.75 | 0.28 |
| T00104 | BTC | A / off | 77 | +0.025 | 1.00 | 0.47 | 0.62 | 0.24 |
| T00105 | NQ | B / on | 198 | +0.039 | 1.00 | 0.41 | 0.68 | 0.35 |
| T00106 | NQ | B / off | 231 | −0.061 | 1.00 | 0.76 | 0.93 | 0.48 |
| T00107 | NQ | A / on | 137 | +0.154 | 1.00 (raw 0.12) | 0.13 | 0.20 | 0.23 |
| T00108 | NQ | A / off | 158 | +0.113 | 1.00 | 0.20 | 0.32 | 0.26 |
| T00109 | ES | B / on | 185 | +0.045 | 1.00 | 0.36 | 0.67 | 0.27 |
| T00110 | ES | B / off | 221 | −0.043 | 1.00 | 0.74 | 0.93 | 0.40 |
| T00111 | ES | A / on | 145 | +0.138 | 1.00 (raw 0.14) | 0.15 | 0.26 | 0.23 |
| T00112 | ES | A / off | 171 | +0.028 | 1.00 | 0.44 | 0.63 | 0.32 |

- **Significance:** no variant has mean net R significantly above 0. The best raw one-sided p is 0.12, and after
  Holm every p is 1.00.
- **Costs:** doubling the costs moves P(loss) up by 7 to 31 percentage points. Edge this thin does not survive
  realistic cost uncertainty.
- **Tails:**
  - trade-level ES5 is between −1.14 R and −1.80 R, so stops lose more than 1 R (gaps and slippage);
  - max drawdown p99 is 21–55 % at only 1 % risk per trade.
- **Regimes (G2):** results depend strongly on regime:
  - NQ and ES trades in "down-trend" regimes have mean R between −0.06 and −0.84;
  - in the hivol_up regime the mean is between +0.11 and +0.90.

  The worst-regime stress gives P(loss) between 0.71 and 1.00 for 11 of the 12 variants (T00104: 0.48). These regime splits were
  made **after** seeing the trades, and many pools have fewer than 30 trades. They are exploratory and are not a
  validated filter. Turning them into a rule would need a pre-registered test on fresh data.
- **Stability:** the halves disagree for BTC A (+0.19 / −0.29) and NQ A on (−0.02 / +0.32). There is no stable edge.

## 4. Limits and data blockers

- **Pre-fix NQ/ES data:** the NQ/ES trade records come from the `futures_d1` engine on Yahoo continuous futures.
  They were produced before the 2026-12-09 fix that drops returns failing the cash-index check, so the 2000–2002
  and 2008 rows may contain bad prices.
- **XM CFD:** XM CFD spreads, swaps and contract specs are not in the project, so **no result here applies to an
  XM CFD account.** The costs are the source trials' futures and perp cost models.
- **Fixed path length:** every path has as many trades as the history. Trades do not overlap (checked: 0 overlaps),
  so compounding them in sequence is valid.
- **Resampling limits:** resampling assumes the past distribution of trades is representative. It cannot detect
  overfitting in the 4 variants × earlier sensitivity trials (T00113+).
- **Verdict:** the engine is ready. The momentum strategy is **NOT_VALIDATED**, consistent with the foundation L2
  momentum results (T00319–T00321).
