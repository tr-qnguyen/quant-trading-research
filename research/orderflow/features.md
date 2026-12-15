# Order-flow features (BTCUSDT perp) — definitions

Code: `lab/signals/orderflow_l2.py` (features), `lab/data/l2_book.py` (book rebuild, replay), tests:
`tests/test_orderflow_l2.py`. Validation on recorded data: `feature_validation_20261215.md`.

## Inputs and what they are

| kind | source | what it shows | what it does NOT show |
|---|---|---|---|
| **Executed trades** | Binance Vision daily aggTrades: `transact_time` (exchange ms), `price`, `quantity`, `is_buyer_maker` | volume that actually traded, and which side crossed the spread | resting orders, cancelled orders |
| **Displayed liquidity** | own L2 recording (`depth@100ms` diffs + hourly REST snapshots, 1000 levels a side), rebuilt per event | total resting quantity per price level at each update | queue position, number of orders, who owns them, hidden / iceberg size, anything beyond the snapshot depth (≈ ±1 % at sync) |
| **Inferred liquidity change** | displayed change, optionally net of executed volume | net additions minus cancellations, as an inference | which orders were added or cancelled, or why |

No feature labels a change in displayed size as "absorption", "spoofing" or "pulling": market-by-price data cannot tell
those apart from ordinary order flow.

## Time convention (no look-ahead)

- Book rows: one per second s with a valid book, the state after the **first event received in s** (local clock).
  Seconds without a valid book (before a snapshot resync, after a sequence gap) are absent and never forward-filled.
- Trades: a trade with exchange time T belongs to second floor((T + lag) / 1000). lag = local receive time − exchange
  event time E of the depth stream in the same exchange minute, **99th percentile** (`replay_window(...)["lag_by_minute"]`).
  The local clock was 1–16 s behind Binance on 2026-12-07 → 12-14 and drifted about 2 s a day (`l2_coverage.md`), so
  a fixed lag would misplace trades; the high percentile errs on the late side.
- A feature at second s is available at the end of s and uses only rows ≤ s. Rolling windows require all their
  seconds present; otherwise NaN.
- Exchange time can always be recovered: every depth event carries E, every trade T.

## Features

Notation: Pb, Pa best bid / ask; qb, qa quantity at them; Qb, Qa quantity within ±10 bp of the mid; ' = previous
second; k = window in seconds (default 10).

| feature | formula | unit | missing → | example (from the tests) |
|---|---|---|---|---|
| `spread_bp` | (Pa − Pb) / mid × 10⁴ | bp | no book row | 100.0 / 100.1 → 9.995 bp |
| `depth_imbalance` | (Qb − Qa) / (Qb + Qa) | [−1, 1] | no book row | Qb 30, Qa 10 → 0.5 |
| `ofi` (per second) | 1{Pb ≥ Pb'}·qb − 1{Pb ≤ Pb'}·qb' − 1{Pa ≤ Pa'}·qa + 1{Pa ≥ Pa'}·qa' (Cont, Kukanov, Stoikov 2014) | BTC | NaN if s−1 missing | bid qty 5 → 7 at the same price: +2; bid up to qty 3 and ask up from qty 4: +7 |
| `ofi_ks` | sum of `ofi` over s−k+1 … s | BTC | NaN unless all k present | +2, +7 → 9 |
| `bid/ask_depth_change_ks` | Qb(s) − Qb(s−k), Qa(s) − Qa(s−k) | BTC | NaN unless s−k … s present | Qb 50 → 48: −2 (depletion of displayed bids) |
| `net_replenishment` (inferred) | bid: ΔQb + aggressive-sell volume over k; ask: ΔQa + aggressive-buy volume | BTC | as depth change | 6 sold into the bids while Qb fell only 2 → +4 added |
| `buy_qty`, `sell_qty`, `delta` | aggressor buy / sell volume in s; delta = buy − sell; `is_buyer_maker` true = **seller** aggressor | BTC | 0 (no trade = zero volume) | buy 2, sell 1 → delta +1 |
| `cvd` | cumulative delta from the start of the frame | BTC | – | +2, −1.5 → 2, 0.5 (level arbitrary) |
| `delta_ks` | sum of delta over k seconds | BTC | NaN unless all k book seconds present | – |
| `volume_imbalance_ks` | Σ delta / Σ (buy + sell) over k calendar seconds | [−1, 1] | NaN when nothing traded | buy 3, sell 1 → 0.5 |
| `trailing_quantile` | q-quantile of the previous `window` values (s excluded) | – | NaN until full | [1, 2, 3] → 3 at s = 100 |
| `price_response` (**outcome**) | sign(delta) × (mid(s+h) / mid(s) − 1) × 10⁴ for seconds with |delta| ≥ threshold | bp | NaN if the book is missing at s or s+h | uses the future by design: event studies only, never an input at s |

## Known limitations

- 1-second sampling: OFI and depth changes miss what happens inside a second (several depth updates). Event-level
  versions are possible from the same raw data if a test needs them.
- The ±10 bp band moves with the mid, so a depth change mixes order activity and price movement.
- `net_replenishment` assumes every aggressive trade executed inside the band; large sweeps beyond 10 bp break this.
- Book depth beyond the snapshot (1000 levels) is unknown until those levels update; band features stay well inside.
- Coverage: L2 exists only while the recorder ran (11.4 % of the time from 2026-12-07 to 12-15). Any feature needing
  history (trailing quantiles) needs that history to be valid book time.
- aggTrades are published the next day; live use needs the aggTrade stream (not recorded) or waits for publication.
- Each aggTrade aggregates fills of one taker order at one price; one order that walks the book is several aggTrades.
