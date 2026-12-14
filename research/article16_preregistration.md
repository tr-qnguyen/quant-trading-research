# Article 16 — H1-R preregistration: volatility targeting as risk control (BTCUSDT USD-M)

Version 1.1, written 2026-12-08 before any H1-R metric, return or paper result was computed on real data
(1.0 → 1.1: independent-review fixes, §11, before the freeze).

## 0. Status and what this is not

- **Not** an alpha or edge hypothesis. H1 (alpha) was rejected by the owner on 2026-12-08
  (`research/strategy_proposal_next_review.md`).
- H1-R asks one risk question: **does scaling BTC exposure by a volatility forecast make weekly realised volatility
  less dispersed than constant exposure?**
- A "SUPPORTED" result would show that the forecast-based scaling compresses risk. It says nothing about returns,
  Sharpe or profit.
- Owner decisions (2026-12-08):
  - BTCUSDT USD-M perpetual only;
  - exposure ≤ 1×;
  - weekly primary unit;
  - E4 forward paper collection approved;
  - no orders.
- Freeze: §12 records the SHA256 of this file at freeze time. Any later change is a new, dated version with the
  reason, and must not follow from seeing a result.

## 1. Rule (exact formula and units)

- Daily log return r_t = ln(C_t / C_{t−1}), with C = close of the UTC daily bar (00:00 → 24:00 UTC).
- Variance forecast `lab.signals.volatility.ewma_variance(r², λ = 0.94, n0 = 30)`:
  - h_{t+1} = 0.94 · h_t + 0.06 · r_t²;
  - seed h at the 31st return = mean of the first 30 r².
  - The value at day d is the forecast **for day d** and uses r up to d−1 only (tested:
    `test_weight_for_day_d_does_not_use_day_d`).
  - σ_d = √h_d is a **daily** volatility.
- Target: σ* = 0.40 / √365 per day (40 % a year, 365-day crypto year).
- **w_d = min(σ* / σ_d, 1)**, long only. Implementation: `research/article16/h1r.py: weights`.
  - Units are checked in `test_weight_units_are_daily_and_capped`. Without the √365 conversion, w would always be 1.
- Benchmark: constant **w0 = 0.79**, the mean of min(0.40/σ̂_annual, 1) over 2021-02 → 2026-12.
  - It was computed from forecasts only, no returns and no 2020 data (`strategy_proposal_next_review.md` C6).
  - It is fixed here and never re-estimated.
  - Its window includes 2025-12 → 2026-12, the former holdout (opened 2026-12-07). This does not touch E1b, and
    the primary metric does not depend on w0 (§3). It does tie the E2/E3 secondary comparisons to E3: stated.
- EWMA input series (continuous, one pass):
  - 2019-09-30 → 2019-12-31: REST closes, PARTIALLY_VERIFIED. Used only to seed the EWMA; the 2019-09-24 defect is
    before the window.
  - 2020: official archive, VERIFIED.
  - 2021-01-01 → 2026-12-02: project processed data.
  - From 2026-12-03: E4 COMPLETE days.
  - The first EWMA return is 2019-10-01, so the first weight exists from 2019-10-31. A seed error in the variance
    decays as 0.94^k: 0.94^67 ≈ 1.6 % of it is left at the first E1b week (2020-01-06), ≈ 0.8 % on the weight.
  - `h1r.weights` raises on a missing day or a NaN close: the EWMA input is never filled.
  - Any row flagged by `research/h1r/normalize.py` inside the EWMA range or the E1b 15m range aborts the run
    (`run.load_e1b`). Today all flagged rows are before 2019-09-30.

## 2. Timing and execution

- w_d is decided at the close of day d−1 (00:00 UTC) and executed at the open of day d + exec_delay = 1 min.
- Execution reference price = open of day d (Binance last price). Measured |open/previous close − 1| ≤ 5.7e−4 on
  2020–2026.
- Funding convention (`lab/backtest/daily.py`, `research/h1r_funding_audit.md`):
  - every real funding event is charged as weight × rate;
  - events before open + 1 min (the 00:00 event) are paid by w_{d−1}, later events by w_d.
  - Valuation error of weight × rate vs mark notional on BTC: ≤ 1.4e−4 of equity per event, ≤ 0.01 %/yr
    (`research/h1r_funding_precision_audit.md`). Accepted, stated.
- Fees: 0.05 % taker + 0.01 % slippage on |w_d − w_{d−1}|, as in `run_daily`.
  - Turnover from intraday weight drift is not charged. This is a known small understatement; the drift turnover is
    reported as a sensitivity number, not used in any decision.
- No leverage above 1×, no stop, no liquidation path. Mark price is not used.

## 3. Primary metric

- **Weekly realised volatility of a position** with daily weight w_d:
  - for every 15m bar b of week k: R_b = close_b / close_{b−1} − 1, and bar b belongs to day d = floor(open_time);
  - RV_k = Σ_b (w_d · R_b)²;
  - **y_k = ½ · ln RV_k**, the log of weekly realised volatility.
  - Code: `h1r.weekly_log_vol`.
- **Week** = ISO week, Monday 00:00 → Sunday 24:00 UTC, labelled by its Monday.
  - A week counts only if it has 7 × 96 valid 15m returns (contiguous bars, the bar before the week's first bar
    present) and a finite weight on all 7 days.
  - Other weeks are excluded and listed, never filled.
- **Dispersion** D = sample SD of y_k (ddof = 1) over the weeks of one evaluation set.
- **Ratio R = D(managed) / D(benchmark)** on the same weeks.
- **Constant exposure does not move D** (proven and tested):
  - y_k(w0) = ln w0 + y_k(1), so SD(y(w0)) = SD(y(1)) for any constant w0 > 0
    (`test_constant_exposure_does_not_change_the_dispersion_metric`).
  - Therefore R = D(managed) / D(unmanaged BTC). **The 0.79 benchmark neither helps nor hurts the primary metric.**
    It exists only for the secondary measures, where the level of exposure matters.
- Expectation stated in advance:
  - R < 1 is close to mechanical if σ̂ has any forecasting power. With the 1× cap, only weeks with σ̂ above 40 %/yr
    are scaled down, so the compression is one-sided.
  - A SUPPORTED result therefore confirms the risk-control mechanism, nothing more.

## 4. Inference and decision rule

- **Paired moving-block bootstrap** over consecutive weeks (`h1r.block_bootstrap_ratio`):
  - pairs (y_managed, y_bench) resampled together;
  - non-circular blocks;
  - **block lengths 2, 4 and 8 weeks**;
  - B = 10,000 resamples;
  - seed 20261208, the same for each block length.
- Reported per block length: R̂, the 2.5 / 50 / 97.5 percentiles, and the 95th percentile (one-sided 95 % upper
  bound).
- Percentiles: `numpy.percentile`, default linear interpolation. Also reported: bootstrap mean − R̂ (bias).
- If fewer than **45** of the 51 E1b weeks are complete, there is **no decision** ("NO DECISION (data)"); between 45
  and 51 the rule runs on the complete weeks, and the excluded weeks are listed. A non-finite R̂ or bound raises
  (no decision), tested.
- **Decision, on E1b only** (`h1r.decide`):

  | outcome | condition |
  |---|---|
  | SUPPORTED | R̂ < 1 **and** the 95th percentile < 1 for all three block lengths |
  | NOT SUPPORTED | R̂ ≥ 1 |
  | INCONCLUSIVE | otherwise |

  - No other test, threshold or block length may decide. E2, E3 and E4 never change the E1b decision.
- Why 51 weeks is still small:
  - Weekly log volatility is strongly autocorrelated (volatility clustering), so the effective sample is far below 51.
  - With 8-week blocks there are only ≈ 6 blocks, and the bootstrap interval can be too narrow.
  - The relative SE of one SD from 51 i.i.d. values is ≈ 1/√100 ≈ 10 %, and more under dependence.
  - E1b contains one crash regime (2020-03) that can dominate the dispersion.
- Known limits of this bootstrap, accepted and stated:
  - the percentile interval of an SD ratio is neither studentised nor bias-corrected;
  - non-circular blocks under-sample the first and last weeks;
  - blocks can join weeks on both sides of an excluded week;
  - the null R = 1 is never imposed; the rule is a one-sided upper bound, not a p-value.
  Requiring all three block lengths to clear makes the rule conservative, not exact.
- **Conclusions that cannot be supported** by any outcome:
  - that H1-R earns more, or has a better Sharpe or drawdown than constant exposure in general;
  - that the effect holds in other regimes;
  - anything about tail losses (the forecasts' tail calibration FAILED);
  - anything about other assets.

## 5. Evaluation sets (never pooled)

| set | weeks (ISO, UTC) | data | status of the data | role |
|---|---|---|---|---|
| **E1b** | 2020-01-06 → 2020-12-27 (**51 complete weeks**) | `data/processed/h1r_pre2021/` (archive, VERIFIED) | never used by the project | **confirmatory: the only decision** |
| E2 | 2021-01-04 → 2025-11-30 | `data/processed/BTCUSDT_*` | article 9 arm seen; all 2021+ research | descriptive only |
| E3 | 2025-12-08 → 2026-11-29 | same files, read past the holdout cutoff on purpose | holdout opened 2026-12-07 (other rules); article 15 forecasts seen | descriptive, labelled **previously inspected** |
| E4 | from 2026-12-07 (first complete week after the data start 2026-12-03) | `data/raw/live/h1r_forward/` | forward paper | separate replication; counts only until **52 complete weeks** |

- Weeks that straddle a set boundary are excluded.
- **E4 rule, fixed now:** at the first 52 complete E4 weeks, `run.evaluate` is applied once, unchanged, and
  reported as an **out-of-sample replication**, whatever it shows. It never reverses or rescues the E1b decision:
  "E1b NOT SUPPORTED, E4 SUPPORTED" is reported as exactly that, not as support. No E4 statistic before then.
- **Funding interval change (E4):** the collector reads the interval from each day's events (1/2/4/8 h). A change
  inside a day makes that day INCOMPLETE, so its week is excluded from the primary metric; the paper ledger halts
  there. Resuming after such a day needs a dated owner note in `research/h1r_forward_collection.md`; no rule here
  changes.
- Ablations (§7) are evaluated only on the same sets and are descriptive.

## 6. Missing data

- A day missing its 1d bar, any 15m bar, or any of its funding events makes its week incomplete for the primary
  metric. Its funding is not filled.
- Secondary metrics:
  - computed by `run_daily`, which raises on a missing day;
  - a set with a missing day is reported per contiguous segment, never filled.
- E4:
  - a day is used only when COMPLETE (`research/h1r_forward_collection.md`);
  - the paper ledger halts at the first gap and resumes once the day is COMPLETE.

## 7. Secondary measures and ablations (descriptive only, no decision)

- **Secondary**, for managed, w0 = 0.79 and 1× buy & hold, per set:
  - return measures: CAGR, annualised vol, Sharpe, mean daily net return;
  - risk measures: max drawdown, worst week, worst day;
  - cost measures: turnover per year (with drift turnover as sensitivity), fees, funding paid;
  - exposure: mean w, share of days at the 1× cap;
  - share of days with loss > 3 σ̂_d · w_d;
  - **alpha and beta** of managed vs 1× (HAC SE), labelled **UNDERPOWERED** (expected t ≈ 0.3 on E1b).

  Return-based comparisons between managed and w0 are reported, not tested.
- **Ablations**, each with one change and the same metric, reported next to the primary:
  - A1: RW30 forecast (`rw_forecast`: mean of the last 30 r², no demeaning) instead of EWMA;
  - A2: rebalance only when |w_target − w_{d−1}| > 0.10.

  They are not in any decision and not in a multiple-testing family.
- Trials: each set × arm run is logged in `research/trials.csv` as strategy `a16_h1r`, version 1.0. The existing
  294+ trials are reported as context.

## 8. Leakage controls

- All parameters come from before E1b was loaded:
  - λ 0.94 and n0 30: article 8 / 15 on 2021+;
  - σ* 40 %: article 9;
  - cap 1×: owner;
  - w0: forecasts 2021-02 → 2026-12;
  - week unit: owner, chosen on sample-size grounds before any metric.
- No E1b statistic was computed before this file was frozen. The E1b data was only validated (prices, funding,
  gaps), which is recorded in `research/h1r_data_readiness.md`.
- General knowledge of 2020 (the March crash, the year-end rally) cannot be removed. It is stated, not hidden.
- Code under test before the run: `tests/test_article16.py` (synthetic data only).

## 9. Files

- `research/article16/h1r.py`: rule and metric.
- `research/article16/forward.py`: E4.
- `research/article16/run.py`: the E1b loader, `evaluate` and the trial log. Written **before** the freeze and
  tested only on synthetic data (`test_run_evaluate_dry_run_on_synthetic_data`); its loader was run once to check
  row counts (34,273 15m bars = 51 × 672 + 1, no flagged row), not any metric.
- Descriptive scripts (§7, E2, E3) come later. They may not change `h1r.py`, `run.py` or this file.

## 10. What happens after the E1b result

- **SUPPORTED:** the sizing rule may be used as a risk-control layer for exposure decisions. It is not an edge claim.
  E4 keeps running.
- **NOT SUPPORTED or INCONCLUSIVE:** recorded as is. No parameter is changed to obtain a different answer.

## 11. Review

Two independent read-only reviews, 2026-12-08 (one on the funding engines, one on this file and its code; no
H1-R number was computed by either).

| # | finding | severity | action |
|---|---|---|---|
| 1 | `decide(NaN, …)` returned SUPPORTED (fails open) | MAJOR | raises on non-finite input; test |
| 2 | `run.py` written after the freeze, so the hash would not pin the decision code | MAJOR | `run.py` written and tested now; §12 hashes the code too |
| 3 | E4 at 52 weeks undefined (room for a later rescue claim) | MAJOR | E4 rule in §5 |
| 4 | funding schedule hard-coded at 8 h in `forward.py` | MAJOR | interval read from the events; procedure in §5; test |
| 5 | `weights` accepted a missing day | MINOR | raises; test |
| 6 | a record appended after a crash-cut line was lost | MINOR | newline written first; test |
| 7 | seed-decay figure wrong (0.3 %) | MINOR | corrected in §1 |
| 8 | bootstrap caveats, percentile method, too few weeks | MINOR | §4 |
| 9 | no test joining `weights` and `weekly_log_vol` | MINOR | test with a volatility shock |
| 10 | w0 window includes the former holdout | MINOR | stated in §1 |
| — | look-ahead, scale invariance, bootstrap indexing, set dates, forward idempotency | OK | — |

Engine review findings are in `research/h1r_funding_engine_audit.md` §6.

## 12. Freeze

Frozen by Claude 2026-12-08 14:01 UTC, after both reviews and with the full test suite passing (354 passed, 0 failed). No H1-R
metric had been computed on real data.

- The SHA256 of this file is in `research/article16/FREEZE.sha256`. It cannot be written inside the file.
- The code that produces the decision:

| file | SHA256 |
|---|---|
| `research/article16/h1r.py` | `c1cca9a675057fa273d57f5553e03b27c05d8094a99b8dc07f075cd79446f7e5` |
| `research/article16/run.py` | `0043a07da74b8aea142ab2677e1d59096e40804ed6c2b0bac6b4a7df071a4514` |
| `research/article16/forward.py` | `8078efc54bb74ddb50af165a3043fc24e4f3f99e0c2387bda2a5837ff495519e` |
| `lab/signals/volatility.py` | `b2aaf5eb51b1bec611d954267e82650b81fd531886e385eab6dee15987916b72` |
| `lab/backtest/daily.py` | `5d57d78eb5354ca69e1b5e6496b843900a790fe24c364074fa6420f72e4cc00e` |
| `tests/test_article16.py` | `5868cc33565c2a38c799e38a573b418624a66a9973e2638c9cf4018d5f86105d` |

- **Owner sign-off: PENDING.** `run.py` must not be run before the owner reads this file and signs in
  `research/article16/SIGNOFF.md` (name, UTC date, the hash from `FREEZE.sha256`). Signing there leaves this hash unchanged.
  If the owner asks for a change, it becomes version 1.2 with a new hash, before any run.
- Before the run: check that the hashes above and in `FREEZE.sha256` still match.

