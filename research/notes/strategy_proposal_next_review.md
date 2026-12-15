# Independent review of H1 (`research/notes/strategy_proposal_next.md`) — 2026-12-08

Scope: a critical review before any implementation. No strategy code, no download, no trial, no change to models,
forecasts, the dashboard or the proposal itself (left as written; this file supersedes it where they differ).
Method: own review, plus one independent counter-review subagent (read-only); its findings were re-checked in the
code. Labels: **[fact]** read in a file or computed; **[derived]** algebra; **[assumption]** not verified.

## 1. Verdict: **REJECT H1 as written** (an alpha/edge hypothesis); a re-scoped risk-control experiment (H1-R, §6) is testable

H1 cannot be decided with the data the project can get: the expected t-statistic of its alpha on genuinely unseen
data is ≈ 0.35–0.5 (§2.3). Running it would produce an answer that is uninformative whatever its sign. What *is*
testable is whether volatility scaling controls risk, which needs no edge claim.

## 2. Critical flaws

### 2.1 H1 is a bet on direction, contrary to the proposal (§2 "does not assume that BTC goes up") [derived]

Write r_t = μ_t + σ_t z_t and w_t = c/σ_t (uncapped). Then:
- μ_t ≡ 0 gives managed return c·z_t, uncorrelated with the mean: **α = 0 exactly**.
- μ_t = kσ_t (constant conditional Sharpe) gives α = ck·(1 − E[σ]² / (k²Var σ + E[σ²])), positive only if **k > 0**.
- In general the mean-variance optimal weight is ∝ μ_t/σ_t². Inverse-volatility scaling beats a constant weight
  only if μ_t/σ_t² falls as σ_t rises, i.e. the expected return grows more slowly than the variance.

So α > 0 needs (a) a positive expected BTC return and (b) a weak risk-return trade-off. Neither was measured. Better
QLIKE scores (article 8, article 15) show that **variance** is forecastable, which guarantees that realized
volatility is stabilised. They say nothing about μ_t, so they do not support an expected alpha. This was the
proposal's main argument, and it does not hold.

### 2.2 H1 is not the rule whose results it cites [fact]

Article 9 used the **GARCH** forecast (`research/article9/run.py:27`) and a **2× cap**
(`lab/signals/momentum.py:7`, `target_weights`). H1 uses EWMA94 and a 1× cap. The Sharpe of 0.631 (article 9 report,
BTC vol-target long, T00082) is not evidence for H1. EWMA was also picked after articles 8 and 9 had been seen, and
on article 8's QLIKE GARCH scored better (0.466 vs 0.492, SPEC §10).

The article 9 gain is also not stable inside its own sample [fact: report row BTC; derived AR at ρ = 0.9]:

| period | managed Sharpe | buy & hold Sharpe | implied AR |
|---|---|---|---|
| 2022-02 → 2023 (IS) | 0.421 | 0.257 | ≈ 0.43 |
| 2024 → 2025-12-02 (OOS) | 0.826 | 0.887 | ≈ 0.06 |

The advantage comes from the 2022 bear market (one regime).

### 2.3 Power was overstated [derived from facts]

Implied appraisal ratio from article 9 (BTC, 3.84 years): AR = (0.631 − ρ·0.551)/√(1 − ρ²) ≈ 0.31–0.35 for
ρ = 0.80–0.95 (ρ assumed; it was not saved). This is in-sample and optimistic. Expected t = AR × √years:

| data | years | expected t at AR 0.31 |
|---|---|---|
| genuinely unseen: BTCUSDT perp before 2021 | ≈ 1.3 | ≈ 0.35 |
| + one year forward | ≈ 2.3 | ≈ 0.47 |
| all data, mostly already seen | ≈ 7 | ≈ 0.82 |
| needed for t = 1.645 / t = 3 | ≈ 28 / ≈ 94 | |

One-sided power at 5 % is ≈ 10 % on the unseen data and ≈ 0 against the t ≈ 3 reference.

The proposal's "AR 0.2–0.5" came from equity literature and was not verified. Moreira & Muir (2017) and Cederburg
et al. (2020) are cited from memory, not checked. **Consequence: an insignificant α would not show that the effect is
absent.** The proposal's kill rule (§7, "CI includes 0 → not supported") would wrongly read it that way.

### 2.4 Cross-asset perps are not independent evidence for an α test [fact + assumption]

They share BTC's calendar and volatility regimes (2020-03, 2022), and their 2021+ data overlaps the BTC/ETH/SOL period
already seen. The effective sample is driven by the correlation of the *alpha residuals*, which is unknown and very
likely high. "Earliest-listed" also needs a rule for delisted coins (survivorship). Cross-asset results are
robustness checks only.

## 3. Mathematical and implementation corrections (required before any implementation)

| # | issue | evidence | correction |
|---|---|---|---|
| C1 | units unstated: σ* is annual (40 %/yr), σ̂ is **daily** (`ewma_variance` on daily r², `lab/signals/volatility.py:29-37`); without conversion w is always 1 | [fact] | w_t = min(0.40/√365 / σ̂_{t+1\|t}, 1), as `momentum.target_weights` already does |
| C2 | indexing: in the code σ̂ at row t is the forecast *for* day t (returns ≤ t−1); the proposal says "from closes ≤ t" | [fact] | reuse `target_weights`: forecast for t+1 = `var.shift(-1)` at row t (known at the close of t). No look-ahead: EWMA seed = mean of the first 30 r², and h[t+1] uses r ≤ t (`volatility.py:33-36`) |
| C3 | **pre-existing bug, reported separately, not fixed (outside scope):** `lab/backtest/daily.py:22-26` charges every funding of day d, including 00:00, at the new weight w_d. Execution happens at the 00:00 open, i.e. seconds after the 00:00 funding time (latency 1–8 s, C.2b), so the position held at 00:00 is w_{d−1}. SPEC §4: funding only on the position held at `fundingTime` | [fact] | charge each funding event at the weight held at its timestamp; test first. Estimated effect on article 9: mean \|Δw\| ≈ 0.019/day × the 00:00 share of ≈ 7 %/yr funding ≈ **0.04 %/yr** [derived], negligible there but not for a small α |
| C4 | turnover ignores weight drift (`daily.py:21`) | [fact] | cost on \|w_t − w_{t−1}·(1+r_t)/(1+r_p,t)\|; the constant-weight benchmark also pays its daily rebalance |
| C5 | "Moreira–Muir alpha" is the wrong name: MM scale by inverse *variance*, uncapped | literature [assumption: from memory] | call it vol targeting (Barroso & Santa-Clara style) |
| C6 | B1 "mean weight over the training part": there is no training part; computed on the evaluation data it is look-ahead; for α it is redundant (a constant weight has α = 0) | [fact] proposal §4 / §5 | fix w0 now from forecasts only, no returns: **w0 = 0.79** = mean of min(0.40/σ̂_ann, 1) on 2021-02 → 2026-12 [fact, computed 2026-12-08] |
| C7 | decision rules disagree: Holm at 5 %, t ≈ 3, Deflated Sharpe (which tests Sharpe, not α, with a hand-picked trial count) and an unadjusted-CI kill rule; ablations have no stated null | [fact] proposal §4, §7 | one primary test with one declared rule; ablations descriptive, no Holm; no DSR |
| C8 | regression return series undefined (with or without funding) | [fact] | both series NET of their own funding and costs; state it |
| C9 | A1 called "30-day std" but `rw_forecast` is the mean of r² (no demeaning, `volatility.py:21-22`) | [fact] | correct the label |
| C10 | data before 2021 unverified: klines / funding / mark start month on Binance Vision unknown; funding `mark_price` is NaN before 2023-10-31 (SPEC §10) | [fact] | check availability first; if funding is missing, that period is dropped, not filled (CLAUDE.md: no substitute prices without approval) |

## 4. Is the 1× cap appropriate?

Yes, for this owner (≈ 5M VND, no liquidation path, no leverage model needed), but it changes what is tested.

Measured on EWMA94 forecasts only (no returns used) [fact]: the cap binds on **28 %** of days 2021-02 → 2026-12 and
on **≈ 50 %** in 2025–2026 (BTC σ̂ median ≈ 0.40/yr ≈ σ*); mean weight 0.79. In the current regime the rule is
"hold 1×, de-risk in volatility spikes". It differs from buy & hold mostly in high-volatility weeks, which lowers
power further. Keep 1×. A 2× variant would need the liquidation and mark-price machinery and has no prior evidence
either.

## 5. Should BTC alone be tested first?

Yes. BTC is the only traded asset, and other perps add little independent evidence (§2.4). They are robustness
checks after BTC, never pooled into the primary test.

## 6. Leakage-free test design (H1-R: volatility scaling as risk control; needs owner approval)

**Claim tested.** BTC vol targeting stabilises risk compared with constant exposure. No return or edge claim.

**Frozen now.**
- λ 0.94, warm-up 30 days (excluded from evaluation), σ* = 0.40/√365, cap 1, long only.
- Weight decided at the D1 close, executed at the next open.
- Funding charged at the position held at each `fundingTime` (after fixing C3).
- Fee 0.05 % + slippage 0.01 %; turnover includes drift (C4).
- Benchmarks: buy & hold 1× and constant w0 = 0.79, the latter rebalanced daily with costs.

**Evaluation sets, reported separately and never pooled:**

| set | data | role |
|---|---|---|
| E1 | BTCUSDT perp before 2021 | genuinely unseen. Run only if C10 confirms klines + funding exist |
| E2 | 2021-02 → 2025-12-02 | already seen (article 9). Descriptive only |
| E3 | 2025-12-03 → 2026-12-02 | opened holdout, not used for this rule. Labelled as such |
| E4 | from 2026-12-03 | forward, paper only, no orders |

**Primary metric** (has power, because volatility clustering is strong: ACF |r| 0.15–0.28, Module 2):

| what | definition |
|---|---|
| statistic | ratio R = SD(log monthly realized vol of the managed series) / SD(same for w0) |
| null hypothesis | R ≥ 1 |
| confidence interval | block bootstrap over several block lengths (SPEC §6 tier B) |
| decision | one-sided 5 % on E1, sign repeated in E3 and E4 |

**Secondary measures, reported without a test:**
- max drawdown, worst month and worst day, plus loss on 2020-03-12 in E1
- frequency of days with loss > 3 × the forecast σ (tails FAILED in review §I, so this is expected to be > the normal rate)
- turnover, cost and funding paid
- α with its CI, labelled "underpowered: not evidence either way"

## 7. Evidence that would justify proceeding, and evidence that makes the hypothesis untestable

**Proceed to use vol scaling as a risk-control layer** if R < 1 with CI below 1 on E1, the same sign on E3 and E4, and
costs plus funding below the volatility-cost saving the owner accepts. That is a risk-management decision, not an
edge.

**Untestable, now and for the foreseeable future:** an alpha or edge claim for H1. At AR ≈ 0.3 it would need
≈ 28 years for t = 1.645. A significant α in E1 alone (1.3 years, one crash) would also be weak, because one event
would dominate it.

**H1-R becomes untestable** if C10 shows no funding or kline data before 2021. Then only E4 is clean, and R needs
about ≥ 24 forward months for a usable bootstrap [assumption: rule of thumb, to be fixed in the design].

---

## Update 2026-12-08 ≈ 14:00 UTC — new evidence from the H1-R readiness work (sections above unchanged)

Source: `research/h1r/h1r_data_readiness.md`, `research/h1r/h1r_funding_audit.md`.

1. **§2.3 / §5 "≈ 1.3 years unseen" is too generous.**
   - BTCUSDT perp history before 2021 is: 2019-09-08 → 2019-12-31 from REST only (3 defective days, first funding
     2019-09-10), and 2020 from the official archive (VERIFIED).
   - The clean evaluation set is **E1b = 2020 only (12 months)**, with 2019-10 → 12 used solely to seed the EWMA.
   - Expected α t on E1b at AR 0.31 is ≈ 0.31. The alpha remains UNDERPOWERED.
2. **C3 (funding-timing bug) is fixed and tested.**
   - Effect on article 9 is ≤ 0.002 Sharpe and ≤ 0.074 %/yr.
   - The "≈ 0.04 %/yr" estimate in C3 was the right order of magnitude (measured: 0.003–0.074 %/yr depending on arm
     and coin).
3. **C6: w0 = 0.79 does not influence the primary metric.**
   - SD(log RV) is the same for any constant weight, so the primary ratio is SD(log RV_managed) / SD(log RV_BTC).
   - w0 matters only for the secondary (drawdown / loss) measures.
4. **§6 primary metric: the monthly unit gives only 12 values in E1b.**
   - That is too few for a block bootstrap.
   - A weekly unit (52 values) is recommended; **owner decision needed before article 16 is declared.**
