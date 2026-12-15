# Open data issues of the pre-session dashboard — measurements and plan (no code changed)

Date: 2026-12-08. Follows `research/notes/metric_model_spec.md` (findings F5, F6, F8, F9, F10). Scope: `lab/live/presession.py`
and the data it reads. Nothing in `lab/`, `tests/` or `data/` was changed; downloads for this audit went to the session
scratchpad only.

Labels: **MEASURED** = computed on real data in this audit (source and date given); **CODE** = read in the source;
**ASSUMED** = convention or literature, not checked here; **UNKNOWN** = no data in hand to confirm.

---

## 1. NQ/ES futures roll

### 1.1 What was measured
| fact | value | label |
|---|---|---|
| Yahoo serves single contracts as `NQZ26.CME`, `NQH27.CME`, `ESZ26.CME`, `ESH27.CME`, `MNQZ26.CME`, `MNQ=F` | yes | MEASURED 2026-12-08 |
| Expired contracts (e.g. `NQU26.CME`) | HTTP 404: **no history after expiry** | MEASURED |
| History length of listed contracts (range 2y) | NQZ26, ESZ26, ESH27 from 2024-12-09; NQH27 from 2025-09-18 | MEASURED |
| When `NQ=F` / `ES=F` switch contract | **Monday after expiry**: equal to U26 until Fri 2026-09-18 (expiry, close 29,613.68 = special settlement price, not on the 0.25 tick), equal to Z26 from Mon 2026-09-21 | MEASURED |
| Jump injected into `NQ=F` / `ES=F` on the switch day (log return futures − cash) | NQ +1.09 %, ES +0.79 % | MEASURED |
| Calendar spread today (H27/Z26 − 1) | NQ 1.05 % (281 pts), ES 0.90 % (64.75 pts) | MEASURED |
| Volume on 2026-12-07 | NQZ26 518,800 vs NQH27 7,132; ESZ26 938,107 vs ESH27 24,082 | MEASURED |
| `MNQ=F` equals `MNQZ26.CME` (same price as NQ) | yes | MEASURED |
| CME's own roll date (liquidity moves ~8 days before expiry, i.e. Thu 2026-12-10 for the Dec contract) | convention | **ASSUMED**, not checked on cme.com |

### 1.2 What the roll does to each metric (current dashboard)
The dashboard uses the **cash index** (^NDX, ^GSPC) for ROC, z, EWMA and percentile, and the **futures** for price,
PDH/PDL, PWH/PWL, sessions, H4 swings and ATR (CODE `presession.fetch`). So:

| metric | raw continuous `=F` (now) | effect size |
|---|---|---|
| ROC, z, methods A/B | not affected (cash index) | — |
| EWMA σ, percentile | not affected (cash index) | — |
| ATR(14, D1) | the switch-day true range includes the jump | NQ ATR +4.9 % on 2026-09-21, +2.4 % two weeks later; ES +3.6 % / +1.8 % (MEASURED vs ATR of Z26 alone). Small. |
| PWH/PWL, PDH/PDL, H4 swings, session H/L | for ~1 week after the switch, levels come from the old contract while price is the new one | offset 303.6 pts = **0.64 ATR** (NQ), 55.1 pts = **0.69 ATR** (ES) on 2026-09-21 (MEASURED). Large: a level can look broken or untouched when it is not. |
| Roll week (CME roll date → expiry) | dashboard shows the expiring contract while traders have moved to the next | whole page off by the spread (~1 %) for the trader who has rolled. Dates: ASSUMED. |
| If futures were ever used for ROC/σ | a fake +1 % return four times a year; (1.09 %)² ≈ half of a typical day's variance enters EWMA | hypothetical, not current |

### 1.3 Options
| | raw continuous (`NQ=F`) | back-adjusted continuous | single contract (the one you trade) |
|---|---|---|---|
| prices are real traded prices | yes, but of a contract that changes | **no** (shifted by the roll gaps) | **yes**, of the instrument the order goes to |
| ATR / returns across the roll | jump | clean | clean (no roll inside the series) |
| levels after the roll | wrong frame for ~1 week | right frame, synthetic prices | right frame, real prices of that contract |
| data needed from Yahoo | 1 ticker | both legs on each roll date → **only rolls whose old contract is still listed** (expired = 404). June 2026 roll cannot be adjusted exactly; estimate = futures jump − cash return (error from the 16:00 vs 17:00 close mismatch) | current contract only; Yahoo has ≥ 1 year for listed contracts |
| main weakness | roll week and the week after | needs a stored history of contracts, or approximations; ratio vs difference adjustment is a choice (ratio keeps % returns, difference keeps point distances) | before its roll date the next contract is thin (H27 volume ≈ 1 % of Z26): its older bars may be poor quality — **UNKNOWN**, to be measured |
| fits | nothing well | long-history research on futures (needs paid or stored data: SPEC says NQ/ES intraday = UNAVAILABLE) | **the dashboard**: levels and ATR of what is traded |

**Proposal (owner decides):** dashboard levels/ATR/price from the **single contract you trade**, switched on a declared
roll rule; momentum and volatility stay on the cash index (unchanged, same as article 13). Research stays on the cash
index; back-adjustment is not needed until futures history is part of a study.

### 1.4 Change plan (only after approval)
- File: `lab/live/presession.py` only.
  - `front_contract(now, root, rule)` → e.g. `"MNQH27.CME"`. Quarterly months H, M, U, Z; expiry = third Friday;
    roll per decision D1-b. Pure function.
  - `fetch()`: futures tickers from `front_contract` instead of `NQ=F` / `ES=F`; daily range 6 months; panel text
    shows the contract and the roll date.
  - Volume-crossover rule (if chosen): fetch daily bars of both the front and the next contract, roll on the first
    closed session where next volume > front volume.
- Tests (`tests/test_presession.py`): third-Friday dates for 2026–2027; contract on the day before / of / after the
  roll date; December → March year change (Z26 → H27); volume-crossover picks the first crossing day (synthetic).
- Acceptance: a run between the roll date and expiry shows H27 prices and levels; PWH/PWL equal the weekly high/low of
  that same contract (Yahoo `1wk` bars of `MNQH27.CME`); ATR has no roll jump; the 2026-12-07 values for Z26 stay
  unchanged before the roll date.

---

## 2. Gold weekend candles

### 2.1 What was measured (XAUUSDT perp, 360 daily returns, 2025-12-12 → 2026-12-06, UTC days)
| fact | value |
|---|---|
| mean r² by weekday ×10⁴ (Mon…Sun) | 1.78, 3.14, 3.66, 3.61, 4.68, **0.10, 0.73** |
| weekend share of weekly variance | **4.7 %** (uniform would be 28.6 %) |
| EWMA ratio Monday forecast / previous Friday forecast (calendar method) | 0.936 (two quiet days decay σ by ≈ 0.94) |
| mean percentile rank by forecast weekday | 47–54: the weekly cycle in the percentile is small |
| `GC=F` (COMEX gold futures, Yahoo) | 5 years of daily bars available; weekday return correlation with XAUUSDT 0.84 (different close times: UTC midnight vs New York); roll gaps **UNKNOWN** (not visible in the 5 largest moves, which are real moves) |
| `XAUUSD=X` (spot) on Yahoo | 404 |
| what sets the XAUUSDT price at weekends (Binance index composition while spot gold is closed) | **UNKNOWN** |

With only 52 weekends the 4.7 % is a noisy estimate.

### 2.2 Three ways to measure σ per trading session
Map every calendar day d to a session s(d): Monday–Friday map to themselves, Saturday and Sunday map to the following
Monday.

| | formula | keeps weekend information? | last σ | median σ | last percentile |
|---|---|---|---|---|---|
| A — calendar (now) | h_{d+1} = λ h_d + (1−λ) r_d² over 7 days | yes, but averages quiet days in | 1.55 % / day | 1.39 % | 64 |
| B — folded return | r_s = Σ_{d∈s} r_d (Monday = Fri close → Mon close); h_{s+1} = λ h_s + (1−λ) r_s² | net weekend move yes; the path inside the weekend **no** (Σ r_s² = 0.08959 < Σ r_d² = 0.09083) | 1.73 % / session | 1.66 % | 58 |
| C — session realized variance | v_s = Σ_{d∈s} r_d²; h_{s+1} = λ h_s + (1−λ) v_s | **yes, all of it** (Σ v_s = Σ r_d² exactly) | 1.81 % / session | 1.69 % | 64 |

(MEASURED with the same `ewma_forecast` recursion, λ 0.94, n0 30.)

Effects: the calendar method understates the risk of a weekday session by about **14 %** (1.55 vs 1.81) and by 18 %
at the median; the percentile barely changes (64 vs 64) because it ranks against the same method's own history.
Method C keeps every bit of weekend variance and puts it in Monday's session, where a trader holding over the weekend
carries it.

Trade-offs to decide:
- λ is per step: 0.94 per session means a half-life of 11.2 sessions ≈ 15.7 calendar days (A: 11.2 calendar days).
  Article 8 validated λ 0.94 per **calendar** day on crypto only; for gold neither is validated.
- ROC horizons: 2/14/65/130 sessions (≈ 3, 20, 91, 182 calendar days) vs calendar days (now).
- Session boundary: UTC midnight (simple, matches Binance bars) vs 17:00 New York (gold futures settlement). A
  different boundary needs 15m bars and moves Monday's variance.
- History: 331 forecasts on XAUUSDT vs 5 years on `GC=F` (longer, but another instrument, different close time and
  possible roll gaps).

### 2.3 Change plan (only after approval)
- File: `lab/live/presession.py`: `session_series(close)` builds Monday–Friday session closes and v_s; `sigma_path`
  gets the variance proxy as input (calendar r² for BTC, v_s for gold, cash returns for NQ/ES). Formula stays in
  `volatility.ewma_forecast` (shared with article 8). BTC is not changed (trades 24/7; RQ-B3 is a separate decision).
- Tests: synthetic week with known returns: v_Monday = r_Sat² + r_Sun² + r_Mon²; Σ v_s = Σ r_d²; Monday's folded
  return = ln(C_Mon / C_Fri); σ for a 5-day-only series is identical under A and C; gold panel prints "per session".
- Acceptance: on the 2026-12-07 raw files, gold σ = 1.81 % / session (method C), Σ v_s equals Σ r_d² to 1e-12, BTC,
  NQ, ES numbers unchanged.

---

## 3. Missing candles, incomplete candles, stale data, time zones

### 3.1 What was measured (raw files of the run 2026-12-07 17:08 UTC)
| source | result |
|---|---|
| Binance BTCUSDT / XAUUSDT 1d (1,100 / 362 bars) and 15m (960 bars) | no gaps, no duplicates, on grid, valid OHLC (`quality.check_candles`). The last bar of each is still open at fetch time and is dropped by the code. Outlier flags (7 on BTC 15m, 6 on gold 15m) are real moves (crash of 3–5 Dec), not errors. |
| Yahoo ^NDX / ^GSPC 1d, 5 years | 1,255 rows, no NaN, all stamped 09:30 New York; 50 weekdays without a bar over 5 years (≈ holidays); none unexplained in 2026 by `us_calendar.NYSE_HOLIDAYS`. Holidays before 2026 are **not in the repo**, so older gaps cannot be classified. |
| Yahoo NQ=F / ES=F 15m, 10 days | 192 rows with NaN (dropped by the code). Against a Globex schedule without holidays (Sun 18:00 → Fri 17:00 New York, halt 17:00–18:00): 784 expected, 639 present, **145 missing, all on 26–27 Nov (Thanksgiving)**. Whether CME was closed for all of those or Yahoo lost them: **UNKNOWN** — the repo has no CME holiday calendar. |
| **Yahoo delay** | `regularMarketTime` 16:58:25 UTC at fetch 17:08:25 (NQ and ES): data **10 minutes behind**. The meta has no delay field. One snapshot only. |
| **New finding F11 — incomplete bar passes as closed** | The code keeps a 15m bar if `open + 15 min <= now`. With a 10-minute delay the bar 11:45–12:00 New York was kept at 12:08 although Yahoo's data stopped at 11:58:25: the last "closed" bar is incomplete, and "data age" (8 min) hides the 10-minute delay. |
| Off-grid row | one per series, stamped at `regularMarketTime` (the live partial bar); today dropped only because of the `now` test. |

### 3.2 Validation design (fail-closed)
Statuses per **block** of each market panel: `OK`, `WARN` (shown, with the reason), `FAIL` (numbers **not shown**,
replaced by "INSUFFICIENT DATA: <reason>"), plus `MARKET CLOSED` (no staleness check while the venue is closed).
The market's overview row takes the worst status of its blocks; price FAIL → the whole panel FAILs.

| check | rule (formula) | blocks | severity |
|---|---|---|---|
| V1 time index | UTC tz-aware, strictly increasing, unique (`check_candles`) | all | FAIL |
| V2 grid / time of day | 15m: open time on the 15-min grid; Binance 1d at 00:00 UTC; ^NDX/^GSPC at 09:30 New York; futures daily at 00:00 New York. The single row at `regularMarketTime` is removed first. | all | FAIL (any other off-grid row = suspected time-zone shift) |
| V3 data time | data_time = `regularMarketTime` (Yahoo) or now (Binance); a bar is closed iff open + interval ≤ data_time (fixes F11) | all | — |
| V4 delay | delay = now − data_time; shown on the page | price | WARN if > 15 min, FAIL if > 60 min while the market is open |
| V5 staleness | age = data_time − close of the last closed bar; open-market check only (schedule V7) | price, levels | FAIL if age > 30 min (Binance) / 45 min (futures) while open |
| V6 daily up to date | date of the last closed daily bar = expected last session date (NYSE calendar for cash indices, UTC yesterday for Binance, Globex for futures) | momentum, volatility, PDH/PDL | FAIL |
| V7 missing bars | expected set from the venue schedule over the window each block needs: momentum = last 131 daily bars; σ = last 30 + percentile window; PDH/PWH = the days involved; session levels = every 15m bar of that session; H4 swings = the 15m bars of the 7 H4 bars around the swing | per block | FAIL for the block if any bar is missing in its window (or WARN up to a tolerance, decision D3-a) |
| V8 OHLC | `invalid_ohlc`, `non_positive_price`, `missing_value` from `check_candles` in the needed window | per block | FAIL |
| V9 outliers | `check_candles` robust z > 10 | per block | WARN only (real crashes trigger it) |
| V10 cross-source | futures / cash ratio vs its 20-day median: \|ratio/median − 1\| > 0.5 % | NQ/ES price | WARN (catches a roll switch or a bad print) |
| V11 minimum history | σ needs ≥ 30 + 100 bars (start-up weight 0.94¹⁰⁰ = 0.2 %); percentile needs ≥ 250 forecasts | volatility | WARN below (gold today: 331) |

Where the code goes: the checks re-use `lab/data/quality.check_candles` (SPEC section 3); a new
`presession.validate(market, bars, meta, now) -> DataFrame[block, check, status, detail]` and rendering that hides a
FAIL block. Schedules: Binance 24/7; NYSE from `lab/data/us_calendar.py` (2026–2027 only, raises outside: the
momentum window of 131 sessions starts in May 2026, so it is covered); **CME Globex holiday hours: a new hand-written
list for 2026–2027, source cme.com, needs approval (rule: new calendars are checked against the official page).**

Tests (synthetic, one per rule): a missing day inside the ROC window → momentum FAIL and no ROC printed; missing 15m bar
inside the London session → London levels FAIL, Asia still shown; `regularMarketTime` 10 min behind → the last bar is
dropped and the delay is shown (below the 15 min WARN threshold); off-grid row other than the live one →
FAIL; daily series one session behind → momentum/vol FAIL; Saturday for CME → MARKET CLOSED, not STALE; invalid OHLC →
FAIL; outlier → WARN, numbers still shown; overview shows the worst status.

Acceptance: on the 2026-12-07 17:08 raw files the result is BTC OK, GOLD OK (V11 WARN), NQ/ES OK with "delay 10 min",
and the 11:45 New York bar excluded; on the Thanksgiving window NQ/ES 15m checks return either OK (if the CME
calendar explains all 145 bars) or FAIL for the affected session levels — never silent.

---

## 4. Decisions for the owner

| # | decision | options | recommendation |
|---|---|---|---|
| D1-a | Source of NQ/ES levels, ATR, price | raw continuous / back-adjusted / **single contract** | single contract (1.3) |
| D1-b | Roll rule | CME roll date (8 days before expiry, needs calendar check) / volume crossover (measurable from Yahoo) / at expiry (Yahoo's behaviour) | volume crossover or CME date; both are defensible, it is about when *you* roll |
| D1-c | Micro or full contract tickers | `MNQ…/MES…` (what you trade) / `NQ…/ES…` (more volume) | MNQ/MES: same prices (measured) |
| D2-a | Gold σ method | A calendar / B folded / **C session realized variance** | C (keeps all weekend variance) |
| D2-b | Gold history source | XAUUSDT only (331 forecasts) / GC=F 5y for σ and momentum | XAUUSDT only until GC=F roll gaps are measured |
| D2-c | Gold horizons and λ | per session / per calendar day | per session, consistent with C |
| D2-d | BTC | keep calendar days / apply the same session idea (RQ-B3) | keep: BTC weekend trading is real |
| D3-a | Missing-bar tolerance | 0 (strict) / ≤ 1 bar per window with WARN | 0 for session levels, ≤ 1 WARN for 131-day momentum |
| D3-b | Delay thresholds | WARN 15 min / FAIL 60 min (proposed) or other | as proposed |
| D3-c | CME holiday list | write 2026–2027 from cme.com (manual, like `us_calendar`) / treat holiday gaps as WARN without a calendar | write the list |
| D3-d | Order of work | 3 (validation) → 1 (roll, the Dec roll is this week) → 2 (gold), or 1 first | 1 first if the Dec roll matters this week, otherwise 3 → 1 → 2 |
