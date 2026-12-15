# Changelog

What was committed, by day (newest first). Full detail: `git log`, and the project log in `SPEC.md` section 10.
Trial numbers refer to `research/trials.csv`.

## 2026-12-15 — Board, data collection, articles 19–25, audit, v1 frozen

- **Board icon:** the app icon is now a white pixel crab on black (`lab/live/icon.py`).
- **Re-audit of articles 1–14** (`research/audit_1_14/report.md`):
  - every rerunnable number reproduces;
  - later engine fixes move results by ≤ 0.005 R / 0.003 Sharpe;
  - no conclusion changes.
  - Article 13's in-sample report no longer picks up holdout trials when regenerated.
- **Docs:**
  - README rewritten (findings of all 25 articles, method, audit);
  - one Vietnamese study guide (`research/journal/KIEN_THUC.md`);
  - this changelog.
- **Board usability:**
  - an Update price button (live Binance last and mark price);
  - pages open in their own Edge app window, with a Desktop shortcut;
  - a cost table by stop width (`research/costs/stop_width.md`).
- **Article 25, ML plan evaluator** (T00367–T00374): logistic regression for P(target before stop) was **rejected**.
  It was worse than the board's model, which stays. Fix in `paper.settle`: a funding row without a mark price now
  uses the mark open of its minute.
- **L2 storage:** raw order-book budget 50 GB, with 50 GB of disk always left free.
- **Preregistration:** preregistered files are kept byte-exact in git, so their hashes survive a checkout.
- **Order flow:**
  - L2 recorder reliability (heartbeats, storage budget, coverage report);
  - order-flow features validated against klines and OFI;
  - SRL2-v0 strategy spec and preregistration;
  - ML audit;
  - packaging for months of paper trading.
- **Articles 21–23** (T00356–T00366): tail and stop-loss risk of the board's Monte Carlo, block bootstrap, corrected
  EVT. The board keeps its model, and its measured errors are printed on the board.
- **Board design:**
  - dark theme;
  - data-quality gate and collector health;
  - stale-page check in the browser;
  - 15-minute scheduled refresh;
  - example price paths.
- **Data collectors:**
  - Binance derivatives (open interest, funding, fundingInfo, liquidations) for BTCUSDT, XAUUSDT, QQQUSDT;
  - Dukascopy gold and QQQ history.
- **Articles 19–20** (T00351–T00355): HAR + Deribit DVOL now gives the board's BTC volatility; HAR scaling of paths
  was not adopted.

## 2026-12-14 — Market State Board and research log

- Market State Board for BTCUSDT, QQQUSDT and XAUUSDT, a paper journal, and articles 17–18 (T00340–T00350).
- Research log 2026-12-05 → 12-14:
  - articles 12–16;
  - foundation audit and phase 3 studies;
  - live tools.
- Fixes:
  - stop fills with volatility-scaled slippage;
  - funding no longer charged before the fill;
  - HAR floor from past data only.
- Holdout 2025-12-03 → 2026-12-02 opened once on 2026-12-07 (articles 13–14).

## 2026-12-05 — Articles 4–9 and repository layout

- Article 4: ICT with reaction entry, rejected; the ICT line of research is closed.
- Articles 5–6: bar- and tick-level order flow; 0 of 18 tests significant.
- Articles 8–9:
  - volatility forecasts beat the 30-day baseline;
  - GARCH-sized momentum does not beat buy & hold.
- One folder per article; README and CLAUDE.md written; dropped experiments (7, 10, 11) kept in the trial log.

## 2026-12-04 — Signals, engine, validation, articles 1–3

- ICT rulebook and signals, backtest engine (fees, slippage, mark-price stops, real funding, liquidation), trials
  T00001–T00064.
- Statistical and out-of-sample validation (bootstrap, Holm).
- Articles 1–3: trend filter, wide stop, and replication on ETH/SOL; no edge.
- Markov chain of daily regimes.

## 2026-12-03 — Data and exploration

- Data pipeline for BTCUSDT, QQQUSDT and the QQQ ETF, with quality checks and a locked holdout.
- Statistical exploration of BTC and QQQ returns.
