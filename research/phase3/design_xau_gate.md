# XAUUSD data-gate mechanics for phase 3 (written 2026-12-10, before any return of the contiguous history was computed)

**Status: PROPOSED by Claude, pending owner confirmation.** It makes the G4 and G5 checks of
`research/gold/XAUUSD_TRIAL_DESIGN.md` §2 mechanical. It does not change that file, which stays DRAFT v2 until the
owner signs it. The Family R trials of that file are **not** run by phase 3; they wait for the owner's sign-off.

## Sessions (G5 and every phase-3 XAUUSD series)

- Hourly BID bars opening from 18:00 New York on day d−1 up to 16:00 New York on day d belong to session d; Sunday
  evening bars fold into Monday. Session close = close of the last bar of the session; close_time = 17:00 New York.
- A session whose last bar does not open at 16:00 New York keeps its close but is counted as short.
- Holidays excluded from the G5 counts: 24–26 December, 31 December–2 January, Good Friday. A weekday with no bar is a
  closed day (no row), never filled.

## G4: hourly moves above 5 %

Every hourly |log return| > 5 % on the contiguous BID history is listed with its time, then:
1. **Spike-reversal (bad tick):** the next hourly return has the opposite sign and |r_{t+1}| > 0.9 |r_t|. If it is the
   last bar of its session, that session's return and the next session's return become NaN; otherwise the daily data
   are unaffected (listed only).
2. **Cross-source explained:** GC=F (Yahoo) has a daily return on the same session date with the same sign and at
   least half the hourly move in absolute size.
3. **Otherwise flagged:** the session's return and the next one become NaN.

G4 passes if every move falls under 1 or 2, or at most 3 are flagged and none lies in 2013-01-01 → 2025-12-02;
otherwise FAIL and no XAUUSD trial runs.

## Phase-3 use on XAUUSD

The phase-3 analyses (`design.md`) run on XAUUSD only after G1–G7 pass, with momentum P = 252, percentile window 252,
GJR first fit after 750 sessions, HAR-RV on hourly BID realised variance per session, and the validation window
2013-01-01 → 2025-12-02 for volatility and Monte Carlo. Every row is labelled "reference evidence for gold": not a
result on XAUUSDT and not on an XM CFD.
