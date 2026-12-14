# Article 13 — layer 1: multi-horizon momentum + structure stop, TP 2R

Design: `research/article13/design.md` (declared before results). Data to 2025-12-02, holdout excluded. R = planned risk |entry fill − stop|. NET of all modelled costs unless marked GROSS. NQ/ES = cash index D1 proxies with ESTIMATED micro-futures costs. B+L = primary variant (pullback + long filter).

|  | BTC B+L (T00101) | BTC B (T00102) | BTC A+L (T00103) | BTC A (T00104) | NQ B+L (T00105) | NQ B (T00106) | NQ A+L (T00107) | NQ A (T00108) | ES B+L (T00109) | ES B (T00110) | ES A+L (T00111) | ES A (T00112) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| trades | 59 | 69 | 74 | 77 | 198 | 231 | 137 | 158 | 185 | 221 | 145 | 171 |
| trades/yr | 13.4 | 15 | 16.4 | 16.4 | 7.94 | 9.17 | 5.52 | 6.32 | 7.42 | 8.79 | 5.85 | 6.84 |
| EV NET R | 0.106 | 0.102 | -0.0496 | 0.0249 | 0.0385 | -0.0606 | 0.154 | 0.113 | 0.0449 | -0.0431 | 0.138 | 0.0278 |
| EV GROSS R | 0.171 | 0.17 | 0.0145 | 0.0946 | 0.117 | 0.0277 | 0.191 | 0.152 | 0.119 | 0.0361 | 0.189 | 0.0811 |
| win rate | 0.373 | 0.377 | 0.324 | 0.351 | 0.364 | 0.333 | 0.394 | 0.38 | 0.362 | 0.335 | 0.386 | 0.351 |
| profit factor | 1.16 | 1.15 | 0.93 | 1.04 | 1.05 | 0.921 | 1.23 | 1.17 | 1.06 | 0.941 | 1.21 | 1.04 |
| max DD R | -8.38 | -9.44 | -16.4 | -13 | -20.5 | -28.2 | -14.7 | -16.9 | -19.2 | -29.3 | -16.6 | -23 |
| longest losing streak | 8 | 9 | 9 | 9 | 17 | 13 | 10 | 7 | 9 | 11 | 14 | 19 |
| net R total | 6.25 | 7.02 | -3.67 | 1.92 | 7.63 | -14 | 21.1 | 17.8 | 8.3 | -9.53 | 20 | 4.76 |
| costs R total | 3.82 | 4.73 | 4.75 | 5.36 | 15.5 | 20.4 | 5.09 | 6.19 | 13.7 | 17.5 | 7.37 | 9.1 |
| EV train | 0.0184 | 0.119 | 0.157 | 0.0527 | 0.0491 | -0.0827 | -0.00689 | 0.0226 | -0.00826 | -0.137 | -0.00113 | -0.0808 |
| EV validation | 0.162 | 0.0852 | -0.175 | 0.00719 | 0.0102 | 0.007 | 0.493 | 0.291 | 0.196 | 0.232 | 0.447 | 0.291 |
| n train | 23 | 34 | 28 | 30 | 144 | 174 | 93 | 105 | 137 | 165 | 100 | 121 |
| n validation | 36 | 35 | 46 | 47 | 54 | 57 | 44 | 53 | 48 | 56 | 45 | 50 |
| t | 0.523 | 0.551 | -0.292 | 0.146 | 0.344 | -0.593 | 1.17 | 0.923 | 0.399 | -0.426 | 1.09 | 0.243 |
| p (max over blocks) | 0.375 | 0.342 | 0.637 | 0.423 | 0.463 | 0.746 | 0.226 | 0.387 | 0.462 | 0.76 | 0.22 | 0.476 |
| ambiguous % | 0 | 0 | 0 | 0 | 0.505 | 0.866 | 0 | 0 | 0 | 0 | 0 | 0 |
| tp exits % | 37.3 | 37.7 | 32.4 | 35.1 | 35.9 | 32.9 | 39.4 | 38 | 35.7 | 33 | 38.6 | 35.1 |
| long EV | -0.248 | -0.109 | 0.111 | 0.0381 | 0.156 | 0.0738 | 0.271 | 0.218 | 0.164 | 0.0831 | 0.272 | 0.163 |
| short EV | 0.555 | 0.472 | -0.285 | 0.00188 | -0.275 | -0.352 | -0.188 | -0.102 | -0.175 | -0.217 | -0.161 | -0.21 |
| first entry | 2021-06-09 | 2021-03-08 | 2021-05-20 | 2021-03-10 | 2000-12-13 | 2000-09-14 | 2000-12-08 | 2000-09-26 | 2000-12-14 | 2000-09-29 | 2000-12-08 | 2000-10-04 |
| last entry | 2025-11-04 | 2025-10-11 | 2025-11-21 | 2025-11-21 | 2025-11-25 | 2025-11-25 | 2025-10-01 | 2025-10-01 | 2025-11-25 | 2025-11-25 | 2025-09-29 | 2025-09-29 |
| p Holm (12) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

## Conclusion (layer 1, declared rule in design.md section 7)

- **No variant passes.** Holm p = 1.0 for all 12; the smallest raw p is 0.22 (ES A+L), t <= 1.17 everywhere
  (reference t ~ 3 after 112 trials).
- BTC has only 59-77 trades (below the declared minimum of 100): inconclusive by design, and the point estimates
  (+0.10R for B / B+L) have t of only 0.5-0.55.
- Primary variant B+L: BTC +0.11R (p 0.38), NQ +0.04R (p 0.46), ES +0.04R (p 0.46).
- Costs take 0.04-0.09R per trade; GROSS EV is at most +0.19R.
- Post-hoc observations (NOT tests, cannot be used to pick a variant): shorts lose on NQ and ES in all 4 variants
  (long EV +0.07 to +0.27R, short -0.10 to -0.35R), and validation (2018-2025) beats train on the indices, which is
  consistent with the long bias of a rising index (beta), not with an edge of the rule.
- Per design: layers 4-6 are not declared, and the holdout stays closed.

## Sensitivity around B+L (design section 8, one change at a time; NOT used to pick a variant)

|  | trades | EV NET R | t | p (max over blocks) |
|---|---|---|---|---|
| BTC {'long': 104} (T00113) | 60 | 0.0272 | 0.138 | 0.678 |
| BTC {'long': 156} (T00114) | 58 | -0.149 | -0.78 | 0.946 |
| BTC {'mid': 52} (T00115) | 62 | 0.0427 | 0.219 | 0.782 |
| BTC {'mid': 78} (T00116) | 61 | 0.0661 | 0.336 | 0.349 |
| BTC {'short': 11} (T00117) | 67 | 0.098 | 0.522 | 0.33 |
| BTC {'short': 17} (T00118) | 64 | 0.0729 | 0.377 | 0.4 |
| BTC {'very_short': 1} (T00119) | 65 | 0.147 | 0.767 | 0.381 |
| BTC {'very_short': 3} (T00120) | 79 | 0.0123 | 0.0712 | 0.723 |
| BTC {'buffer_atr': 0.25} (T00121) | 69 | 0.0855 | 0.458 | 0.621 |
| BTC {'buffer_atr': 1.0} (T00122) | 68 | -0.0533 | -0.299 | 0.844 |
| BTC {'swing_n': 2} (T00123) | 71 | -0.00352 | -0.0193 | 0.626 |
| BTC {'swing_n': 5} (T00124) | 80 | -0.036 | -0.215 | 0.915 |
| NQ {'long': 104} (T00125) | 207 | -0.0142 | -0.131 | 0.666 |
| NQ {'long': 156} (T00126) | 191 | 0.00593 | 0.0524 | 0.517 |
| NQ {'mid': 52} (T00127) | 181 | 0.0418 | 0.356 | 0.437 |
| NQ {'mid': 78} (T00128) | 205 | -0.00244 | -0.0223 | 0.599 |
| NQ {'short': 11} (T00129) | 203 | 0.00298 | 0.0272 | 0.638 |
| NQ {'short': 17} (T00130) | 183 | -0.074 | -0.645 | 0.735 |
| NQ {'very_short': 1} (T00131) | 222 | 0.15 | 1.41 | 0.126 |
| NQ {'very_short': 3} (T00132) | 179 | -0.0114 | -0.0982 | 0.706 |
| NQ {'buffer_atr': 0.25} (T00133) | 219 | -0.0702 | -0.543 | 0.724 |
| NQ {'buffer_atr': 1.0} (T00134) | 149 | 0.0859 | 0.682 | 0.279 |
| NQ {'swing_n': 2} (T00135) | 193 | 0.0509 | 0.45 | 0.362 |
| NQ {'swing_n': 5} (T00136) | 148 | 0.0147 | 0.115 | 0.538 |
| ES {'long': 104} (T00137) | 191 | 0.0263 | 0.239 | 0.547 |
| ES {'long': 156} (T00138) | 184 | -0.0339 | -0.305 | 0.727 |
| ES {'mid': 52} (T00139) | 175 | 0.0149 | 0.129 | 0.585 |
| ES {'mid': 78} (T00140) | 191 | 0.0444 | 0.4 | 0.478 |
| ES {'short': 11} (T00141) | 191 | 0.0776 | 0.697 | 0.328 |
| ES {'short': 17} (T00142) | 167 | 0.0323 | 0.273 | 0.533 |
| ES {'very_short': 1} (T00143) | 194 | -0.0133 | -0.122 | 0.658 |
| ES {'very_short': 3} (T00144) | 165 | 0.0275 | 0.232 | 0.546 |
| ES {'buffer_atr': 0.25} (T00145) | 194 | -0.00756 | -0.0679 | 0.69 |
| ES {'buffer_atr': 1.0} (T00146) | 142 | 0.0913 | 0.718 | 0.242 |
| ES {'swing_n': 2} (T00147) | 199 | -0.00889 | -0.0828 | 0.702 |
| ES {'swing_n': 5} (T00148) | 145 | 0.00529 | 0.0419 | 0.625 |

36 runs (T00113-T00148): EV NET between -0.15R and +0.15R, smallest raw p 0.126, no neighbourhood of
parameters with a consistent positive EV across markets. The layer-1 null result does not depend on the chosen
horizons, buffer or swing width. Independent audit (`python -m research.article13.audit`): signals re-derived with
plain loops match on every day (12 combinations), 1,525 trade exits re-checked bar by bar with 0 mismatches, all BTC
entries at 09:30 New York, look-ahead check on real BTC data passes.

