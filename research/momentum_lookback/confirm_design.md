# Momentum lookback study — confirmatory test, declared before the data is downloaded

Written 2026-12-08 ≈ 17:50 UTC, after the exploratory stage (`report_20261209.md` §2; trials T00299–T00303) and
**before** any pre-1999 index data was downloaded or seen by this project.

## Data (never used by this project)

- ^GSPC daily closes 1950-01-03 → 1998-12-31, and ^NDX daily closes 1985-10-01 → 1998-12-31.
- Source: Yahoo chart API (free). The raw JSON is saved under `data/raw/yahoo/pre1999/` and never overwritten.
- Only closes are used.
- Data checks before any statistic:
  - no duplicate dates;
  - no non-positive or NaN close;
  - no gap longer than 5 calendar days other than known closures (listed, not filled);
  - |daily log return| > 15 % listed (1987-10-19 is expected).

  A failed check means the series is reported as NOT USABLE and the tests on it are not run.
- Pre-1999 Yahoo index history has not been cross-checked against an official source. It is **UNVERIFIED**, and
  this caveat comes with every result.

## Hypotheses (one family, Holm at α = 0.05; spread = mean fwd(h) | m_n > 0 − mean fwd(h) | m_n < 0, one day skipped, HAC t with lag h, normal p)

| id | asset | lookback n | h | alternative | why |
|---|---|---|---|---|---|
| C1 | SPX | 5 | 5 | spread < 0 (short-term reversal) | the only pattern with the same sign in all 3 exploratory periods on both indices |
| C2 | NDX | 5 | 5 | spread < 0 | same |
| C3–C6 | SPX | 130, 65, 14, 2 | 20 | spread ≠ 0 | the dashboard's own horizons; no direction claimed |
| C7–C10 | NDX | 130, 65, 14, 2 | 20 | spread ≠ 0 | same |

- C1–C2 are one-sided; C3–C10 are two-sided. All 10 go into one Holm family.
- **Descriptive (no p-value):** downtrend-rally events (m_14 crosses up while m_130 < 0, de-clustered 10 days):
  - P(new low within 40 d) and its Wilson CI, against the same rate on all days with m_130 < 0;
  - equivalence margin ±0.15: if the CI of the difference lies inside ±0.15, report "event adds no material
    information about resumption".
- The code is `research/momentum_lookback/explore.py` functions (`lib.sign_slope`, `lib.cross_up_events`,
  `lib.new_low_within`), unchanged. The runner is `research/momentum_lookback/confirm.py`.
- It is run once and logged as trial `mom_lookback_confirm`.

## What a result can and cannot say

- These results come from a US equity index, 1950–1998. They do not transfer to BTC automatically. For BTC there is
  no untouched daily history left, except 2020, which is reserved for article 16.
- Even a significant spread is a conditional average, not a trading edge. The long / flat costs and the dashboard
  rules are judged separately.
- A non-significant result for a dashboard horizon means "no evidence it predicts the 20-day return", not "proven
  useless".
