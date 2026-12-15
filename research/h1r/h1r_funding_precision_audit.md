# Funding valuation precision — weight × rate vs mark-price notional (2026-12-08)

Status: **measured, immaterial for BTC and H1-R, not changed.** Script: `research/h1r/funding_precision.py` →
`research/h1r/output/funding_precision.json`. It is read-only, logs no trial, and reuses the article 9 weights.

## 1. What the code does and what Binance does

| | formula |
|---|---|
| `run_daily` | each event costs **w × rate**, a fraction of the equity at the day's open |
| Binance (SPEC §4) | rate × position notional at the **mark price at fundingTime** |

- The quantity is fixed at the open: q = w·E/P_ref. So the exact cost as a fraction of E is
  w × rate × mark_τ / P_ref.
- **Error per event** = w × rate × (mark_τ / P_ref − 1).
- For the 00:00 event (paid by w_{d−1}), P_ref is the previous open, and the cost is a fraction of day d's opening
  equity E_d = E_{d−1}(1 + w_{d−1} r_{d−1}). So exact = w_{d−1} × rate × (mark_τ / open_{d−1}) / (1 + w_{d−1} r_{d−1})
  (`exact_fraction`, tested in `tests/test_funding_precision.py`).
  - **Correction 2026-12-08** (independent review): version 1 also multiplied by (1 + r_{d−1}), counting day d−1's
    move twice and roughly doubling the error. The table below is from the corrected script.
- Mark price:
  - the funding file's own `mark_price` where present (from 2023-10-31: 2,291 events per coin);
  - otherwise the open of the mark 15m bar containing τ (SPEC §9 fallback, owner-approved).
  - One event per arm (the first day's 00:00 event, which has no previous open) is dropped and counted, not filled.
- Comparison period: article 9, 2022-02-01 → 2025-12-02, BTC / ETH / SOL, arms momentum (long / short),
  vol-target long, buy & hold.

## 2. Results

| coin — arm | max \|err\| per event | median \|err\| | cumulative | annualised | share of total funding | max \|err\|, actual-mark events only |
|---|---|---|---|---|---|---|
| BTC — momentum | 1.4e−4 | 1.6e−7 | 1.7e−4 | 0.005 %/yr | 0.17 % | 2.8e−5 |
| **BTC — vol-target long** (H1-R-like) | **4.5e−5** | 2.0e−7 | 3.9e−4 | **0.010 %/yr** | 0.19 % | 2.8e−5 |
| BTC — buy & hold | 5.9e−5 | 1.1e−7 | 3.5e−4 | 0.009 %/yr | 0.13 % | 3.7e−5 |
| ETH — momentum | 5.7e−5 | 2.1e−7 | 7.7e−5 | 0.002 %/yr | 0.10 % | 5.7e−5 |
| ETH — vol-target long | 5.7e−5 | 2.9e−7 | 8.7e−4 | 0.023 %/yr | 0.52 % | 5.7e−5 |
| ETH — buy & hold | 7.0e−5 | 1.8e−7 | 1.0e−3 | 0.027 %/yr | 0.40 % | 5.7e−5 |
| SOL — momentum | 1.8e−3 | 2.7e−7 | −2.4e−3 | −0.063 %/yr | −1.9 % | 5.9e−5 |
| SOL — vol-target long | 1.7e−3 | 4.4e−7 | 3.6e−3 | 0.094 %/yr | 24 % (total funding only 1.5 %) | 1.2e−4 |
| SOL — buy & hold | **1.0e−2** | 3.8e−7 | −2.1e−2 | −0.55 %/yr | 9.0 % | 8.9e−5 |

Answers to the audit questions:
- **Correct notional and reference price?** No. The notional is fixed at the open instead of using the mark at
  fundingTime. That is an approximation, now measured.
- **Is mark price required by the convention?** Yes (SPEC §4).
  - Actual `mark_price` exists only from 2023-10-31.
  - Before that the only source is the owner-approved mark 15m fallback.
  - Nothing is invented.
- **Systematic bias?**
  - Long events have a small positive mean error (BTC +0.8–1.5e−7 per event): prices drifted up, so the notional
    grew. Cumulated, this is ≤ 0.01 %/yr on BTC.
  - Shorts have the opposite sign (BTC momentum shorts −1.0e−7).
  - Long and short are treated symmetrically by the formula; the sign follows the drift.
- **Does it grow with volatility or size?**
  - |error| correlates with the day's |return|: 0.20–0.30 on BTC/ETH, 0.46–0.53 on SOL.
  - It scales linearly with |w| by construction. The correlation with |w| is weak here because w is itself low on
    volatile days.
- **Does it accumulate materially?**
  - BTC: no. It is ≤ 0.01 %/yr against funding paid of ≈ 7 %/yr, and ≤ 1.4e−4 of equity per event.
  - SOL: the largest errors (up to 1 % of equity) appear **only on fallback-mark events**. With the actual mark the
    maximum is 1.2e−4. The fallback mark 15m data around extreme SOL events is the suspected cause. That data is not
    used by H1-R and was not investigated further.

## 3. Decision

- No change to `run_daily`.
  - For BTC the effect is two orders of magnitude below fees, and below the turnover approximation already accepted
    in the preregistration (§2).
  - Fixing it would need mark data at every fundingTime, which only exists from 2023-10-31. That would make E1b and
    E2 inconsistent.
- The approximation and these numbers are cited in `research/article16_preregistration.md` §2.
- A future SOL or altcoin study must re-check the fallback mark data first.
