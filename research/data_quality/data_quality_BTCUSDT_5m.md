# Data quality — BTCUSDT M5 klines + taker buy volume (article 14), built 2026-12-07

Source: Binance Vision monthly klines 5m (API for missing periods), `python -m lab.data.flow --m5`
→ `data/processed/BTCUSDT_flow_5m.parquet` (2021-01-01 → 2026-12-02; the holdout part is cut by `load()`).

- 622,656 bars. Taker buy volume present on every bar and never above total volume.
- Cross-source check: each 3 M5 volumes vs the M15 bar used by every other study: **4 M15 bars do not add up** (kept, not fixed).
- `check_candles(freq=5min)`: 1,942 return outliers (robust z > 10, expected with BTC's fat tails at M5); no gap,
  duplicate, timezone or OHLC-validity issue reported.
