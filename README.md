# Quant trading research — does it have an edge after costs?

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white) ![Tests](https://img.shields.io/badge/tests-703%20passing-2ea44f) ![Trials](https://img.shields.io/badge/logged%20trials-374-blue) ![Articles](https://img.shields.io/badge/research%20articles-25-informational) ![Holdout](https://img.shields.io/badge/holdout-locked%2C%20opened%20once-critical)

A one-person research and backtesting system for Binance USDⓈ-M perpetual futures (BTCUSDT; Nasdaq-100 and gold as
research markets). It is built to answer one question honestly: **does a trading idea have a real edge after fees,
slippage and funding, or does it only look good in a backtest?**

The answer so far is *no* for every directional idea tested, and that is the point of the repository: a
reproducible process that can say no. What did survive is on the risk side: volatility forecasts, price ranges and a
cost model, which now drive a live "Market State Board" used for paper trading.

![Market State Board: volatility ranges, regime and 5,000 simulated BTC paths, rebuilt every 15 minutes](docs/market_state_board.png)

**In numbers:**
- 25 research articles.
- 374 logged trials, failed runs included. None is ever deleted or edited.
- 703 tests.
- One locked holdout year, opened once.
- Articles 1–14 re-audited on 2026-12-15 (see below).

## What the research found

Each article has a `design.md` written before any result, a `run.py` that rebuilds the report, and a `report.md`.
All results are NET of costs unless marked GROSS.

| # | Question | Result |
|---|---|---|
| 1–4 | Do ICT fair-value-gap setups (trend filter, wide stops, ETH/SOL replication, reaction entry), written as exact rules, have positive expected value? | **No.** 77 trials; best BTC variant (+0.08 R) did not replicate on ETH/SOL (−0.005 R, p 0.59). Costs ≈ 0.2 R per trade at tight stops |
| 5–6 | Does bar-level or tick-level order flow (delta, CVD, absorption, footprint, large-trade bubbles) predict 15 min – 4 h returns? | **No.** 0 of 18 declared tests significant after Holm; every effect is below the 12 bps round-trip cost |
| 7 | Failed breakouts at the value area with order-flow confirmation | **No**, negative even GROSS (archived) |
| 8 | Can EWMA, GARCH(1,1) or HAR-RV forecast next-day volatility better than a 30-day average? | **Yes.** EWMA beats the baseline (Diebold–Mariano, Holm p 0.025); HAR has the lowest QLIKE |
| 9 | Daily time-series momentum sized by GARCH | **No** edge (Sharpe 0.43 vs buy & hold 0.55); volatility targeting cut drawdown −68% → −46% (observed) |
| 10–11 | Order flow for execution timing; the owner's H4 trend-cycle rule | **No** (archived) |
| 12 | Daily momentum with fixed 2% risk per trade on NQ, ES, BTC | **No** (NQ p 0.51, ES p 0.35, BTC p 0.087) |
| 13 | Multi-horizon momentum + structure stops on BTC, NQ, ES | **No.** 0 of 12 variants after Holm; independent loop re-implementation matched all 1,525 trades; holdout also negative |
| 14 | Liquidity-breakout / absorption event study (no order book) | **No.** 0 of 18; order-book step blocked on data |
| 15 | Seven volatility models on BTC, NQ, ES, gold | BTC and gold keep EWMA; NQ/ES move to GJR-GARCH |
| 16 | Volatility-based risk management (H1-R) | Preregistered, awaiting sign-off |
| 17–18 | Market State Board: seasonal volatility, filtered historical simulation for BTC, QQQ, gold | Seasonal σ beats σ√t at all 6 horizons; Monte Carlo calibrated to ~4 h |
| 19 | HAR and Deribit DVOL for the board's σ | **Adopted**: HAR + DVOL beats seasonal EWMA |
| 20–23 | HAR-scaled paths, extreme-value tails, block bootstrap, corrected EVT | Board keeps its model; its measured errors are printed on the board |
| 24 | Best-quote order flow on bookTicker | Draft, not run |
| 25 | ML plan evaluator: logistic regression for P(target before stop) vs the board's simulation | **Rejected**: worse log loss than the simple model in both brackets (0.374 vs 0.362) |

Full index: `research/INDEX.md`. Project log: `SPEC.md` section 10. What changed, by day: `CHANGELOG.md`.

## Method

- **No look-ahead:** a signal computed at the close of bar *t* trades at the open of bar *t+1*.
  `assert_no_lookahead` reruns each signal on truncated data and fails if any earlier decision changes.
  This check caught a real bug: a microsecond/nanosecond comparison that let take-profit use a future price level.
- **Realistic execution:**
  - taker and maker fees;
  - entry slippage, and stop slippage that grows with volatility;
  - stops triggered on the mark price and filled with a gap rule;
  - same-bar stop/target counted as the stop;
  - real funding rates at their real times (no assumed 8 h);
  - isolated-margin liquidation, with a buffer rule.
- **Pre-registration:** hypothesis, data, rules and decision rule are written before any result. From article 21 on,
  the design file is SHA-256 hashed into `research/journal/prereg_registry.csv` before data is touched, and a test
  fails if a hashed file changes.
- **Statistics:**
  - moving-block bootstrap over several block lengths, reporting the widest interval;
  - Diebold–Mariano with Newey–West variance;
  - Holm correction within each declared family;
  - t ≈ 3 as reference (Harvey–Liu–Zhu);
  - purged expanding walk-forward;
  - log loss, Brier score and reliability tables for probabilities.
- **Trial registry:** every run is appended to `research/trials.csv` with:
  - parameters and data hash;
  - cost settings;
  - GROSS and NET results.
  The count is used when judging any result.
- **Holdout:** 2025-12-03 → 2026-12-02 was locked by the only data reader (`lab.data.store.load`) and opened once, on
  2026-12-07, for the frozen rules of articles 13–14 (`research/holdout_opening.md`). Clean BTC data now means data
  recorded after 2026-12-08.

## Re-audit of articles 1–14 (2026-12-15)

Every old article was rerun from its logged parameters in a separate git worktree (`research/audit_1_14/report.md`).
Each trade was compared with the saved trade logs, and each report with the published one. Summary:

- Articles 1–7, 10, 11, 13 and 14 reproduce **every trade or every number** they published.
- Article 8 is unchanged except for third-digit GARCH values (decisions identical).
- Two later engine fixes move results by at most 0.005 R per trade (funding window, all 77 ICT trials) and 0.003
  Sharpe (stop slippage, article 12). Article 9's funding fix was already measured (≤ 0.002 Sharpe).
- No conclusion changes.
- One reporting defect was fixed: article 13's in-sample report picked up holdout trials when regenerated.

## Live tools (no orders are ever sent)

- **Market State Board** (`lab/live/board.py`, rebuilt every 15 min) for BTCUSDT, QQQUSDT and XAUUSDT. It shows:
  - a 10-check data gate;
  - volatility by horizon;
  - simulated price ranges, plus the stop-first / target-first probability of a planned trade;
  - the full cost model (fees, stop slippage, funding);
  - a live-price button, in its own app window.
- **Paper journal** (`lab/live/paper.py`):
  - plans are logged before the outcome;
  - plans are settled on Binance 1-minute bars with mark-price stops and real funding.
- **Collectors:**
  - BTC L2 order book (self-recorded, budgeted to 50 GB);
  - open interest, funding and liquidations;
  - each dataset has a health report.

## Repository layout

```
lab/                 shared code
  data/              downloads (Binance, Yahoo, Deribit, Dukascopy), data gate, L2 recorder, store with holdout lock
  signals/           market structure, volatility models, momentum, order flow, ICT setups (legacy)
  backtest/          trade engine, daily weight backtest, trial registry
  validation/        bootstrap, Holm, Diebold–Mariano, look-ahead checker
  live/              board, paper journal, pre-session report
research/
  articleN/          design.md (declared first), run.py, report.md
  trials.csv         every trial; trades/ holds trade logs
  journal/           owner guides (Vietnamese), preregistration registry, paper journal
  legacy/            finished ICT and order-flow articles (2–6)
tests/               pytest suite
SPEC.md              specification and project log (Vietnamese)
```

## Reproduce

Python 3.11+.

```
pip install -r requirements.txt
python -m lab.data.download --symbol BTCUSDT --interval 1h --start 2021-01-01
pytest -q
python -m research.article8.run      # rebuilds one article's report
python -m lab.live.board             # builds the board pages
```

Raw and processed data are not in the repository. Every dataset is free: Binance Vision, the Binance and Deribit
public APIs, Yahoo and Dukascopy.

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
report keeps them apart. The recorder may use at most 50 GB for raw L2 and always leaves 50 GB free on the disk: when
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

Frozen as version 1 (2026-12-15) for months of paper trading.

- No directional strategy tested has shown a tradable edge after costs.
- The positive results are on risk: volatility is forecastable, the board's ranges are calibrated to about 4 h, and
  its measured errors beyond that (tails heavier than simulated) are printed next to the numbers.
- The next clean evidence is forward data: the paper journal and the self-recorded order book.
