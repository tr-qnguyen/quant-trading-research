# Strategy specification SRL2-v0 — Liquidity Sweep → Reclaim → Order-Flow Confirmation (BTCUSDT perp)

Status: **declared 2026-12-15, before any SRL2 trade or SRL2 backtest.** Paper trading only; no live orders.
Version string in the journal: `strategy_version = SRL2-v0`. Any change to a rule below = new version (SRL2-v1, ...),
journaled and scored separately; every version counts as one trial in `research/trials.csv` (multiple testing).

`[~]` = assumption chosen without looking at SRL2 results; changeable only through the calibration procedure (section 9).

## 0. What is already known (do not re-test, do not ignore)

- Article 14 step 1 tested the **non-order-book** part of this setup (AR0 sweep + close back, AR1 + taker delta, AR2 +
  micro break; M5/M15/H1; 09:00–12:00 NY) on BTC 2021–2025: **0 of 18 variants passed** (Holm p = 1.0), and the opened
  holdout 2025-12-03 → 2026-12-02 agreed (no edge). Prior expectation for SRL2 is therefore **no edge**.
- The only untested component is the **L2 (resting liquidity) confirmation**. SRL2 exists to test whether it adds value.
- 2025-12-03 → 2026-12-02 is no longer a holdout. The only clean out-of-sample data for SRL2 is data recorded after this
  declaration (L2 recording started 2026-12-07; see section 8 for the calibration window).

## 1. Market conditions (all required)

| # | condition | source |
|---|---|---|
| M1 | Tier-1 bias d ∈ {+1 long, −1 short} from the last **closed** D1 bar; bias 0 → no trade | article 13 variant B (130/65/14/2), `momentum.mtf_direction`, SPEC 11 |
| M2 | BTC price data gate HEALTHY at plan time | `lab/data/gate.py` (Board status strip) |
| M3 | L2 book valid (synced, no sequence gap) for the whole sweep bar | `lab/data/l2_book.Rebuilder`, section 4 |
| M4 | No open SRL2 position (RQ-P1 default) and no SRL2 trade yet this UTC day (C9: 1 per day) | journal |

Volatility regime (Board EWMA 0.94 percentile: Low / Normal / High) is **recorded** in `regime`, not filtered on (a
filter is a separate test, H-V).

## 2. Trading session

- Entry frame: **M15** `[~]` (RQ-E1 is open; article 14 found no difference between M5/M15/H1, so this choice uses no
  favourable result; M15 matches the Board's ATR15).
- The sweep bar must **close inside 09:00–12:00 America/New_York** `[~]` (same window as article 14, so results compare).
- The journal `session` column is the killzone tag (`paper.session_of`, asia / london / ny / other) — descriptive only.

## 3. Liquidity reference levels

Article 14 pool, unchanged (`research/article14/design.md`): PDH/PDL, PWH/PWL (UTC), Asia H/L (20:00–00:00 NY), London
H/L (02:00–05:00 NY), swing H4 (fractal n = 3), equal highs/lows (2 H4 swings within 0.1 × ATR(14, H4), ≥ 5 H4 bars
apart). Known only from the close of the bar that defines them. Max age 5 days `[~]`. Each level can create one event.

## 4. Setup definition (long shown; short is the mirror image)

Let t = the M15 sweep bar, L = a sell-side level below price (long, d = +1), ATR = ATR(14, M15) at t.

| step | rule | data, all timestamps ≤ close of t |
|---|---|---|
| Sweep | low_t < L | M15 last-price OHLC |
| Reclaim | close_t > L | M15 |
| Not a breakdown | L − low_t ≤ 1.0 × ATR `[~]` | M15 |
| OF1 — aggression absorbed (executed volume) | taker delta_t < 0 and abs(delta_t) ≥ 75th percentile of abs(delta) over the 96 previous M15 bars (= article 14 AR1) | Binance Vision aggTrades (`lab/data/aggtrades.py`): `is_buyer_maker`, quantity, `transact_time` |
| OF2 — resting bids held (L2) | mean `imbalance_band` (10 bp band, `l2_book.top_of_book`) over the last 60 s of t ≥ 0 `[~]` | rebuilt L2 book, 1 s rows (`l2_book.book_1s`) |

OF1 measures **executed** volume; OF2 measures **resting** quantity. They are different things and are never
substituted for each other. OF2 says nothing about queue position, order identity, spoofing or pulling (market-by-price
L2 cannot show these), and SRL2 makes no such claim.

## 5. Entry, stop, target, holding

- **Entry:** taker, open of the first full minute after the plan is logged (`paper.py` fill rule) + entry slippage. The
  plan must be logged within **5 minutes** of the close of t `[~]`; later → invalid (stale).
- **Stop:** low_t − 0.2 × ATR (rulebook 6 / `ict.BASE_CFG["stop_atr_buffer"]`). Triggered by **mark price**, filled at
  the stop or the gapped open minus max(0.02 % × stop, 0.1 × ATR15) (`paper.py`).
- **Target:** the nearest buy-side level of the section 3 pool above entry that gives **net R ≥ 1.5 after fees,
  slippage and expected funding** (C7); if the nearest does not, the next one; none within 5 levels → no trade.
- **Maximum holding:** 72 h `[~]`, then exit at the next minute open as taker. (SPEC C8 says hold to SL/TP; the time
  limit exists so every trade settles — owner to confirm, section 10.) No move to break-even, no partial exit (C8).

## 6. Risk and costs

- Risk per trade: **0.5 %** of paper equity `[~]` (C9 range 0.25–3 %). Account limits from `paper.LIMITS` (day −3R,
  week −6R) also apply.
- Fees: taker 0.05 % / maker 0.02 % per side (VIP0, UNVERIFIED per SPEC section 9), target filled as maker.
- Slippage: entry 0.01 % `[~]`; stop as in section 5.
- Funding: real `fundingTime` and `fundingRate` from Binance while the position is open (no fixed 8 h interval).
- Every result is NET; GROSS is shown only labelled as such (`paper.py` splits GROSS, slippage, fees, funding).

## 7. Invalid setup and no-trade conditions

No trade when any of: M1–M4 fails; sweep bar closes outside the window; OF1 or OF2 not met; L2 or aggTrades data for t
missing or invalid; a high-impact US release (FOMC, CPI, PCE, NFP) within ±30 min of entry `[~]` (RQ-E8, C10: blocks
new entries only); no target with net R ≥ 1.5; plan later than 5 min after the bar close.

## 8. Evidence and rule compliance (journal)

- `setup_evidence`: level type and price, low_t, close_t, ATR.
- `orderflow_ref`: raw L2 file and local ms of the end of bar t (`<day>/<hour>_<conn>.jsonl.gz@<ms>`), so the book can be
  replayed to exactly that moment.
- `rule_check`: "ok" or the list of rules not met, filled **at plan time**. OF1 uses aggTrades, which Binance Vision
  publishes the next day: OF1 is re-checked mechanically from the archive after publication, with data ≤ close of t
  only. A trade whose plan-time check disagrees with the archive check counts as an **execution / compliance error**,
  not as strategy performance.
- Closed trades are changed only through `paper.amend` (audit trail in `paper_audit.csv`).

## 9. Calibration procedure for `[~]` values

- Allowed input: **distributions of the features only** (imbalance, delta, ATR), never trade outcomes or returns.
- Calibration window: L2 + aggTrades from 2026-12-07 to 2026-12-31. Allowed change: set the OF2 threshold to a quantile
  of the window's own distribution if 0 turns out to fire on (almost) every or no bar. Result → SRL2-v1, declared
  before use; trades from v0 and v1 are scored separately.
- Evaluation data: everything after the version's declaration date.

## 10. Evaluation and decision rules

- Report (`python -m lab.live.paper settle` → `paper_score.md`): net expectancy (R and USD), profit factor, average R,
  win rate, average win / loss, max drawdown (R), MAE / MFE, by session, regime and setup condition, fee and
  slippage sensitivity (GROSS, ×1, ×2, ×3), and strategy vs execution vs compliance separately.
- **No conclusion about edge before 100 closed SRL2 trades** (SPEC journal rule); 10–20 trades are reported with their
  confidence interval only. At roughly 1 trade per eligible day this takes months.
- The question SRL2 answers is **whether OF2 adds value over the already-failed AR1**. The clean test is a mechanical
  replay of sections 1–7 over the recorded L2 data (same events with and without OF2), declared as its own article
  before it is run. Paper trades show executability; they are too few to settle the question alone.
- Open questions for the owner: (a) is a 72 h time stop acceptable under C8; (b) 0.5 % risk; (c) entry frame M15.
