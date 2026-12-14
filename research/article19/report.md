# Article 19 — Other models for the board (report, 2026-12-15)

Design declared first: `research/article19/design.md`. Code: `research/article19/run.py`; the HAR functions now live in
`lab/live/state.py` and are shared with the board. Output: `research/article19/output/result.json`.
Trials **T00351–T00354**.

Sample: BTCUSDT 15m, hourly origins 2023-02-02 → 2025-11-28 (24 699 origins, before `holdout_start`). The start is set by
the HAR training (180 days) plus calibration (180 days). The C4 comparison uses 2 058 origins at 07:00 and 13:00 UTC.
New data: Deribit BTC DVOL 1h, 2021-03-24 → 2026-12-14. One 2-hour gap (2026-11-20), no bad value. Raw pages are in
`data/raw/deribit/dvol/20261214_155606/`.

## C1 HAR and C2 HAR + DVOL vs the board's seasonal EWMA (B)
QLIKE of the calibrated forecasts (lower is better), Holm-adjusted one-sided DM p, and z² of the candidate:

| h | B | C1 HAR | p (C1 vs B) | C2 HAR+DVOL | p (C2 vs C1) | p (C2 vs B) | z² B / C2 |
|---|---|---|---|---|---|---|---|
| 15m | 1.724 | 1.606 | <0.001 | 1.595 | 0.002 | <0.001 | 1.02 / 0.99 |
| 1h | 0.900 | 0.757 | <0.001 | 0.752 | 0.14 | <0.001 | 1.01 / 1.00 |
| 4h | 0.597 | 0.472 | <0.001 | 0.465 | 0.025 | <0.001 | 1.01 / 1.01 |
| 24h | 0.386 | 0.315 | <0.001 | 0.302 | <0.001 | <0.001 | 0.97 / 0.99 |
| 72h | 0.318 | 0.279 | 0.005 | 0.266 | 0.005 | <0.001 | 0.92 / 0.95 |
| 120h | 0.293 | 0.254 | 0.005 | 0.247 | 0.14 | 0.004 | 0.91 / 0.94 |

- HAR beats B at every horizon. Its loss is 7% lower at 15m and about 20% lower at 1h–24h. The 30-day and 7-day
  components let it settle back faster after a shock, where the EWMA keeps the shock for weeks.
- DVOL adds a further gain at 4 of 6 horizons. By the rule, **C2 (HAR + DVOL) is adopted at all six horizons**. All
  z² values are green.
- On 2026-12-14 the effect was large: the 24h σ was 3.1% from C2 against 5.5% from B. B was still carrying the shock
  of early December.

## C3 event-adjusted σ — rejected
On windows containing a CPI, NFP or FOMC release, the adjusted model **overstated** the variance badly: z² 0.11 at 15m
(22 windows), 0.67 at 1h, 0.68 at 4h and 0.57 at 24h. Its QLIKE was worse than B's at 24h–120h (p of B better < 0.01).
Likely cause: the board's session profile already includes release days, so multiplying it by the release ratio
(CPI 19× in variance, from a few extreme releases) counts the effect twice. No variant was tried, per the design.
What the test does show, descriptively: on windows holding a release, **the B σ was too small**. z² was 1.92 at 15m,
2.62 at 1h and 1.74 at 4h, so moves were about 1.4×, 1.6× and 1.3× the σ. At 24h and beyond the release no longer
mattered (z² 0.76–0.85). The board keeps its release warning.

## C4 empirical touch table vs Monte Carlo — rejected
Brier scores were almost identical (Holm p ≥ 0.05 at every horizon; the closest, 24h, p = 0.050). Against the
calibrated board σ, the MC touch was 3–7 pp too high at 4h–120h on the upside. The trailing-frequency table was too low
by a similar amount on the downside. The Monte Carlo figure stays.

## Board changes
- BTC σ (tiles, horizon table, calculator) = C2 calibrated, using live DVOL. If DVOL is more than 3h old, the board
  falls back to B and says so on the page. QQQ and gold keep B, since DVOL is BTC-only and untested there.
- The fan chart still uses the B paths. Article 20 tested scaling the paths to C2, and that did not pass.
