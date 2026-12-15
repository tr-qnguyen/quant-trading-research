# Backtest summary and independent engine review (2026-12-09)

Read-only review. No engine code, old result, trial row or article file was changed, and no backtest was re-run.
Numbers marked **[log]** were computed by this review from saved trade logs (`research/trades/T*.parquet`) by pure
read + arithmetic (no re-simulation, so no trial row is needed). Every other number is copied from the cited report
or from `research/trials.csv`. One new file was added besides this one: `tests/test_backtest_review_20261209.py`
(a single `xfail(strict=True)` test for the bug in section 4).

Multiple-testing context: `research/trials.csv` holds **304 trial rows (T00001–T00304)**. Of these, 166 were logged
before the holdout was opened, and 31 were run on the holdout (T00167–T00197; T00179 failed). The rest are
volatility-forecast and look-back studies (T00198–T00294, T00299–T00304) and funding-fix rechecks (T00295–T00298).
Strategy backtests and event studies: ICT 77, Creamer-lite 4, tsmom 4 (+3 rechecks), trend-cycle 12, mom_risk2 3
(+1 recheck), mtf_momentum 60 (48 development + 12 holdout), a14_event 37 (18 + 18 holdout + 1 failed).

---

## 1. Inventory

### 1.1 Strategies that were backtested

| # | Strategy (trial strategy name) | Rules (source) | Markets, data, periods | Trials |
|---|---|---|---|---|
| ICT-0 | ICT FVG, Module 4/5 grid (`ict_fvg` 0.1.0) | `research/ICT_RULES.md` §1–10. **Trend:** D1 and H4 HH/HL (or LH/LL) structure from fractal swings n = 2, closed bars only. **Zone:** H1/H4 FVG (low[t] > high[t−2]), min 0.1 × ATR(14), dies after 50 bars or a close through it; layer 1 adds IFVG, layer 2 premium/discount, layer 3 session liquidity as TP, layer 4 M15 FVG confirmation within 8 M15 bars. **Entry:** market at the open of the M15 bar after the touch bar (layers 0–3) or after the confirming M15 FVG (layer 4). **SL:** nearest *unswept* M15 swing behind the entry ± 0.2 × ATR(14, M15), triggered by mark price. **TP:** (a) `first` liquidity with net R:R ≥ 2, (b) `farthest`, (c) `fixed` 2R net of estimated fees. Exits only at SL / TP / liquidation / end of data. Risk 2% or 3%, max open 1 or 3. | BTCUSDT perp M15 (+ H1/H4/D1), 2021-01-01 → 2025-12-02. IS = entries < 2024-01-01; OOS = 2024-01-01 → 2025-12-02. Holdout never used for ICT. | T00001–T00004 (engine 0.1), T00005–T00064 (60-variant grid, engine 0.2.0), report `research/module5_report.md` |
| ICT-1 | Article 1: trend filter vs none | `research/article1/design.md`: same rules, `trend_filter` on/off; L0 and L4 × TP first/fixed; risk 2%, max open 1 | BTC, as above | T00005/T00065, T00013/T00066, T00053/T00067, T00061/T00068 |
| ICT-2 | Article 2: wide stop, no filter | `research/article2/design.md`: SL = the farther of the unswept swing and the zone's far edge, + 0.2 ATR | BTC, as above | T00069–T00072 |
| ICT-3 | Article 3: frozen candidate on other coins | `research/article3/design.md`: L0, no filter, wide SL, TP fixed 2R net (= T00070) | ETHUSDT and SOLUSDT perp, 2021-01-01 → 2025-12-02 (new data at the time; ETH MMR 0.5%/100×, SOL 1.0%/50× UNVERIFIED) | T00073–T00074 |
| ICT-4 | Article 4: reaction confirmation | `research/article4/design.md`: entry at the close of the first bar within 8 M15 bars where close − min(low since touch) ≥ 1 × ATR(14, M15) (mirror for shorts); everything else = article 3 candidate | BTC, ETH, SOL, same periods (not fresh data) | T00075–T00077 |
| A7 | Creamer-lite (archived, not published by owner decision) | `research/archive/` (local only) | BTC | T00078–T00081 (SPEC §10) |
| A9 | Daily time-series momentum, GARCH vol-targeted (`tsmom_vt`) | `research/article9/design.md`: s = mean sign of the 20/60/120-day log return; w = s × (0.40/√365)/σ̂(GARCH, t+1), \|w\| ≤ 2; decided at the 00:00 UTC close, executed at the next open. No SL / TP; daily rebalancing. Benchmarks: buy & hold, vol-targeted long-only | BTC, ETH, SOL perp D1, trading 2022-02-01 → 2025-12-02; IS 2022–2023, OOS 2024 → 2025-12-02 | T00082–T00085; funding-fix recheck T00295–T00297 |
| A11 | Owner's H4/D1 trend-cycle rule + sweep exit (archived) | `research/article11_design.md` (archived) | BTC; ^NDX/^GSPC D1 1999 → 2025-12-02 | T00086–T00097 (SPEC §10) |
| A12 | Daily momentum with a fixed 2% risk stop (`mom_risk2`) | `research/article12/design.md`: direction = sign of the article 9 signal; entry at the next open; **SL** = 3 × σ̂ GARCH(t+1) from the fill (mark trigger for BTC); size = 2% equity / stop distance, cap 3×; **exit** on stop or a sign change (at the next open, reversal at the same open); no TP; no same-day re-entry | NQ = ^NDX, ES = ^GSPC (cash index, Yahoo) 2000-06-30 → 2025-12-02, IS → 2017-12-31, OOS 2018-01-01 →; BTC 2022-01-31 → 2025-12-02 (reference only). EUR/USD and the portfolio: **never run** (data failed the check) | T00098–T00100; recheck T00298 |
| A13 | Multi-horizon momentum, tier 1 + simple entry (`mtf_momentum`) | `research/article13/design.md` §3–5, §10. ROC horizons L 130 / M 65 / S 14 / VS 2 D1 bars. **A:** s_M = s_S = s_VS ≠ 0. **B:** s_M = d, s_S = −d now or in the 3 previous bars, s_VS = d. **+L:** s_L = d. Primary = B+L. **Entry:** BTC at the open of the 09:30 New York M15 bar after the D1 close; NQ/ES at the next D1 open. **SL:** latest confirmed swing (n = 3; H4 for BTC, D1 for NQ/ES) beyond the D1 close, − 0.5 × ATR(14) of that frame; no swing within 60 bars, or stop > 3 × ATR(14, D1) → no trade. **TP:** 2R net of estimated costs, measured from the actual fill. One position per market, held to SL/TP (overnight and weekends). Layers 2a–e, 3 and 7 (19 tests) were declared but **never run** | BTC 2021-01-01 → 2025-12-02 (train → 2023-12-31, validation 2024 →); NQ/ES cash-index proxies 2000-06 → 2025-12-02 (train → 2017-12-31, validation 2018 →); **holdout 2025-12-03 → 2026-12-02 opened once** | T00101–T00112; sensitivity T00113–T00148; holdout T00167–T00178 |
| A14 | Tier-2 event study, no order book (`a14_event`) | `research/article14/design.md`: bias = A13 B+L on closed D1. **LB0** = first close through a level on the bias side; **LB1** = + delta·d > 0 and volume ≥ 96-bar median; **LB2** = + 2 more closes beyond. **AR0** = sweep of a level against the bias and close back inside; **AR1** = + opposite taker delta ≥ 75th percentile of 96 bars; **AR2** = + close above the sweep bar's high within 3 bars. Levels: PDH/PDL, PWH/PWL, Asia/London H/L, H4 swings n = 3, equal highs/lows; age ≤ 5 days. Event bar closing 09:00–12:00 NY, first event per day. **Outcome:** GROSS r(4h) from the next open vs a 12 bps cost hurdle. **No SL/TP, no position** (step 2 never declared) | BTC M5/M15/H1, 2021-01-01 → 2025-12-02 (train → 2023-12-31); holdout 2025-12-03 → 2026-12-02 | T00149–T00166; holdout T00180–T00197 (T00179 = failed run) |
| H1-R | — | Not run: no H1-R trial exists in `trials.csv` | — | — |

### 1.2 The owner's tier-2 setups (Absorption Rejection, Liquidity Breakout)

**They were never defined precisely enough to backtest as the owner trades them.**

- SPEC §11 names them only as concepts: SPEC.md lines 214–219, rule C4 at line 235, and research questions RQ-E1 to
  RQ-E7 at lines 250–256. All of these are still listed as *open* ("chưa chốt, KHÔNG được tự chọn").
- Article 14 tested a price + executed-volume proxy (LB0–2, AR0–2). Its thresholds are Claude Code defaults
  marked `[~]` (`research/article14/design.md`, "Setup" section), not the owner's rules. It also measured only a
  GROSS 4-hour return, not a trade.
- Missing before a real backtest is possible:
  1. Limit-order persistence, replenishment, and filled vs pulled liquidity (RQ-E3/E4). These need L2 history; own
     recording only started 2026-12-07, so the data is UNVERIFIED and too short.
  2. The owner's definitions of acceptance, retest and continuation (RQ-E4), and whether a sweep is mandatory
     (RQ-E5).
  3. The entry timeframe (RQ-E1: M5 / M15 / H1, not chosen).
  4. Which liquidity levels count, with their age and invalidation rules (RQ-E2).
  5. SL buffer and TP selection (RQ-P3/P4). The step-2 SL/TP rules were never declared.
  6. NQ/ES intraday data: UNAVAILABLE (SPEC line 285).
- The heatmap must not be simulated from OHLCV (rule C5).

---

## 2. Metrics

Conventions:
- R = P&L / planned risk.
- NET = after every cost the engine models: fees, entry and stop slippage, real funding, and CFD financing where
  it applies.
- GROSS = before costs.
- "Exposure" = calendar time in a position ÷ the length of the period **[log]**.
- PF (R) = Σ winning R ÷ |Σ losing R| **[log]**.
- "n/a" = not computable from what is saved.

### 2.1 ICT FVG (articles 1–4)

Engine `lab/backtest/engine.py` 0.2.0. Costs: taker 0.05%, maker 0.02% (TP), entry slippage 0.01%, stop slippage
max(0.02%, 0.1 × ATR), real funding, isolated tier-1 liquidation. Max open 1, risk 2%.

Sources:
- Sharpe, max DD and total return: published in `trials.csv`. They are computed on equity realized at exit,
  compounding 2% risk (see RISK R7).
- Every other column: **[log]**, recomputed from the trade logs. Trade counts and mean R match the published
  reports exactly.

| trial | arm | trades | win | avg win R | avg loss R | EV NET R | EV GROSS R | PF (R) | fees R/tr | funding paid R/tr | Sharpe NET / GROSS | max DD NET | total ret NET / GROSS | exposure | long n / EV | short n / EV | IS n / EV | OOS n / EV | ambig. | liq. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T00005 | A1 L0 first, filtered | 333 | 19.5% | 3.44 | -1.22 | -0.314 | -0.100 | 0.68 | 0.147 | 0.007 | -1.24 / -0.55 | -91.2% | -90.3% / -41.5% | 22.5% | 179 / -0.343 | 154 / -0.280 | 215 / -0.407 | 118 / -0.145 | 0.00% | 0 |
| T00013 | A1 L0 fixed, filtered | 408 | 29.4% | 2.21 | -1.21 | -0.204 | -0.016 | 0.76 | 0.129 | 0.009 | -1.10 / -0.02 | -88.9% | -84.5% / -7.5% | 21.0% | 222 / -0.233 | 186 / -0.168 | 251 / -0.242 | 157 / -0.142 | 0.25% | 0 |
| T00053 | A1 L4 first, filtered | 104 | 24.0% | 3.32 | -1.18 | -0.099 | 0.073 | 0.89 | 0.121 | 0.005 | -0.24 / 0.10 | -36.1% | -25.1% / 2.2% | 3.3% | 41 / 0.172 | 63 / -0.275 | 55 / -0.303 | 49 / 0.131 | 0.00% | 0 |
| T00061 | A1 L4 fixed, filtered | 118 | 33.9% | 2.21 | -1.17 | -0.023 | 0.132 | 0.97 | 0.110 | 0.005 | -0.07 / 0.40 | -27.6% | -10.8% / 23.6% | 3.4% | 52 / 0.335 | 66 / -0.305 | 60 / -0.034 | 58 / -0.012 | 0.85% | 0 |
| T00065 | A1 L0 first, unfiltered | 673 | 28.7% | 3.16 | -1.12 | 0.108 | 0.215 | 1.13 | 0.076 | -0.003 | 0.62 / 1.22 | -71.8% | 148.2% / 474.0% | 87.5% | 300 / 0.082 | 373 / 0.128 | 343 / 0.162 | 330 / 0.051 | 0.00% | 0 |
| T00066 | A1 L0 fixed, unfiltered | 894 | 36.7% | 2.14 | -1.12 | 0.078 | 0.184 | 1.11 | 0.071 | 0.005 | 0.66 / 1.53 | -58.5% | 158.6% / 573.9% | 87.7% | 425 / 0.060 | 469 / 0.094 | 459 / 0.129 | 435 / 0.023 | 0.11% | 0 |
| T00067 | A1 L4 first, unfiltered | 606 | 25.6% | 3.14 | -1.18 | -0.072 | 0.095 | 0.92 | 0.121 | 0.001 | -0.41 / 0.29 | -78.6% | -73.5% / 22.0% | 27.7% | 287 / -0.010 | 319 / -0.129 | 358 / -0.058 | 248 / -0.093 | 0.00% | 0 |
| T00068 | A1 L4 fixed, unfiltered | 677 | 30.7% | 2.23 | -1.18 | -0.133 | 0.031 | 0.84 | 0.119 | 0.003 | -0.95 / -0.13 | -89.7% | -88.1% / -18.5% | 23.3% | 339 / -0.066 | 338 / -0.200 | 405 / -0.124 | 272 / -0.146 | 0.15% | 0 |
| T00069 | A2 L0 first, wide SL | 630 | 28.6% | 3.12 | -1.11 | 0.103 | 0.198 | 1.13 | 0.069 | -0.003 | 0.58 / 1.04 | -62.9% | 122.9% / 320.4% | 87.9% | 284 / 0.059 | 346 / 0.138 | 323 / 0.096 | 307 / 0.109 | 0.00% | 0 |
| T00070 | A2 L0 fixed, wide SL (frozen cand.) | 863 | 36.6% | 2.13 | -1.11 | 0.077 | 0.176 | 1.11 | 0.066 | 0.006 | 0.64 / 1.39 | -55.0% | 147.5% / 461.3% | 88.3% | 417 / 0.053 | 446 / 0.099 | 451 / 0.074 | 412 / 0.080 | 0.12% | 0 |
| T00071 | A2 L4 first, wide SL | 471 | 27.6% | 3.09 | -1.12 | 0.039 | 0.158 | 1.05 | 0.086 | 0.001 | 0.19 / 0.65 | -54.0% | 0.8% / 97.3% | 41.7% | 224 / 0.104 | 247 / -0.021 | 267 / 0.004 | 204 / 0.084 | 0.00% | 0 |
| T00072 | A2 L4 fixed, wide SL | 537 | 32.4% | 2.18 | -1.12 | -0.053 | 0.062 | 0.93 | 0.083 | 0.003 | -0.36 / 0.25 | -65.5% | -56.3% / 16.5% | 38.8% | 267 / 0.010 | 270 / -0.116 | 307 / -0.065 | 230 / -0.038 | 0.00% | 0 |
| T00073 | A3 ETH frozen cand. | 1023 | 34.3% | 2.11 | -1.09 | 0.006 | 0.093 | 1.01 | 0.054 | 0.007 | 0.06 / 0.86 | -75.1% | -29.5% / 143.3% | 87.8% | 546 / 0.021 | 477 / -0.012 | 645 / -0.017 | 378 / 0.045 | 0.00% | 0 |
| T00074 | A3 SOL frozen cand. | 1313 | 33.9% | 2.07 | -1.08 | -0.013 | 0.057 | 0.98 | 0.040 | 0.003 | -0.13 / 0.79 | -84.5% | -60.1% / 150.1% | 85.0% | 675 / 0.023 | 638 / -0.051 | 758 / 0.071 | 555 / -0.128 | 0.00% | 0 |
| T00075 | A4 BTC reaction | 939 | 34.9% | 2.15 | -1.13 | 0.016 | 0.129 | 1.02 | 0.078 | 0.005 | 0.14 / 1.07 | -52.6% | -14.0% / 217.0% | 80.5% | 478 / -0.019 | 461 / 0.053 | 504 / 0.025 | 435 / 0.006 | 0.00% | 0 |
| T00076 | A4 ETH reaction | 1120 | 32.5% | 2.12 | -1.10 | -0.055 | 0.038 | 0.93 | 0.059 | 0.006 | -0.55 / 0.19 | -86.2% | -82.5% / 8.7% | 79.9% | 594 / -0.010 | 526 / -0.106 | 658 / -0.086 | 462 / -0.012 | 0.00% | 0 |
| T00077 | A4 SOL reaction | 1172 | 33.1% | 2.08 | -1.08 | -0.035 | 0.038 | 0.95 | 0.042 | 0.003 | -0.39 / 0.26 | -78.0% | -73.5% / 18.8% | 78.3% | 627 / -0.001 | 545 / -0.073 | 709 / -0.048 | 463 / -0.014 | 0.00% | 0 |

- Funding is small: at most 0.009R paid per trade on average. Some arms are net receivers (negative values).
- "fees R/tr" includes the stop slippage only through the fill price, so it understates the full cost per trade.
  The full cost per trade is EV GROSS − EV NET ≈ 0.09–0.21R.
- Ambiguous same-bar SL/TP: ≤ 0.85% of trades in every arm. This is below the SPEC §4 5% threshold, so no 1-minute
  check is required.
- Liquidations: 0 in all 17 arms (2 occurred in T00001, engine 0.1).
- Module 5 grid (60 variants, `research/module5_report.md` §1): NET mean R between −0.32 and −0.02 for `first` and
  `fixed`. `farthest` is positive only because of 1–3 outlier trades: one trade was +490R, and without the top 3
  trades the mean is negative. Holm p = 1 for all 64 trials.
- Pooled results from the reports:
  - Article 3, ETH + SOL: 2,335 trades, mean NET R −0.005, 95% CI [−0.067, +0.055], p = 0.586.
  - Article 4, 3 coins: 3,231 trades, mean NET R −0.027, CI [−0.079, +0.027], p = 0.835.

### 2.2 Article 9: daily momentum, GARCH vol target (no trades; daily weights)

Source: `research/article9/report.md` and `trials.csv`. Costs: 0.05% + 0.01% per unit traded, plus real funding.
There are no per-trade R, win rate or PF, because positions are rebalanced daily.

| coin | Sharpe NET / GROSS | CAGR NET / GROSS | max DD NET / GROSS | total return NET / GROSS **[log]** | cost / funding paid (fraction of equity) | long / short days | mean \|w\| | exposure **[log]** | IS / OOS Sharpe NET | Sharpe NET after the funding fix (T00295–97) |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC (T00082) | 0.431 / 0.605 | 8.5% / 13.9% | −34.0% / −31.9% | +36.7% / +64.9% | 8.7% / 10.0% | 55.5% / 44.5% | 0.50 | 100% | 0.543 / 0.330 | 0.430 |
| ETH (T00083) | 0.289 / 0.424 | 4.3% / 8.3% | −38.7% / −36.2% | +17.4% / +35.9% | 6.9% / 7.7% | 50.6% / 49.4% | 0.39 | 100% | 0.020 / 0.525 | 0.290 |
| SOL (T00084) | 0.386 / 0.561 | 7.0% / 12.1% | −40.4% / −37.6% | +29.7% / +55.1% | 5.8% / 12.2% | 50.0% / 50.0% | 0.25 | 100% | 1.107 / −0.384 | 0.384 |
| 3-coin portfolio (T00085) | 0.440 / n/a | 7.8% / n/a | −30.9% / n/a | +33.4% / n/a | n/a | n/a | n/a | n/a | 0.678 / 0.217 | n/a |
| BTC buy & hold (reference) | 0.551 | 16.4% | −67.6% | +79% | 0.1% / 28.2% | 100% long | 1 | 100% | 0.257 / 0.887 | 0.551 |

### 2.3 Article 12: momentum + fixed 2% risk stop (NQ/ES = cash-index CFD proxies)

Cost assumptions:
- NQ/ES: 0.02% per side (ESTIMATED CFD spread + slippage) plus financing (^IRX ± 2.5%)/360 per night and the
  dividend yield.
- BTC: 0.06% per side plus real funding.
- No contract multiplier: CFD notional is fractional.

Published figures (`research/article12/report.md`):

| | NQ (T00098) | ES (T00099) | BTC (T00100) |
|---|---|---|---|
| Sharpe NET / GROSS | 0.003 / 0.170 | 0.066 / 0.258 | 0.632 / 0.791 (T00298 after fix: 0.633) |
| CAGR NET | −0.4% | +0.2% | +7.9% |
| max DD NET | −38.3% | −28.3% | −16.4% |
| cost paid / financing paid (fraction of equity) | 6.7% / 33.4% | 9.6% / 38.2% | 2.5% / 5.7% |
| OOS bps/day | −0.14 | −0.18 | n/a |
| p (mean ≤ 0) | 0.509 | 0.345 | 0.087 (reference only) |

Per-trade metrics **[log]** (R = P&L incl. costs and carry ÷ 2% risk; no GROSS R saved per trade). Each
trade log also holds 1 position still open at the end of the data (`reason == "open"`). It is excluded here,
as in the reports.

| trial | market | trades | win | avg win R | avg loss R | mean R NET | PF (R) | max DD (cum. R) | exposure (days in market) | long n / R | short n / R | IS n / R | OOS n / R | exits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T00098 | NQ | 352 | 30.1% | 1.03 | -0.46 | -0.011 | 0.97 | -19.2 | 99.7% | 173 / 0.123 | 179 / -0.140 | 265 / 0.004 | 87 / -0.056 | {'signal': 325, 'stop': 27} |
| T00099 | ES | 373 | 33.2% | 0.85 | -0.41 | 0.007 | 1.03 | -12.1 | 99.7% | 185 / 0.128 | 188 / -0.111 | 265 / 0.029 | 108 / -0.046 | {'signal': 355, 'stop': 18} |
| T00100 | BTC | 82 | 35.4% | 1.24 | -0.42 | 0.167 | 1.61 | -5.7 | 99.4% | 40 / 0.390 | 42 / -0.046 | n/a | n/a | {'signal': 75, 'stop': 7} |

### 2.4 Article 13: multi-horizon momentum layer 1 (development and holdout)

Costs:
- BTC: engine 0.3.0 with the same costs as 2.1 (real funding).
- NQ/ES: `lab/backtest/futures_d1.py`, micro-contract ESTIMATES. MNQ $2/point and MES $5/point
  (`research/article13/run.py:23`), tick 0.25. Commission $0.62/side = 0.31 points MNQ, 0.124 points MES. Entry
  slippage 1 tick. Stop slippage 1 tick + 0.1 × ATR(14, D1). TP needs a 1-tick trade-through.
- No roll and no carry (cash-index proxy).

Results are in R per contract (fractional size). EV, win rate and max DD (R) match `research/article13/report.md`
and `holdout_report.md`.

R-Sharpe\* **[log]** = annualised Sharpe of the daily sum of NET R on exit days (zero on other days). It uses √365
for BTC and √252 on weekdays for NQ/ES. It is only a scale-free comparison, not an account Sharpe; the article
published none.

| trial | market / variant | period | trades | win | avg win R | avg loss R | EV NET R | EV GROSS R | cost R/tr | PF (R) | R-Sharpe* | max DD (R) | total NET R | exposure | long n / EV | short n / EV | train n / EV | valid. n / EV | ambig. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T00101 | BTC B+L | 2021-01..2025-12-02 | 59 | 37.3% | 2.10 | -1.08 | 0.106 | 0.171 | fees 0.031, funding paid 0.022 | 1.16 | 0.25 | -8.4 | 6.2 | 55.1% | 33 / -0.248 | 26 / 0.555 | 23 / 0.018 | 36 / 0.162 | 0.00% |
| T00102 | BTC B | 2021-01..2025-12-02 | 69 | 37.7% | 2.05 | -1.08 | 0.102 | 0.170 | fees 0.028, funding paid 0.030 | 1.15 | 0.25 | -9.4 | 7.0 | 65.3% | 44 / -0.109 | 25 / 0.472 | 34 / 0.119 | 35 / 0.085 | 0.00% |
| T00103 | BTC A+L | 2021-01..2025-12-02 | 74 | 32.4% | 2.04 | -1.05 | -0.050 | 0.015 | fees 0.023, funding paid 0.032 | 0.93 | -0.14 | -16.4 | -3.7 | 64.6% | 44 / 0.111 | 30 / -0.285 | 28 / 0.157 | 46 / -0.175 | 0.00% |
| T00104 | BTC A | 2021-01..2025-12-02 | 77 | 35.1% | 2.04 | -1.06 | 0.025 | 0.095 | fees 0.022, funding paid 0.039 | 1.04 | 0.07 | -13.0 | 1.9 | 78.9% | 49 / 0.038 | 28 / 0.002 | 30 / 0.053 | 47 / 0.007 | 0.00% |
| T00105 | NQ B+L | 2000-06..2025-12-02 | 198 | 36.4% | 2.10 | -1.14 | 0.039 | 0.117 | 0.078 | 1.05 | 0.07 | -20.5 | 7.6 | 45.4% | 144 / 0.156 | 54 / -0.275 | 144 / 0.049 | 54 / 0.010 | 0.51% |
| T00106 | NQ B | 2000-06..2025-12-02 | 231 | 33.3% | 2.11 | -1.14 | -0.061 | 0.028 | 0.088 | 0.92 | -0.12 | -28.2 | -14.0 | 51.8% | 158 / 0.074 | 73 / -0.352 | 174 / -0.083 | 57 / 0.007 | 0.87% |
| T00107 | NQ A+L | 2000-06..2025-12-02 | 137 | 39.4% | 2.05 | -1.08 | 0.154 | 0.191 | 0.037 | 1.23 | 0.23 | -14.7 | 21.1 | 50.4% | 102 / 0.271 | 35 / -0.188 | 93 / -0.007 | 44 / 0.493 | 0.00% |
| T00108 | NQ A | 2000-06..2025-12-02 | 158 | 38.0% | 2.06 | -1.08 | 0.113 | 0.152 | 0.039 | 1.17 | 0.18 | -16.9 | 17.8 | 58.1% | 106 / 0.218 | 52 / -0.102 | 105 / 0.023 | 53 / 0.291 | 0.00% |
| T00109 | ES B+L | 2000-06..2025-12-02 | 185 | 36.2% | 2.07 | -1.10 | 0.045 | 0.119 | 0.074 | 1.06 | 0.08 | -19.2 | 8.3 | 42.8% | 120 / 0.164 | 65 / -0.175 | 137 / -0.008 | 48 / 0.196 | 0.00% |
| T00110 | ES B | 2000-06..2025-12-02 | 221 | 33.5% | 2.07 | -1.11 | -0.043 | 0.036 | 0.079 | 0.94 | -0.08 | -29.3 | -9.5 | 49.2% | 128 / 0.083 | 93 / -0.217 | 165 / -0.137 | 56 / 0.232 | 0.00% |
| T00111 | ES A+L | 2000-06..2025-12-02 | 145 | 38.6% | 2.06 | -1.07 | 0.138 | 0.189 | 0.051 | 1.21 | 0.21 | -16.6 | 20.0 | 48.9% | 100 / 0.272 | 45 / -0.161 | 100 / -0.001 | 45 / 0.447 | 0.00% |
| T00112 | ES A | 2000-06..2025-12-02 | 171 | 35.1% | 2.06 | -1.07 | 0.028 | 0.081 | 0.053 | 1.04 | 0.05 | -23.0 | 4.8 | 55.9% | 109 / 0.163 | 62 / -0.210 | 121 / -0.081 | 50 / 0.291 | 0.00% |
| T00167 | BTC B+L | holdout 2025-12-03..2026-12-02 | 12 | 33.3% | 2.11 | -1.01 | 0.030 | 0.036 | fees 0.017, funding paid -0.017 | 1.04 | 0.08 | -5.1 | 0.4 | 52.2% | 1 / -1.131 | 11 / 0.135 | n/a | n/a | 0.00% |
| T00168 | BTC B | holdout 2025-12-03..2026-12-02 | 23 | 26.1% | 2.12 | -1.03 | -0.211 | -0.178 | fees 0.029, funding paid -0.007 | 0.72 | -0.80 | -10.3 | -4.8 | 45.7% | 12 / -0.528 | 11 / 0.135 | n/a | n/a | 0.00% |
| T00169 | BTC A+L | holdout 2025-12-03..2026-12-02 | 13 | 46.2% | 2.09 | -1.03 | 0.411 | 0.431 | fees 0.019, funding paid -0.005 | 1.74 | 0.97 | -2.3 | 5.3 | 69.4% | 3 / -0.051 | 10 / 0.550 | n/a | n/a | 0.00% |
| T00170 | BTC A | holdout 2025-12-03..2026-12-02 | 15 | 46.7% | 2.08 | -1.02 | 0.426 | 0.443 | fees 0.019, funding paid -0.007 | 1.78 | 1.07 | -3.1 | 6.4 | 75.8% | 4 / -0.292 | 11 / 0.687 | n/a | n/a | 0.00% |
| T00171 | NQ B+L | holdout 2025-12-03..2026-12-02 | 7 | 28.6% | 2.27 | -1.08 | -0.120 | -0.076 | 0.043 | 0.84 | -0.24 | -2.2 | -0.8 | 31.5% | 7 / -0.120 | 0 / n/a | n/a | n/a | 0.00% |
| T00172 | NQ B | holdout 2025-12-03..2026-12-02 | 7 | 28.6% | 2.27 | -1.07 | -0.113 | -0.076 | 0.036 | 0.85 | -0.22 | -2.2 | -0.8 | 40.3% | 6 / 0.046 | 1 / -1.063 | n/a | n/a | 0.00% |
| T00173 | NQ A+L | holdout 2025-12-03..2026-12-02 | 9 | 22.2% | 1.33 | -1.06 | -0.529 | -0.489 | 0.040 | 0.36 | -1.42 | -5.2 | -4.8 | 39.7% | 7 / -0.586 | 2 / -0.330 | n/a | n/a | 0.00% |
| T00174 | NQ A | holdout 2025-12-03..2026-12-02 | 8 | 37.5% | 1.55 | -1.03 | -0.064 | -0.042 | 0.022 | 0.90 | -0.14 | -3.1 | -0.5 | 44.6% | 5 / -0.377 | 3 / 0.458 | n/a | n/a | 0.00% |
| T00175 | ES B+L | holdout 2025-12-03..2026-12-02 | 9 | 22.2% | 2.02 | -1.10 | -0.409 | -0.335 | 0.074 | 0.52 | -1.00 | -4.7 | -3.7 | 38.6% | 9 / -0.409 | 0 / n/a | n/a | n/a | 0.00% |
| T00176 | ES B | holdout 2025-12-03..2026-12-02 | 9 | 22.2% | 2.02 | -1.10 | -0.409 | -0.335 | 0.074 | 0.52 | -1.00 | -4.7 | -3.7 | 38.6% | 9 / -0.409 | 0 / n/a | n/a | n/a | 0.00% |
| T00177 | ES A+L | holdout 2025-12-03..2026-12-02 | 4 | 25.0% | 2.01 | -1.05 | -0.283 | -0.246 | 0.037 | 0.64 | -0.51 | -2.1 | -1.1 | 53.7% | 3 / -0.029 | 1 / -1.044 | n/a | n/a | 0.00% |
| T00178 | ES A | holdout 2025-12-03..2026-12-02 | 5 | 60.0% | 2.01 | -1.05 | 0.787 | 0.809 | 0.022 | 2.88 | 1.22 | -1.1 | 3.9 | 57.5% | 3 / -0.029 | 2 / 2.012 | n/a | n/a | 0.00% |

- Published p (max over blocks 5/10/20) and Holm (12): development smallest raw p = 0.22, Holm = 1.0 for all 12.
- Holdout: Holm = 1.0, except ES A at p = 0.0 with 5 trades. That value is a degenerate bootstrap (block ≥ n), not
  evidence.
- Sensitivity T00113–T00148: EV between −0.15R and +0.15R, smallest raw p = 0.126.

### 2.5 Article 14: event study (GROSS, no trades)

Source: `research/article14/report.md` and `holdout_report.md`. These are GROSS bps from the open after the event,
with no SL/TP. Trade metrics (win rate in R, PF, Sharpe, DD) do not exist.

| sample | events per test | 4h mean bps (bias-aligned) | hit rate | without bias filter | p vs 12 bps (max over blocks) | Holm (18) |
|---|---|---|---|---|---|---|
| development 2021-01 → 2025-12-02 | 9–111 | −17.2 to +39.4 (sign flips between train and validation) | 0.40–0.53 | −8 to +9 bps (123–1,080 events) | ≥ 0.54 | 1.0 for all 18 |
| holdout 2025-12-03 → 2026-12-02 | 0–30 | −38.5 to +130 | 0.25–0.69 | −21 to +13 bps (29–251 events) | 0.0 for M15 AR2 with 3 events (degenerate) | 1.0, except M15 AR2 = 0 (degenerate), M15 AR1 = 0.787 |

---

## 3. Verdict per strategy

| strategy | market(s) | edge after costs? | statistical evidence | trials in the family / total at the time |
|---|---|---|---|---|
| ICT FVG grid (Module 5) | BTC | **No** | NET mean R −0.32 to −0.02 (first/fixed); CIs mostly below 0; Holm p = 1 for all 64; `farthest` driven by 1–3 trades, OOS negative in all 10 | 64 / 64 |
| Article 1: trend filter | BTC | **No** (filter does not help) | OOS diff Holm p 0.65–1.0; CIs contain 0 | 4 / 68 |
| Article 2: wide stop | BTC | **No** | OOS mean NET R +0.08 to +0.11 (L0), CI [−0.13, +0.35] / [−0.08, +0.25], Holm p ≥ 0.66; best full-period t = 1.47 vs reference 3 | 4 / 72 |
| Article 3: frozen candidate | ETH, SOL | **No** (rejected by the declared rule) | pooled −0.005R, CI [−0.067, +0.055], p = 0.586 | 2 / 74 |
| Article 4: reaction entry | BTC, ETH, SOL | **No** (ICT line closed) | pooled −0.027R, CI [−0.079, +0.027], p = 0.835; reaction − none = −0.044R, p = 0.856 | 3 / 77 |
| Article 9: tsmom vol target | BTC (primary), ETH, SOL | **No** (does not beat buy & hold) | BTC Holm p 0.367 (mean ≤ 0) and 0.527 (Sharpe ≤ B&H); Sharpe diff CI [−1.26, +1.26] | 4 / 85 |
| Article 12: momentum + 2% stop | NQ, ES (BTC reference) | **No** | NQ p 0.509, ES p 0.345 (NET Sharpe 0.00 / 0.07); Holm over the declared family not computable (EUR/USD and portfolio never run); BTC p 0.087 (82 trades, reference) | 3 / 100 |
| Article 13 layer 1 | BTC, NQ, ES | **No** | Holm p = 1.0 for all 12; t ≤ 1.17 (reference 3); BTC 59–77 trades < declared minimum 100; sensitivity raw p ≥ 0.126; holdout no pass (4–23 trades per variant) | 12 + 36 + 12 holdout / 112 → 148 → 178 |
| Article 14 step 1 (LB/AR proxies) | BTC | **No** (no GROSS edge even before costs) | Holm p = 1.0 for all 18; unconditional 4h means −8 to +9 bps < 12 bps hurdle; holdout same | 18 + 18 holdout / 166 → 197 |
| Articles 7, 11 (archived) | BTC; NQ/ES proxies | **No** | Creamer S1 NET −0.27R (GROSS −0.02R); trend-cycle Holm p = 1.0 for 8/8 | 4 + 12 / 97 |

- No strategy passed tier B or tier C.
- The holdout was opened once, on 2026-12-07, for rules that had **not** passed (`research/holdout_opening.md`). It
  is no longer a holdout for price or volume ideas on BTC, NQ or ES.
- Deflated Sharpe: not computed (SPEC marks it [MỞ RỘNG]). With 304 trials, any single positive raw p below about
  0.0002 would be needed to survive a Bonferroni-style correction; nothing comes close.

---

## 4. Independent code review of the engines

Tags: **BUG** = deviates from SPEC or gives a wrong number; **RISK** = assumption or simplification that can bias
results; **OK** = verified. The line numbers are those in the working tree on 2026-12-09, after fixes B1/B2 from
`research/h1r/h1r_funding_engine_audit.md`.

### Look-ahead and unclosed candles

- **OK.** `engine.py:112–130`: the setup is decided at the close of bar t and filled at `o[k]` with k = t + 1. The
  liquidation buffer uses ATR at t (`:138`, `:146`). ATR is causal Wilder smoothing (`lab/signals/structure.py:6–10`).
  Stop slippage uses ATR at j − 1 (`:165`).
- **OK.** `futures_d1.py:44–49`: fill at `o[t+1]`. Open-gap checks run only for j > k (`:62–64`).
- **OK.** `stops.py:102–109`: the decision at the close of i uses `direction[i]` and `sigma_next[i]` only; it
  executes at the next open (`:72–82`).
- **OK.** `daily.py:26`: `weights.shift(1)`, so the weight decided at t is held on t + 1.
- **OK.** The forecast is indexed by its target day:
  - `lab/signals/volatility.py:1–2` (convention), `:128–147` and `:196–210` (re-fit uses returns before day i only).
  - `momentum.py:16–23` therefore uses `shift(-1)` correctly: the forecast for t + 1 is known at the close of t.
  - Article 12 does the same (`research/article12/run.py:44`).
- **OK.** `mtf.py:5–14` `align_closed` exposes a higher-timeframe bar only after open + freq. Article 13 uses a 1D
  lag for BTC (open-time index) and 0 for the indices (close-time index, 16:00 NY → UTC), at
  `research/article13/run.py:41, 52`.
- **OK.** Unclosed candles in backtests:
  - Research data is cut at the holdout start by `lab/data/store.py:56–61`.
  - Downloads stop at the end of yesterday (`lab/data/download.py:84`), so no in-progress bar enters a backtest.
  - The live path has its own INCOMPLETE checks (`lab/live/checks.py:21–23`); not reviewed here.

### Costs

- **OK.** `engine.py`: entry slippage `:130`; taker fee in `:157`; stop fill at the stop or the gapped open, minus
  max(0.02%, 0.1 × ATR) and taker `:163–166`; TP maker with no slippage `:167–169`; liquidation loses the whole
  margin `:176`; NET `:178`.
- **OK.** `futures_d1.py`: commission in points `:36`, charged both sides `:83`; entry slippage 1 tick `:49`; stop
  slippage `:77`; TP and stop rounded outward to the tick `:50, :58`.
- **OK.** `daily.py:42`: cost × |Δw|.
- **RISK R1.** `daily.py:40–42`: return = w × (close/open − 1), and cost on |Δw| ignores weight drift. This is valid
  for 24/7 crypto, where open(t+1) ≈ close(t). It would be wrong for session markets (not used there).
- **BUG.** `stops.py:91–94`: an intraday stop fills **exactly at the stop**. The only exit cost is the flat
  `cost_rate` of `:52`, the same as for a signal exit.
  - SPEC §4 "Khớp lệnh stop [BẮT BUỘC]" requires fill = trigger + adverse slippage that grows with volatility.
    `engine.py:165` and `futures_d1.py:77` implement this; `stops.py` does not.
  - Affects article 12 (and `lab/live/daily.py`).
  - Test: `tests/test_backtest_review_20261209.py::test_intraday_stop_fill_includes_volatility_scaled_slippage`,
    `xfail(strict=True)`. Checked with `--runxfail`: it fails on `assert 97.0 < 97.0`.
  - Impact estimate: stop exits are only 27 / 18 / 7 of 352 / 373 / 82 trades (7.7% / 4.8% / 8.5%). 0.1 × ATR on a
    3σ stop is about 0.04R per stopped trade, i.e. ≈ 0.003R per trade. **No conclusion changes.** Not fixed (out of
    scope for a read-only review).
- **RISK R2.** CFD costs (0.02% per side, ^IRX ± 2.5% financing), the MNQ/MES commission of $0.62, and the MMR of 0.4%
  are ESTIMATED / UNVERIFIED on a real account (SPEC §9; article 12 design "Costs"; article 13 design §5).

### Funding timing (after B1/B2)

- **OK.**
  - `engine.py:171–172`: events with entry open + exec_delay ≤ fundingTime < close of the exit bar; sign
    −side × rate × qty × mark. `exec_delay` is bounded at `:103–105`.
  - `stops.py:20–29` `split_funding`: the 00:00 event goes to the overnight position (`:64`); the 08/16 events go
    to the position held after the open (`:87`).
  - `daily.py:35–38`: an event before open + delay is paid by the previous weight.
  - `futures_d1`: no funding (correct for CME).
  - Real `fundingTime` and rate are used everywhere; no 8 h assumption.
- **RISK R3.** `engine.py:171`: funding stamped *inside* the exit bar is charged even when the exit came at that
  bar's gapped open. This is a stated convention. It is not always conservative, because a negative rate is a
  receipt.
- **RISK R4.** `stops.py:87–94`: a position stopped intraday pays that day's 08/16 events (stated convention).
  Effect ≤ 0.001 Sharpe (T00298).

### SL/TP same-bar ambiguity

- **OK.**
  - `engine.py:56–70` finds the first bar with any hit. `:161–169` takes liquidation → stop → TP (worst case) and
    flags `ambiguous` at `:181`. Liquidation is taken only on a mark gap beyond it or when the stop did not trigger
    (SPEC §4 note).
  - `futures_d1.py:62–71`: gapped open first, then stop before TP; TP needs a 1-tick trade-through (`:68`).
  - Measured ambiguity: ICT ≤ 0.85%, A13 BTC 0%, NQ 0.5–0.9%, ES 0%. All are below the 5% SPEC trigger.
- **RISK R5.** `engine.py:161–169` does not check whether the bar *opened* beyond the TP before applying stop-first.
  `futures_d1.py:64` does check. So a bar that gaps through the TP and later touches the stop is booked as a stop.
  This is pessimistic, and practically impossible on continuous 24/7 M15 bars.
- **RISK R6.** `engine.py:63, :167–169`: the TP limit fills on a touch (`high ≥ tp`), with no queue or trade-through
  rule, unlike `futures_d1.py:68`. This is mildly optimistic, about 37% of the exits in A13 BTC.

### Liquidation and margin

- **OK.** `engine.py:145`: isolated tier-1 formula. `:146` rejects a trade unless liquidation is ≥ 1 ATR beyond the
  stop. `:149` caps leverage. `:161–162, :176` book a liquidation as the loss of the margin, triggered by mark.
  0 liquidations in all ICT/A13 arms reviewed.
- **RISK R7.** `engine.py:152`: the margin check sums the open trades' margin against realized equity. It ignores
  their unrealized losses (relevant for max-open-3 grid trials only).
- **RISK R8.** `daily.py:47–49`: liquidation is only *flagged*, never applied to the return. 0 flags in
  T00082–T00084, so there is no effect, but a future run would not lose the account if it were hit.
- **RISK R9.** `stops.py`: no margin or liquidation model. Leverage ≤ 3× with a 3σ stop, so the risk is low. CFD
  stop-out is not modelled.
- **RISK R10.** `futures_d1.py`: no margin and fractional contracts. R per contract does not show that ~$200 cannot
  hold one MNQ/MES at 1–3% risk (article 13 design §8).

### Metrics and data

- **RISK R11.** `metrics.py:8–11, 28–35`: Sharpe and max DD are computed from equity realized at exit, with no
  mark-to-market. Volatility and drawdown are understated for long-held trades (ICT exposure up to 88%; the
  `farthest` arms held for months). The published ICT Sharpe and DD in §2.1 are therefore optimistic in magnitude.
  The signs and conclusions do not change.
- **RISK R12 (data, new, not in any data-quality report).** In `NDX_1d` / `SPX_1d` (Yahoo), the **^GSPC open equals
  the previous close** on 94–98% of days in 2000–2005 and on 9–26% in 2011–2013 (2006: 43%, 2007: 16%). ^NDX: 17% in 2000
  only. **[log]**
  - Affected trades: 114 of 374 ES entries in article 12 (T00099), and 37–60 ES entries per variant in article 13
    (T00109–T00112).
  - On those days the "open" fill is really the decision-day close, which cannot be traded after the decision.
    Gap-through-stop is also invisible on those days.
  - EV of those trades: −0.09 to +0.10R, similar to the rest. **No conclusion changes**, but ES fills before 2006
    are not realistic.
- **RISK R13.** NQ/ES are cash-index proxies: no overnight session, no roll, larger opening gaps than futures. This
  is stated in the article 12/13 designs.

---

## 5. What remains untested

- The owner's actual tier-2 setups (Absorption Rejection, Liquidity Breakout) with order-book components. L2 is
  self-recorded only from 2026-12-07; RQ-E1 to RQ-E7 and RQ-P1 to RQ-P7 are open.
- Article 14 step 2: a real SL/TP backtest of any tier-2 setup. It was never declared, because step 1 failed.
- Article 13 layers 2a–e, 3 and 7 (19 declared tests) and the intraday entry layer (2–3 trades/week as the owner
  trades). Not run.
- Article 12: EUR/USD and the portfolio trial (data source pending). Holm over the declared family is therefore
  still uncomputed.
- NQ/ES intraday data of any kind: UNAVAILABLE (no international payment card).
- H1-R: not run.
- A 1-minute ordering check for ambiguous bars. Not needed, because every arm is ≤ 5%.
- A fresh, untouched holdout for price or volume ideas. None exists: the 2025-12-03 → 2026-12-02 window is spent.
