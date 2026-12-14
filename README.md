# Quant trading research — BTC perpetual futures

> **Current scope (2026-12-09):** BTC, NQ, ES and GOLD only. ETH/SOL and the ICT articles are legacy (`research/legacy/`, see
> `research/INDEX.md`). Current state of the research foundation: `research/foundation/REPORT.md`. The findings table below is
> historical; old backtests have not yet been re-audited.

A research and backtesting framework for Binance USDⓈ-M perpetual futures (BTC first, ETH and SOL as out-of-sample
checks), built to answer one question honestly: **does a strategy have a real edge after costs, or does it only
look good in a backtest?**

Every test is declared in writing before it is run, every run is logged, and a year of data is locked away as a
holdout that has not been opened yet.

## Main findings

| # | Question | Result |
|---|---|---|
| 1–4 | Does a popular discretionary price-action method (ICT fair value gaps, liquidity sweeps, trend filter, wide stops, reaction entries), written as exact rules, have positive expected value after costs? | **No.** 77 trials on BTC, ETH and SOL; no configuration has a significant positive mean net R after costs, and the best-looking ones rest on a handful of outlier trades |
| 5 | Does bar-level order flow (delta, CVD, absorption, volume profile) predict the next 15 min – 4 h? | **No.** 0 of 8 pre-declared hypotheses significant |
| 6 | Does tick-level order flow (footprint imbalances, stacked imbalances, large-trade "bubbles", delta divergence) from ~34 GB of BTC aggTrades predict price? | **No.** 0 of 10 significant (0 of 18 with article 5) |
| 8 | Can EWMA, GARCH(1,1) or HAR-RV forecast tomorrow's volatility better than a 30-day average? | **Yes.** EWMA beats the baseline on BTC (Diebold–Mariano, Holm p = 0.025) and on ETH and SOL; GARCH is well calibrated (4.6% of days beyond 2σ) |
| 9 | Does daily time-series momentum, sized by the GARCH forecast, beat buy & hold? | **No.** BTC Sharpe 0.43 vs 0.55 (Holm p = 0.37). Volatility targeting cut the max drawdown from −68% to −46% (observed, not a declared test) |

In total **97 trials** are logged. A few further experiments were dropped and are not published here, but their
trials stay in the log and count for multiple testing.

## Method

- **No look-ahead:** a signal computed at the close of bar *t* trades at the open of bar *t+1*. A checker reruns
  each signal function on truncated data and fails if any earlier decision changes.
- **Realistic execution:** taker fees, slippage, real funding rates at their real times, stops triggered on the mark
  price, liquidation and margin checks.
- **Pre-registration:** each article starts with `design.md` (hypothesis, data, rules, test, decision rule), written
  before any result was computed.
- **Statistics:** moving-block bootstrap, Diebold–Mariano tests with Newey–West variance, Holm correction for
  multiple testing, in-sample / out-of-sample splits.
- **Trial registry:** every backtest run, failed ones included, is appended to `research/trials.csv` with its
  parameters, data hash, cost settings, and GROSS and NET results. Rows are never edited or deleted.
- **Locked holdout:** data from 2025-12-03 on is excluded by the only data reader (`lab.data.store.load`). It is to
  be opened exactly once, for the final test of a final strategy.

## Repository layout

```
lab/                 shared code
  data/              downloads (Binance, Yahoo), quality checks, processed-data store with the holdout lock
  signals/           ICT setups, market structure, order flow, volatility models, momentum
  backtest/          trade engine, daily weight backtest, trial registry
  validation/        bootstrap, Holm, look-ahead checker
research/
  articleN/          run.py, design.md (declared beforehand), report.md (results)
  trials.csv         every trial
  trades/            trade log of each trial
  data_quality/      data-quality reports
  dashboard/         data behind the results dashboard
tests/               pytest suite (182 tests)
SPEC.md              full specification and project log
```

## Reproduce

Python 3.11+.

```
pip install -r requirements.txt
python -m lab.data.download --symbol BTCUSDT --interval 1h --start 2021-01-01
pytest -q
python -m research.article9.run      # rebuilds one article's report from the logged trials
```

Raw and processed data are not in the repository; article 6 also needs the aggTrades archive
(`python -m lab.data.aggtrades --symbol BTCUSDT`, about 34 GB).

## Status

No strategy tested so far has shown a tradable edge after costs, and the holdout remains unopened. The positive
result is on risk, not return: next-day volatility is forecastable, and sizing positions by it reduces drawdowns.
