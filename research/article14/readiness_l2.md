# Article 14 step 3 (L2 confirmation) — data readiness, 2026-12-15

**Verdict: NOT READY — BLOCKED on data.** The L2 parts of article 14 / SRL2 cannot be tested yet, and SRL2-v0 as
declared cannot reach its 100-event sample within the storage budget or any reasonable time. Nothing below was relaxed
to start early; no SRL2 or article 14 step 3 result has been computed.

Sources: `research/data_quality/l2_coverage.md` (coverage), `research/orderflow/feature_validation_20261215.md`
(features), `research/article14/report.md` (event rates, step 1, 2021-01-01 → 2025-12-02 = 1,797 days),
`research/journal/SRL2_v0_preregistration.md` (requirements).

## 1. Requirements vs what exists

| requirement (design / preregistration) | needed | have (2026-12-07 → 12-15 10:43 UTC) | status |
|---|---|---|---|
| History length | ≥ 100 evaluable events | 8 complete days of recording, ~0 evaluable events | BLOCKED |
| Recording coverage | L2 valid through each sweep bar in 09:00–12:00 New York | overall coverage 11.5 % (22.3 h valid of 194 h); **NY window: 1.3 h valid on 1 of 8 complete days, 0 full windows** | BLOCKED |
| Reconstruction validity | synced book, no sequence gap | 0 mismatches in 29,093 levels; 98.5 % of recorded time valid | VERIFIED (inside recorded time) |
| Missing intervals | known and excluded, never filled | listed per day in `l2_coverage.md`; invalid seconds absent | VERIFIED |
| Feature availability | OF1 (aggTrades delta), OF2 (±10 bp imbalance), ATR, levels | OF1: aggTrades daily (next-day publication) VERIFIED vs klines; OF2: VERIFIED computation, threshold 0 non-degenerate | VERIFIED |
| Timestamp integrity | features use data ≤ t | local clock was 1–16 s behind Binance until 2026-12-15; exchange time E in every event and a per-minute lag map make the join correct | VERIFIED via E (local-clock-only use would not be) |

The NY window is 14:00–17:00 UTC in winter = **21:00–24:00 in Vietnam**, when the recording computer has mostly been
off or asleep; recording so far happened mainly during the Vietnamese day.

## 2. How long the data would take (event rates of article 14 step 1, before the OF2 filter)

| event family (M15, 09:00–12:00 NY, ≤ 1 per day) | events in 1,797 days | per day | days of fully covered NY windows for 100 events | if OF2 keeps ~half (imbalance ≥ 0 on 43–73 % of seconds) |
|---|---|---|---|---|
| **AR1 with Tier-1 bias = SRL2-v0** | 45 | 0.025 | **≈ 4,000 (11 years)** | ≈ 8,000 |
| AR0 with bias | 59 | 0.033 | ≈ 3,050 | ≈ 6,100 |
| AR1 without bias | 406 | 0.226 | ≈ 440 | ≈ 890 |
| AR0 without bias | 624 | 0.347 | ≈ 290 | ≈ 580 |

Past event rates are an estimate; the current market may produce more or fewer sweeps.

## 3. Storage (owner budget: 150 GB of raw L2; lowered to 50 GB later on 2026-12-15, recording stops around 2027-02/03 unless the owner archives)

- Continuous recording: 0.57 GB per full day measured (0.66 GB at the 90th-percentile hour) → **227–263 days**.
  Started 2026-12-07 → budget reached around 2027-07 / 2027-08.
- Recording only the NY window + 2 h warm-up (12:00–17:00 UTC, 5 h): ≈ 0.12–0.14 GB a day → about 3 years.
  Not implemented: it is the owner's choice, and the recorder records whenever the computer is on.
- Recompressing old raw hours with xz (stdlib `lzma`, preset 6) gives 68 % of the recorder's gzip size (measured on
  one full hour, 43.3 → 29.3 MB, 158 s of CPU per hour of data). An archive copy would be a new file in a new folder;
  the original raw files are never rewritten or deleted (CLAUDE.md rule 2) without the owner's decision.

## 4. What can be done now (not a valid test)

Code, tests, replay and feature validation on the recorded data, clearly labelled exploratory — done in this
milestone. No event study, no backtest, no paper-trade conclusion from L2 is possible yet.

## 5. Decisions for the owner (each a new declared version before it is run)

1. Keep the computer on (plugged in, sleep disabled) at least 19:00–24:00 Vietnam time every day; without this the
   NY-window question cannot be answered at all.
2. Accept that SRL2-v0 (bias-aligned AR1) is untestable and declare a testable version, e.g. OF2 on all AR1 or AR0
   sweeps without the bias filter (≈ 1.5–2.5 years of covered NY windows), or the same question at all hours
   (needs 24 h recording and more storage).
3. Storage plan for after ~2027-07: window-only recording, an xz archive on another drive, or a larger budget.
