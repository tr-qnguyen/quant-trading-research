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

## Operations (research platform, no live trading)

Scheduled by `lab/live/install_derivs_tasks.ps1` (Windows Task Scheduler, current user):

| task | command | what it does |
|---|---|---|
| liquidation stream | `python -m lab.data.derivs_collector ws` | Binance `!forceOrder@arr` snapshots, heartbeat every minute in `ws_sessions` |
| daily sync | `python -m lab.data.derivs_collector sync` | open interest 5m (Binance keeps 30 days), funding, fundingInfo; append-only SQLite with raw JSON |
| board | `python -m lab.live.board --auto` (every 15 min) | rebuilds `research/live/board/latest_{BTC,QQQ,GOLD}.html` |
| BTC order book (L2) | `python -m lab.data.l2_recorder` (watchdog every 15 min) | `btcusdt@depth@100ms` diffs + hourly REST snapshots, raw gzip per connection per hour in `data/raw/binance_l2/`, gaps, sessions and heartbeat logs (`heartbeats.csv`: one row a minute, so a killed process still counts as covered) |

Health and data checks (all read-only):

```
python -m lab.data.collector_health              # per-instrument status -> research/data_quality/collector_health.md
python -m lab.data.derivs_collector report       # coverage, holes, last runs -> research/data_quality/binance_derivs_health.md
python -m research.data_quality.active_check     # integrity of every active dataset
python -m research.data_quality.known_issues     # known data issues and their measured impact
python -m research.data_quality.qqq_duka_check   # QQQ Dukascopy files and sessions (after dukascopy_export)
python -m lab.data.l2_recorder --status         # is the L2 recorder writing now
python -m lab.data.l2_book normalize --day YYYY-MM-DD   # rebuild the book from raw -> data/processed/l2 (levels + 1 s book)
python -m research.data_quality.l2_benchmark     # L2 storage, CPU / memory, coverage, sequence breaks, rebuild accuracy
python -m research.data_quality.l2_coverage      # daily L2 coverage: expected / recorded / valid time, gaps, clock lag, GB
python -m research.orderflow.validate_features   # aggTrades vs klines, trade-to-book time join, OFI check (exploratory)
```

Statuses (`lab/data/gate.py`, shared by the data gate and collector health): HEALTHY, DEGRADED (usable with a
warning), STALE (too old), INVALID (not fit for use), UNSUPPORTED (the venue does not offer that dataset). The board
runs the gate on each asset's bars before any calculation and shows no number on STALE or INVALID; each page lists the
data status, collector status per dataset, the actual data time, model version, forecast time and horizons, and the
confirmed tail-risk warning (BTC only, articles 21–23). A page older than 20 minutes greys itself out in the browser.
Collector problems do not block the board: its numbers come from klines, not from open interest or liquidations.

The L2 book is rebuilt from raw only (Binance snapshot + diff rules): a sequence break or crossed book marks the book
invalid from the last good event until the next snapshot resyncs it; invalid seconds are absent, never carried
forward. The machine being off loses L2 and liquidation data for good (Binance offers no history of either).
Coverage (valid book time / time since recording began) is not accuracy (mismatches inside valid time); the coverage
report keeps them apart. The recorder may use at most 150 GB for raw L2 and always leaves 20 GB free on the disk: when
either limit is reached it stops writing and says so in `heartbeat.json`, `sessions.csv` and collector health (which
warns 30 days ahead); it never deletes data. The local clock can drift: join L2 to trades through the exchange time E
carried by every event (`l2_book.replay_window(...)["lag_by_minute"]`), never through local time alone.
`l2_book.replay_window(symbol, start_ms, end_ms)` rebuilds the book for any period (2 h warm-up) to re-check features
or investigate an anomaly.

Paper trading (`python -m lab.live.paper add | close | settle`) never sends orders. Plans are logged before the outcome;
outcomes come from Binance 1-minute bars (mark-price stops, real funding events); closed trades change only through
`paper.amend`, which writes `research/journal/paper_audit.csv`. The first studied setup is specified in
`research/journal/strategy_SRL2_v0.md`; its evaluation plan is preregistered in
`research/journal/SRL2_v0_preregistration.md`. Both are hashed in `research/journal/prereg_registry.csv` and
`tests/test_prereg_registry.py` fails if either changes: a change is a new version, never an edit.

## Status

No strategy tested so far has shown a tradable edge after costs, and the holdout remains unopened. The positive
result is on risk, not return: next-day volatility is forecastable, and sizing positions by it reduces drawdowns.
