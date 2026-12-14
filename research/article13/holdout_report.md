# Article 13 layer 1 on the HOLDOUT (2025-12-03 → 2026-12-02), opened once

Protocol: `research/holdout_opening.md`. NET R per trade; p = block bootstrap, H0 EV <= 0.

|  | BTC B+L (T00167) | BTC B (T00168) | BTC A+L (T00169) | BTC A (T00170) | NQ B+L (T00171) | NQ B (T00172) | NQ A+L (T00173) | NQ A (T00174) | ES B+L (T00175) | ES B (T00176) | ES A+L (T00177) | ES A (T00178) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| trades | 12 | 23 | 13 | 15 | 7 | 7 | 9 | 8 | 9 | 9 | 4 | 5 |
| EV NET R | 0.0296 | -0.211 | 0.411 | 0.426 | -0.12 | -0.113 | -0.529 | -0.0641 | -0.409 | -0.409 | -0.283 | 0.787 |
| EV GROSS R | 0.0364 | -0.178 | 0.431 | 0.443 | -0.0763 | -0.0763 | -0.489 | -0.0419 | -0.335 | -0.335 | -0.246 | 0.809 |
| win rate | 0.333 | 0.261 | 0.462 | 0.467 | 0.286 | 0.286 | 0.222 | 0.375 | 0.222 | 0.222 | 0.25 | 0.6 |
| net R total | 0.355 | -4.85 | 5.35 | 6.39 | -0.838 | -0.789 | -4.76 | -0.513 | -3.68 | -3.68 | -1.13 | 3.94 |
| p | 0.245 | 0.879 | 0.242 | 0.159 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |
| p Holm (12) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |

## Conclusion
- **No rule passes.** Every variant has far fewer than the declared minimum of 100 trades (4-23 in 12 months).
- ES A shows p = 0.0 with only 5 trades: block lengths 5/10/20 are >= n, so every bootstrap draw is the sample itself
  and p is 0 whenever the mean is positive. This is a degenerate bootstrap, not evidence. Negative means give p = 1.0
  the same way.
- Direction of results: NQ and ES negative in 6 of 8 variants; BTC mixed (B -0.21R, A/A+L +0.41/+0.43R on 13-15
  trades). Consistent with the in-sample conclusion: no edge.
