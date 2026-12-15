# Research index — what is active, what is legacy (2026-12-09)

## Active scope

Exactly four target assets. Instrument identity is part of the scope:

| asset | intended (traded) instrument | other series in the repo (never a substitute) |
|---|---|---|
| BTC | Binance BTCUSDT USD-M perpetual | spot, other venues (cross-check only) |
| NQ | CME Nasdaq-100 futures (MNQ on the dashboard) | ^NDX cash index, QQQ ETF, QQQUSDT perp |
| ES | CME S&P 500 futures (MES on the dashboard) | ^GSPC cash index, SPY |
| GOLD | Binance XAUUSDT USD-M perpetual | GLD ETF, GC=F futures, spot XAU, PAXG |

ETH and SOL are **not** in scope. Do not add them back without an owner decision.

## Active work

| path | what |
|---|---|
| `research/foundation/` | **current foundation** (2026-12-09). Start with `MOMENTUM_VOLATILITY_CLOSEOUT.md` (Milestones A/B) and `READINESS_MATRIX.md` (purpose × level). Code: `series.py` (daily loaders), `calculate.py` (one output schema → `output/calc/`), `dukascopy.py` (cash-index CFD proxy). Studies: `momentum/`, `volatility/` (v1.0 and v1.1). Earlier: `REPORT.md`, `NQ_ES_DATA_OPTIONS.md` (with erratum), `data_audit_<ASSET>.md`, `data_readiness_summary.md`, `sample_size*.py` |
| `lab/data/yahoo_collect.py` | manual Yahoo NQ/ES/MNQ/MES intraday forward collector (append-only, revision log); not scheduled |
| `research/article12/` | daily rules behind `lab/live/daily.py` paper signals (NQ, S&P 500, BTC) |
| `research/article13/`, `research/article14/` | tier 1 bias and tier 2 entry event studies (BTC, NDX/SPX daily) |
| `research/article15/` | volatility model comparison, dashboard verifier, latency probe |
| `research/article16/` + `article16_preregistration.md` | **H1-R, a separate volatility risk-management experiment** (BTC, frozen v1.1, awaiting owner sign-off). It is not evidence for any directional strategy. |
| `research/h1r/` | data and funding audits for article 16 |
| `research/momentum_lookback/` | 2026-12-08 momentum study (frozen confirm stage; trials T00299–T00304). Its ETH/SOL outputs moved to legacy. |
| `research/journal/`, `research/live/` (local only) | paper journal and live dashboard outputs |
| `research/trials.csv`, `research/trades/` | **every trial ever run, including legacy ones**; never edited, still counted for multiple testing |
| `research/data_quality/` | data-quality reports (BTC) |

Kept in place but legacy in content (other code imports them):
- `research/article1/` — ICT article 1; `run.fmt` is imported by articles 12–14.
- `research/article8/`, `research/article9/` — volatility / momentum sizing on BTC, ETH, SOL; article 9 is imported by
  `research/h1r/` (article 16 funding checks). Their ETH/SOL results are historical records, not current conclusions.
- `lab/signals/ict.py`, `fvg.py`, `liquidity.py`, `mtf.py`, `orderflow.py`, `lab/data/aggtrades.py` — shared modules with
  tests; `liquidity`/`mtf`/`structure` are used by active code. Not moved.

Dated reports from 2026-12-08/09 (`notes/FINAL_SYSTEM_READINESS_20261209.md`, `notes/research_status_20261209.md`,
`notes/data_readiness_20261209.md`, `notes/data_source_matrix_20261209.md`, `notes/volatility_summary_20261209.md`,
`notes/backtest_summary_20261209.md`, `momentum_lookback/report_20261209.md`) are **superseded** by
`research/foundation/REPORT.md` and kept as evidence. Their conclusions are not assumed valid.

## Legacy (moved 2026-12-09 to `research/legacy/`, original names kept)

| folder | content | why |
|---|---|---|
| `legacy/ict/` | articles 2–4, `run_backtest.py`, `ict_setups.py/.csv`, `setup_charts(.py)/`, `validate.py` + `module5_report.md`, `ICT_RULES.md` | ICT fair-value-gap research, finished with no edge; not part of the current strategy |
| `legacy/orderflow/` | articles 5–6 | bar / tick order-flow tests on BTC, ETH, SOL (no edge); tier 2 is now studied in article 14 |
| `legacy/early_exploration/` | `explore.py`, `module2_report.md`, `fig/` | module 2 descriptive exploration (BTC, QQQ) |
| `legacy/eth_sol/` | ETH/SOL data-quality reports, momentum_lookback ETH/SOL outputs | out of scope |
| `legacy/results_dashboard/` | old results dashboard (`dashboard/`, `dashboard_data.py`) | showed BTC/ETH/SOL article 8–9 results |

`research/archive/` (git-ignored, local only) still holds articles 7, 10, 11 dropped on 2026-12-05.

Legacy runners are not maintained: some import `research.article3` / `research.article5`, which now live under
`research/legacy/`. To rerun one, move its folder back first. Nothing was deleted. ETH/SOL processed data stays in
`data/processed/` (data is never deleted); `lab/data/flow.py` now builds BTC only.

## Known limitation

Articles 1–14 were re-audited on 2026-12-15 (`research/audit_1_14/report.md`): every rerunnable number reproduces,
later engine fixes move results by ≤ 0.005 R / 0.003 Sharpe, no conclusion changes (13 CONFIRMED, article 9 CONFIRMED
WITH KNOWN CORRECTION). Their limits stay: bar data only for ICT/order flow, NQ/ES as cash-index proxies, one shared
in-sample period.

- Monte Carlo G1/G2 (2026-12-09): `research/montecarlo/REPORT.md` (T00323), status ENGINE_READY — STRATEGY_NOT_VALIDATED. Active scope BTC, NQ, ES; GOLD kept as history only.

- Scope revision 2 (2026-12-09): QQQUSDT `research/qqqusdt/REPORT.md` (T00324); GOLD XAUUSD recovery `research/gold/XAUUSD_RECOVERY.md`; ES paused.

- **Phase 3 (2026-12-10):** `research/phase3/` — momentum variants, 1–2 day volatility, momentum × volatility, price-path
  and trade Monte Carlo for BTCUSDT, QQQUSDT, XAUUSD (NQ/ES archived). Start with `SUMMARY.md`; per asset
  `REPORT_<ASSET>.md`; dashboard block `output/dashboard_status.json`. Trials T00325+. XAUUSD Family R trial waits for the
  owner's sign-off (`research/gold/XAUUSD_SIGNOFF.md`, runner `research/gold/xauusd_v11_run.py`).

## Update 2026-12-15
- Board model studies: `article17/` (evaluation), `article20/` (σ scaling), `article21/` (tail challengers), `article22/` (touch probability M1 vs M0, board error vs reality), `article23/` (corrected EVT). All kept M0.
- Dated status / plan snapshots from 2026-12-09 to 2026-12-14 moved to `research/notes/`; H1-R audits to `research/h1r/`.
- Data integrity of every active dataset: `python -m research.data_quality.active_check` → `data_quality/active_check_<date>.md`.
- L2 and order flow (late 2026-12-15): coverage `data_quality/l2_coverage.md` (daily, `python -m research.data_quality.l2_coverage`), feature definitions `orderflow/features.md`, validation `orderflow/feature_validation_20261215.md`, milestone report `notes/l2_milestone_20261215.md`.
- SRL2-v0 (liquidity sweep → reclaim → order flow): rules `journal/strategy_SRL2_v0.md`, preregistration `journal/SRL2_v0_preregistration.md`, hashes `journal/prereg_registry.csv`. Article 14 step 3 readiness: `article14/readiness_l2.md` (BLOCKED on data).
- Draft awaiting the owner's approval (nothing run): `article24/design.md` (best-quote order flow on bookTicker 2023–24). ML review: `ml/ml_audit_20261215.md` (verdict PREPARE DATA FIRST).
- **Article 25 — ML plan evaluator** (`article25/`, T00367–T00374): logistic regression for P(target before stop) vs the board's M0, M1 and recalibrated M0, walk-forward 2023–2025. **Rejected**: worse than M0 in both brackets; the board keeps M0. Report `article25/report.md`.
