# Re-audit of articles 1–14 (2026-12-15)

**Question:** do the published results of articles 1–14 (trials T00001–T00197, run 2026-12-04 → 12-07, before the
2026-12-09 foundation audit and the 2026-12-14 engine fixes) still hold on today's code and data?

**Answer: yes.**
- Every number that could be rerun was reproduced.
- The two later engine fixes move results by at most 0.005 R per trade (ICT) or 0.003 Sharpe (article 12).
- No conclusion changes.
- Two small process defects were found and are listed in §3.
- Verdicts: 13 articles CONFIRMED, 1 CONFIRMED WITH KNOWN CORRECTION (article 9).

No trial was added to `research/trials.csv`. The holdout was not touched: all runs used the in-sample reports, and no
`--holdout` flag was passed.

## 1. Method

1. A detached git worktree of commit a0e572f was made in a temporary folder:
   - `data/processed` was copied in;
   - `data/raw` was linked read-only (a junction; nothing in it was written).
2. Inside the copy only, the legacy articles (2–6, `research/legacy/`) and the archived ones (7, 10, 11,
   `research/archive/`, git-ignored) were moved back to their original paths, so their imports work as when they were
   written.
3. Every runner was executed as published: `python -m research.articleN.run`. Articles 12–14 were also run with
   `--run`, which recomputes and logs new trials **in the copy's trials.csv only**.
   - Articles 1–4 and 7 assert, trade by trade, that the recomputed trade log equals the saved one.
   - Article 9 asserts the daily return table.
4. The regenerated reports were compared with the published ones, and the re-run trials with the original rows.
5. Audit-only compatibility shims, needed because shared code moved on after the articles were written (copy only,
   never in the repository):

   | shim | why |
   |---|---|
   | ICT config: keys added later (`confirm_reaction`, …) default to their old behaviour | old trial params predate the keys; the default value is the old behaviour |
   | `exec_delay` default selectable (0 = original funding window) | engine 0.3.x (2026-12-14) no longer charges a funding stamped at the entry bar's open, a few ms before the fill |
   | `from research.article1 import fmt` → `research.article1.run` (articles 7, 10, 11) | article 1 became a folder on 2026-12-05 |
   | article 9 compares only the columns its saved logs have | `funding_events` column added 2026-12-08 |

6. The archived article 7 and 11 tests (`research/archive/tests/`, not in the main suite) were run in the copy:
   12 passed.

## 2. Results per article

| art. | trials | what was rerun | outcome | verdict |
|---|---|---|---|---|
| 1 | T00065–68 (+ T00001–64 grid) | full trade-by-trade reproduction | every trade identical; report identical except the engine label (0.2.0 → 0.3.0) | CONFIRMED |
| 2 | T00069–72 | same | identical; only the engine label and the trial count printed in the footer differ | CONFIRMED |
| 3 | T00073–74 (ETH, SOL) | same | identical (footer count only) | CONFIRMED |
| 4 | T00075–77 | same | identical (footer count only) | CONFIRMED |
| 5 | none (8 GROSS tests) | full rerun | report byte-identical | CONFIRMED |
| 6 | none (10 GROSS tests) | full rerun from the kept aggTrades features | report byte-identical | CONFIRMED |
| 7 | T00078–81 | full trade-by-trade reproduction | identical (engine label only) | CONFIRMED |
| 8 | none (forecast study) | full rerun | QLIKE, DM statistics and every decision identical; GARCH third-digit changes (BTC share of \|r\| > 2σ̂ 4.57% → 4.50%) from the unified GARCH estimator of 2026-12-08 | CONFIRMED |
| 9 | T00082–85 | daily table reproduction | fails on the funding column, as expected: the funding-timing bug was fixed on 2026-12-08 and its effect measured in `research/h1r/h1r_funding_audit.md` (Sharpe ≤ 0.002). Its corrected rechecks T00295–T00297 were rerun here and are identical | CONFIRMED WITH KNOWN CORRECTION |
| 10 | none (execution test) | full rerun | report byte-identical | CONFIRMED |
| 11 | T00086–97 | full rerun | report byte-identical | CONFIRMED |
| 12 | T00098–100 | `--run` with today's engine (stop slippage since 2026-12-14) | NQ Sharpe 0.003 → −0.000, p 0.509 → 0.517; ES 0.066 → 0.063, p 0.345 → 0.351; BTC 0.632 → 0.633, p 0.087 → 0.086. Same conclusion | CONFIRMED |
| 13 | T00101–112 | `--run` | all 12 NET results identical | CONFIRMED |
| 14 | T00149–166 (in-sample) | `--run` | all 18 trials identical | CONFIRMED |

### Effect of the 2026-12-14 funding-window fix on the ICT trials

`python -m research.audit_1_14.funding_delay_impact` → `funding_delay_impact.csv`. All 77 ICT trials were rerun from
their logged parameters under the original (0) and the corrected (1 min) funding window:
- trade counts are identical;
- mean net R moves by at most **+0.0049 R** (median +0.0015 R);
- no sign changes;
- the corrected window always helps slightly, because a funding stamped just before the fill is no longer charged.

73 of 77 trials reproduce their saved trade logs exactly. T00001–T00004 do not. They were the first runs, on engine
0.1.0, before the liquidation rule changed (SPEC §4, "engine 0.2.0"), and the 60-variant grid T00005–T00064 replaced
them in every conclusion.

## 3. Defects found (process, not numbers)

1. **Article 13 report mixed in holdout trials.** `research/article13/run.py report()` selected trials by
   `"layer": 1`. After the holdout was opened, it also picked T00167–T00178, so regenerating the in-sample report
   produced 24 columns and a mislabelled "Holm (12)".
   - The committed report was correct, written before the holdout trials existed.
   - **Fixed:** `in_sample_layer1()` now excludes `"period": "holdout"`.
   - Test: `tests/test_article13.py::test_in_sample_report_leaves_out_the_holdout_trials`.
   - The regenerated report is byte-identical to the committed one.
2. **Article 14 `--run` overwrites the hand-written conclusion.**
   - The "Conclusion" section of `research/article14/report.md` was added by hand after the run.
   - Rerunning with `--run` (which also logs 18 new trials) regenerates the file without it.
   - Not changed: rerunning article 14 is not planned. Anyone who does must restore the section from git.
3. **Legacy runners do not run in place.** As documented in `research/INDEX.md`:
   - articles 2–6 need their folder moved back;
   - articles 7, 10 and 11 need the article 1 import path.
   Left as is: the legacy folders are records, not maintained code.

## 4. Static checklist

| rule | 1–4 | 5–6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|
| decision at close t, fill at open t+1 | ✓ engine | ✓ returns from next open | ✓ | ✓ forecast for t+1 | ✓ weight held next day | ✓ | ✓ | ✓ | ✓ 09:30 NY after D1 close | ✓ open after event |
| look-ahead test on the signal | `test_signals` | `test_orderflow` | archive `test_creamer` | `test_volatility` (past only) | `test_momentum` | n/a | archive `test_trendcycle` | `test_momentum` | `test_article13` + independent audit | `test_entry` |
| costs | fees, slippage, mark stops, funding | GROSS, labelled, vs 12 bps hurdle | engine | n/a | fee, slippage, funding | bps vs baseline | CFD estimate (labelled) | fees, funding/financing, stop slippage | engine / futures_d1 | GROSS, labelled, vs 12 bps |
| holdout excluded | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (holdout run separate) | ✓ (holdout run separate) |
| multiple testing | Holm, all trials counted | Holm 8 / 10 / 18 | Holm | Holm | Holm | Holm | Holm 8 / 6 | raw p, Holm pending (EUR/USD data) | Holm 12 | Holm 18 |
| declared before results | ✓ design.md | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (plan B change declared before run) | ✓ | ✓ | ✓ |

Known limits that this audit does not remove (already stated in the articles):
- the ICT and order-flow tests used bar data only;
- NQ/ES were cash-index proxies with estimated CFD costs;
- articles 1–14 share one in-sample period, so later articles are not independent evidence.

## 5. Reproduce

The procedure in §1 needs the archive folder, which is local only. The one script kept in the repository is:

```
python -m research.audit_1_14.funding_delay_impact     # about 2 minutes, no trial, reads processed data only
```
