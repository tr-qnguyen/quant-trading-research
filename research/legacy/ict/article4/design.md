# Research article 4 — reaction confirmation (declared 2026-12-04, before any reaction trial was run)

**Question:** if we enter only after price has reacted away from the FVG (instead of on the touch), is the EV
after costs positive? Owner's request 2026-12-04 ("test ict lần cuối … khi giá chạm fvg phải có phản ứng di chuyển
1 đoạn ngắn thì mới vào lệnh"). Declared as the **last** ICT test.

- **Reaction rule (`confirm_reaction = True`):** after the touch bar s, wait at most `max_wait` = 8 M15 bars
  (2 h, same as layer 4). Enter at the close of the first bar u in (s, s + 8] where
  long: close[u] − min(low[s..u]) ≥ 1.0 × ATR(14, M15)[u]; short: max(high[s..u]) − close[u] ≥ 1.0 × ATR.
  i.e. price has bounced one average M15 bar range off the lowest point since the touch. No reaction in 8 bars,
  or an M15 close through the zone before the reaction → no trade. One value (1.0 ATR), chosen before running,
  no sweep.
- **Everything else frozen = the article 3 candidate:** layer 0, `trend_filter = False`, `stop_mode = wide`,
  `tp_mode = fixed` (net R:R 2), risk 2%, max open 1, engine 0.2.0, same costs and per-coin limits.
  Stop and TP are computed at the reaction bar (entry is higher, so the stop distance is larger).
- **Coins:** BTCUSDT, ETHUSDT, SOLUSDT, 2021-01-01 → holdout cutoff 2025-12-03 (holdout excluded by `load()`).
  Disclosed: these samples were already used in articles 1–3 (BTC in 72 trials), so this is not fresh data.
- **Primary test:** pooled 3 coins, H0: mean net R ≤ 0, one-sided block bootstrap (block 10, 10,000 draws,
  seed 0). **Secondary:** each coin (Holm over 3); pooled difference vs the no-reaction arm
  (T00070, T00073, T00074), same bootstrap.
- **Decision rule:** "supported" only if pooled p < 0.05 **and** all 3 coins have mean net R > 0.
  Otherwise the ICT FVG line of research is closed; no parameter is changed to rescue it.
- **Trials added:** 3 (one per coin).
