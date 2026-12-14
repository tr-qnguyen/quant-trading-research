# XAUUSD (Dukascopy spot) momentum and volatility trials: DRAFT design, 2026-12-10

**Status: DRAFT v2 (after counter-review 2026-12-10), awaiting owner approval. Nothing has been run, and no trial ID is reserved.**

The trials may run only when both of these hold:
1. the data gate in §2 passes on the finished download;
2. the owner approves this file.

After approval, this file is frozen: its sha256 goes in the first trial row.

## 1. What is reused unchanged

The rules come from the frozen designs `research/foundation/momentum/design_v1_1.md` and
`research/foundation/volatility/design_v1_1.md`. **No horizon, formula, split, block length or decision rule
changes.** Only the instrument is new.

**Momentum**
- Horizons: n ∈ {130, 65, 14, 2} rows; outcomes h ∈ {1, 5, 20}.
- Signal: ROC, then z with EWMA-0.94 σ. The outcome skips 1 day. Each window needs 90 % valid returns.
- Split: 60/40, discovery then validation.
- Test: Spearman IC with a moving-block bootstrap, L ∈ {20, 65, 130}, B = 2000, seed 20261209. The primary p is the
  maximum over L.
- Decision rule: the v1.0 rule plus the "underpowered" suffix.

**Volatility**
- Models:
  - EWMA 0.94, the dashboard model;
  - RW30, the baseline;
  - GJR-GARCH(1,1) normal QML, first fit after 750 returns and a monthly refit.
- Primary test: QLIKE Diebold–Mariano (Newey–West, 5 lags), one-sided against RW30.
- Calibration: mean z², VaR exceedance at 1 % / 5 % with Kupiec and Christoffersen, and the ES ratio. The declared
  tail is the lower one.
- Segments: the calendar segments of the gold references in volatility v1.1 §1.
  - IS: 2004-01-01 .. 2012-12-31, which holds the warm-up and the first GJR fit.
  - Validation: 2013-01-01 .. 2025-12-02.

## 2. Data gate (must pass before any trial)

Run `python -m research.gold.xauusd_audit`, after the download log shows BID complete.

| # | check | pass condition |
|---|---|---|
| G1 | `dukascopy.inventory` on every BID month 2004-01 → 2025-11 | 263 months, every status `ok` (sha256 = manifest, one record per hour), 0 orphan |
| G2 | contiguous run | `contiguous_start(..., "2025-11") == "2004-01"` |
| G3 | integrity | 0 rows with high < low, 0 closes outside [low, high], 0 negative spreads on the BID/ASK common hours |
| G4 | large moves | every hourly |r| > 5 % is listed with its date. It is either explained (a known market event) or flagged and excluded by a rule written **before** looking at returns. A move left unexplained → FAIL |
| G5 | sessions | at most 1 % of weekday sessions (holidays excluded) have fewer than 18 hourly bars, and at most 0.5 % have a midweek gap over 2 h. Above either limit → FAIL |
| G6 | cross-check, pre-cutoff | daily return correlation against GC=F (Yahoo) is ≥ 0.95 over the common sessions. This is a data check only, never a signal input |
| G7 | sample size | ≥ 500 scored daily σ forecasts and ≥ 750 days before the first GJR fit, plus ≥ 5 years of momentum, all before 2025-12-03 (met automatically once G1 passes: it guards against a partial run) |

**Disclosure for G4:** the 2026-12-09 audit already counted 18 hourly moves above 5 %, on sampled months. Only that
count was seen, not the direction of the returns or any outcome. The exclusion rule therefore has to be mechanical
(for example, a bar whose return reverses by more than 90 % within the next hour). It must be decided before any
momentum or σ number is computed.

## 3. Instrument choices (need owner approval)

1. **Price side: BID close** for returns. The median spread is 2.2 bp (audit 2026-12-09), so BID returns differ
   from mid returns by spread changes only. ASK is used for costs and for a sensitivity re-run on mid.
2. **Day: the 17:00 New York session** (DST-aware), the spot-gold and FX convention. The Sunday-evening open folds
   into Monday. close_time = 17:00 New York in UTC. Momentum n counts sessions, and P = 252.
   - Alternative: UTC days, as the XAUUSDT dashboard uses. This leaves a small Sunday bar, so it is not proposed.
3. **Holdout:** cut at 2025-12-03 00:00 UTC, as for every instrument. XAUUSD rows after the cutoff are not used.
4. **Costs (NET): unchanged from momentum v1.0 §5 for gold.** That is 0.06 % per side, the same as
   GOLD_FUT / GOLD_ETF, and NET is also reported at 2× costs. No financing is modelled, so the label is "NET OF
   TRADING COSTS ONLY".
   - The measured Dukascopy spread (median 2.2 bp, mostly from post-cutoff months) is reported as a descriptive note
     only. It is **not** used as the cost.
5. **Class and family: XAUUSD is a gold reference (proxy), not an intended instrument.**
   - **Class (a)/(b), not fresh data.** GC=F and GLD were already tested on 1999–2025 (Family R, v1.0 and v1.1),
     and XAUUSD spot tracks GC=F at about 0.99. This is the same reason NQ=F is called contaminated.
   - **Momentum:** the 12 XAUUSD cells are reported with **Family R**, which grows from 48 to 60 tests with Holm
     over all 60. Family R never validates an intended instrument.
   - **Volatility:** the XAUUSD DM and VaR tests are context rows, unadjusted, like the gold references in v1.1.
     They are outside the primary family of 6.
   - **Labels:** the result is labelled "reference evidence for gold". It can never be VALIDATED for XAUUSDT or
     for an XM CFD.
   - Treating XAUUSD (or an XM XAUUSD CFD) as an intended instrument is a **new hypothesis**. It would need its own
     registration, with XM costs and swap, and fresh forward data. This draft does not do that.

## 4. Planned trial rows (logged when run, never before)

- `xauusd_momentum_v1_1`: 12 cells, plus the descriptive measures of the momentum design §3.
- `xauusd_volatility_v1_1`: 3 models, the primary QLIKE family, plus calibration.
- A failed or blocked run is also logged, with its status and reason.

## 5. What these trials can and cannot show

- **They cannot transfer to XAUUSDT.** XAUUSDT is a separate instrument: a perpetual, priced in USDT, with funding.
  - A result on XAUUSD is not a result on XAUUSDT.
  - The only overlap is 2026, about 209 days, all after the cutoff. It shows tracking (return correlation 0.9989),
    not equivalence of costs or funding.
- With about 5 500 sessions, the momentum validation segment holds about 2 200 rows. The detectable IC at h = 1 is
  about 0.06. In Family R, with Holm over 60 tests, it is higher. This is reference evidence, not a test of a
  tradable instrument.
