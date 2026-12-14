# Research article 12 — daily momentum with a fixed 2% risk per trade

Design: `research/article12/design.md`. Data to 2025-12-02, holdout excluded. NET of costs and financing unless marked GROSS; index and FX costs are ESTIMATED.

|  | NQ (T00098) | ES (T00099) | BTC (T00100) |
|---|---|---|---|
| CAGR | -0.00418 | 0.00167 | 0.0791 |
| Sharpe | 0.00312 | 0.0662 | 0.632 |
| GROSS Sharpe | 0.17 | 0.258 | 0.791 |
| max DD | -0.383 | -0.283 | -0.164 |
| worst month | -0.0979 | -0.0779 | -0.0716 |
| trades | 352 | 373 | 82 |
| trades / yr | 13.9 | 14.7 | 21.3 |
| win rate | 0.301 | 0.332 | 0.354 |
| mean R | -0.0107 | 0.00743 | 0.167 |
| median R | -0.207 | -0.201 | -0.159 |
| stop exits | 0.0767 | 0.0483 | 0.0854 |
| long mean R | 0.123 | 0.128 | 0.39 |
| short mean R | -0.14 | -0.111 | -0.0455 |
| mean leverage in market | 0.462 | 0.623 | 0.26 |
| cost paid | 0.067 | 0.096 | 0.0253 |
| financing paid | 0.334 | 0.382 | 0.0573 |
| in-sample bps/day | 0.0815 | 0.459 | nan |
| OOS bps/day | -0.143 | -0.184 | 2.33 |
| p (mean ≤ 0) | 0.509 | 0.345 | 0.0865 |
| B&H CAGR (price) | 0.0783 | 0.0627 | 0.253 |
| B&H max DD | -0.804 | -0.568 | -0.667 |
| days | 2000-06-30 → 2025-12-02 | 2000-06-30 → 2025-12-02 | 2022-01-31 → 2025-12-02 |

Primary family (Holm over NQ, ES, EUR/USD, portfolio): EUR/USD and the portfolio are pending a data decision, so Holm is not computed yet. Raw p: NQ 0.509, ES 0.345
