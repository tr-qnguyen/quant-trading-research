# Order-flow data and feature validation — BTCUSDT, 2026-12-07 → 2026-12-14

Script: `research/orderflow/validate_features.py` (per-day numbers in `feature_validation_20261215.csv`). Definitions:
`features.md`. **Exploratory data validation only:** no strategy result, no forward return, no SRL2 parameter set from
it. Book: own L2 recording, rebuilt per event; trades: Binance Vision daily aggTrades (8 files, 22.1 M aggTrades);
klines: Binance API 15m (raw responses in `data/raw/binance_api/validation_20261215/`).

## Verdicts

| check | result | verdict |
|---|---|---|
| aggTrades complete vs 15m klines (volume, taker-buy volume) | 768 of 768 bars present; daily totals equal; per bar, differences of ≤ 2.02 BTC (≤ 0.14 %) are always offset by the neighbouring bar (an aggTrade at the 15-minute boundary falls in the other bar) | **VERIFIED** (daily and multi-bar sums); bar-level ±1 boundary trade |
| Aggressor side (`is_buyer_maker` true = seller aggressor) | taker-buy volume from aggTrades equals the kline taker-buy volume up to the same boundary effect | **VERIFIED** |
| Time join trades → book (lag per exchange minute) | first-touch price of each aggressive order equals the best quote of the book just before it on 43–64 % of 677 k orders; the match rate peaks at 0 shift and falls at ±300 ms (23–53 %) and ±1 s (10–37 %) | **VERIFIED** alignment; **limited** precision: `depth@100ms` batches updates, so the book is known only to ~100 ms and sub-second trade-by-trade inference is not supported |
| Local clock | 1.3 s → 15.7 s behind Binance, drifting ~2 s a day (up to 2.6 s within one day) until resynced on 2026-12-15 | timestamps **VERIFIED via exchange time E**; local-time-only analysis would be wrong by up to 16 s |
| OFI sign and book dynamics (same 10 s, contemporaneous) | slope > 0 on all 8 days (0.31–0.53 bp per depth-normalised OFI unit), R² 0.44–0.63, sign agreement 79–85 % (5,719 windows) | **VERIFIED** (matches Cont–Kukanov–Stoikov: OFI explains contemporaneous mid changes) |
| Spread | median and 99th pct 1 tick (≈ 0.021 bp), never below 1 tick, 0 crossed books in 57,479 valid seconds | **VERIFIED** |
| Depth imbalance (±10 bp) | per day: 10th pct −0.27 to −0.09, median −0.03 to 0.08, 90th pct 0.16 to 0.33; share of seconds ≥ 0: 43–73 % per day | distribution recorded; SRL2 OF2 threshold 0 is neither always nor never met → no calibration change under rules section 9 |
| Depth change, net replenishment, volume imbalance, CVD | unit-tested on hand examples; not compared with an outside reference (none exists for displayed liquidity) | **PARTIALLY VERIFIED** |
| No look-ahead | features recomputed on data cut at four times equal the full-data values before each cut (`test_features_have_no_lookahead`); thresholds exclude the current second | **VERIFIED** (code) |
| Price response after aggressive trades | function and test only; **not computed** on recorded data (it is a forward return on the SRL2 evaluation period) | **UNVERIFIED** by design |

## What this does not show

- Nothing about predictive value or edge.
- Nothing about queue position, order identity, spoofing, pulling or absorption.
- Book seconds: 57,479 valid seconds in 8 days (16 h). The 09:00–12:00 New York window had valid book on one day for
  1.3 h (`research/data_quality/l2_coverage.md`).
