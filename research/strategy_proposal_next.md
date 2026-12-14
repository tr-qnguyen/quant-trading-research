# Next strategy-research phase — proposal for owner review (2026-12-08, NOT declared, NOT run)

Status: proposal only. No code, no trial, no data download made for it. If approved, it becomes
`research/article16/design.md` (declared before any result) and only then is run.

## 1. What the existing evidence supports (measured facts, `SPEC.md` §10, `research/trials.csv`, 294 trials)

| component | evidence | verdict |
|---|---|---|
| ICT FVG entries (articles 1–4) | 3,231 trades BTC/ETH/SOL, mean −0.027R NET (CI −0.08 → +0.03), closed by the declared rule | no edge |
| Order flow / footprint / absorption (5, 6, 10, 14) | 0 of 18+ declared rules significant after Holm; best effects 1–2 bps vs ≈ 12 bps cost; holdout run (14) also negative | no edge |
| Time-series momentum, multi-timeframe bias (9, 12, 13) | Holm p 0.37 → 1.0; holdout run (13) negative | no edge |
| Owner's H4 trend-cycle rule (11) | no variant passed on BTC; archived | no edge |
| **Volatility forecasting** (8, 15, v3) | EWMA94 beats the 30-day average on QLIKE (BTC Holm p 0.025, art. 8); GJR-N beats EWMA94 on NQ/ES (Holm p ≤ 1.9e−4); tails under-predicted for every model | **the only component with significant out-of-sample evidence** — but it predicts *risk*, not *direction* |
| Vol-targeted long, as a side arm of article 9 (T00082–T00084, 2022-02 → 2025-12-02) | Sharpe BTC 0.63 vs B&H 0.55; ETH 0.41 vs 0.29; SOL 0.70 vs 0.65; max DD −46 % vs −68 / −72 / −91 %; turnover ≈ 7–11 ×/yr; **funding paid 20.8 % (BTC)**; mean exposure 0.38–0.73 | same direction on 3 coins, **not tested for significance**; the DD reduction is largely explained by the lower average exposure |

Consequence: no directional signal in this project has evidence. Combining failed components (ICT + momentum + order
flow + volatility) cannot create evidence that none of them has alone; that design is not proposed.

## 2. Hypothesis (one primary, stated before testing)

**H1 — volatility-managed BTC long exposure.** Holding BTCUSDT perp long with weight
`w_t = min(σ* / σ̂_t, 1)` (σ̂_t = EWMA λ 0.94 daily forecast from closes ≤ t, σ* = 40 %/yr fixed from article 9, not
re-tuned), rebalanced daily, earns a positive **Moreira–Muir alpha** against the unmanaged 1× long, net of fees,
slippage and real funding:

`r_managed,t = α + β · r_BTC,t + ε_t`, H0: α ≤ 0, HAC (Newey–West) standard error.

Why alpha and not "Sharpe higher than B&H" or "smaller drawdown": alpha is scale-free (a constant 0.6× position has
α = 0), so it does not reward simply holding less BTC. Drawdown and realized-volatility results are reported as risk
measurements, not as evidence of edge.

What H1 does **not** assume: that BTC goes up, or that any timing signal works. It only uses the fact that volatility
is persistent and forecastable (measured).

## 3. Strategy split (each layer separate, only one is new)

| layer | primary design | note |
|---|---|---|
| signal (direction) | none: always long (w ≥ 0) | direction has no evidence (§1); kept out on purpose |
| entry timing | D1 close 00:00 UTC → trade at the next open (SPEC §4) | no intraday timing; article 10 found waiting costs ≈ 12 bps |
| exit logic | none discretionary; exposure changes only by the daily rebalance | no stop-loss rule to tune |
| risk management | σ* target, cap 1× (no leverage → no liquidation path), funding at real `fundingTime` | σ̂ is used only to scale size, **never as a loss bound** (tail calibration FAILED, review §I) |

## 4. Benchmarks and ablations (one change each, all declared)

| id | change vs primary | question |
|---|---|---|
| B0 | buy & hold 1× | benchmark of the alpha regression |
| B1 | constant weight = mean weight of the primary over the *training* part only | is any gain more than "hold less"? (risk report only) |
| A1 | σ̂ = 30-day rolling std (RW30) instead of EWMA94 | does forecast quality matter? (EWMA beat RW30 on QLIKE) |
| A2 | rebalance only if \|Δw\| > 0.10 | cost / turnover |
| A3 | cap 2× (article 9 setting) with liquidation check (SPEC §4) | does leverage add α net of funding? |

Holm family = H1 + A1 + A2 + A3 (4 tests). A directional filter (e.g. 120-day momentum) is **not** in this family;
it would be a separate, later test only if H1 passes, and its prior evidence is negative.

## 5. Data and out-of-sample plan (the main constraint)

Fact: BTC/ETH/SOL 2022-02 → 2025-12-02 already showed this arm (article 9), and the 2025-12-03 → 2026-12-02 holdout
was opened on 2026-12-07 (for other rules). There is therefore **no untouched BTC period inside 2021 → 2026**.

| stage | data | status of the data |
|---|---|---|
| S1 replication, rule frozen | BTCUSDT perp from its earliest free archive month (perp listed 2019-09; first Vision month to be checked) → 2020-12; never loaded; includes the 2020-03 crash, SPEC §7 stress | unseen |
| S1 | 2025-12-03 → 2026-12-02 for BTC | opened holdout, never used for this rule: reported separately, labelled "previously opened" |
| S1 cross-asset | Binance USD-M perps listed before 2021-01, chosen by a fixed rule before loading (e.g. the 8 earliest-listed USD-M perps, excluding BTC/ETH/SOL) | unseen for this rule |
| S2 | BTC forward from 2026-12-03, paper only, no orders | truly prospective; slow |

## 6. Sample size and power (assumption-based, to set expectations)

- Daily returns: BTC ≈ 2020-01 → 2026-12 ≈ 2,500 days (≈ 7 years). The alpha t-stat ≈ appraisal ratio × √years.
  Published appraisal ratios for vol-managed portfolios are ≈ 0.2–0.5 (assumption, from equity factors; later work,
  e.g. Cederburg et al. 2020, finds the out-of-sample gain often disappears). At 0.4: t ≈ 1.1 on BTC alone;
  t ≈ 3 needs ≈ 56 years. Crypto perps are highly correlated (ρ ≈ 0.7–0.8), so pooling 8 coins adds the power of
  only ≈ 1.3 independent assets.
- **Expected outcome stated in advance: H1 is likely to be "not significant" even if the effect is real.** A
  negative or inconclusive result is a valid result (SPEC). It must not trigger re-tuning of σ*, λ or the cap.
- Reporting minimums: alpha and Sharpe only with ≥ 250 trading days per period; tail measures (CVaR 1 %) only with
  ≥ 1,000 days; block bootstrap at several block lengths (SPEC §6 tier B).

## 7. Statistical safeguards

Holm over the 4 declared tests; t ≈ 3 as the reference (SPEC §6); every run logged in `research/trials.csv`
(currently 294); Deflated Sharpe with the number of sizing trials (T00082–T00085 + new); report GROSS and NET;
kill rule declared before running: if the α CI includes 0 in S1, H1 is "not supported" and the sizing layer is used
(if at all) only as risk control, with no edge claim.

## 8. Why this rather than the alternatives

1. It is the only line built on a component with significant out-of-sample evidence (volatility persistence).
2. It is the simplest possible strategy (no direction, no intraday timing, no exits to tune), so few trials.
3. It reuses existing code (`lab/backtest/daily.py`, `lab/signals/volatility.py`, the article 9 runner); new code is
   only the alpha regression and the data loader for the extra years / coins.
4. Alternatives re-test ideas already rejected with declared rules (ICT, order flow, momentum, trend cycle), or need
   data the owner cannot buy (CME intraday, L2).

Honest limits: (a) power is low (§6), so the likely answer is "inconclusive"; (b) the gain may be only lower exposure
plus less funding, which is risk control, not edge; (c) BTC history covers few regimes (SPEC §8); (d) the forecast
tails are known to be too thin, so a 1×-capped long can still lose far more than σ̂ suggests in one day.

## 9. Decisions needed from the owner (not chosen by Claude)

1. Approve H1 as article 16, or reject the whole line (a valid choice given §6).
2. Cap: 1× (proposed primary) or 2× (article 9).
3. Allow the free download of BTCUSDT perp before 2021-01 and of the extra perps (disk: daily bars only, small).
4. The fixed rule for choosing the extra coins.
