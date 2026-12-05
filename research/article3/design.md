# Research article 3 — frozen candidate on other coins (declared 2026-12-04, before any ETH/SOL data was examined)

**Question:** does the best candidate found on BTC keep a positive EV on coins it was never designed on?
Owner's request 2026-12-04: test on more trades (≈ 300+) without opening the BTC holdout.

- **Frozen candidate (no change allowed after this line):** ICT setup layer 0, `trend_filter = False`,
  `stop_mode = wide`, `tp_mode = fixed` (net R:R 2), all other signal and engine parameters as trial T00070
  (engine 0.2.0, fees taker 0.05% / maker 0.02%, same slippage model, risk 2%, max open 1).
  Selection rule, disclosed: of the 4 article-2 arms it has the highest full-period t-stat (1.44).
- **Coins:** ETHUSDT and SOLUSDT perpetual (Binance USDⓈ-M), 2021-01-01 to the shared holdout cutoff 2025-12-03
  (the holdout is excluded for every symbol by `load()`). None of this data was looked at before this file.
- **Per-coin exchange limits (UNVERIFIED, conservative):** ETHUSDT tier-1 MMR 0.5%, max leverage 100x;
  SOLUSDT tier-1 MMR 1.0%, max leverage 50x. They only affect the liquidation-buffer and leverage checks.
- **Primary test:** pooled ETH + SOL trades, H0: mean net R ≤ 0, one-sided block bootstrap (block 10, 10,000 draws,
  seed 0). **Secondary:** each coin alone, Holm over 2.
- **Decision rule:** "supported" only if the pooled p < 0.05 **and** both coins have mean net R > 0.
  If supported, the next step proposed to the owner is the single BTC holdout test of this exact candidate.
  If not, the candidate is rejected; no parameter is changed to rescue it.
- **Trials added:** 2 (one per coin).
