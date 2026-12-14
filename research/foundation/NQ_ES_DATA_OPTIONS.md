# NQ / ES data options — independent assessment (2026-12-09)

> **Erratum (later on 2026-12-09, `MOMENTUM_VOLATILITY_CLOSEOUT.md` §5):** §1 links the squared-return ACF at lag 20 to
> "about one bear episode every 5 years". That link is wrong: the ACF measures volatility clustering on a 1–2 month
> scale, while the bear count is a separate empirical count. The "31–87 years" figure is the sample for a single-rule
> Sharpe t-test, not for a directional IC test. The rest of this document is unchanged.

Assessment and planning only. No backtest, no trial, no parameter change, no holdout or article 16 change, no file
moved or deleted, no shared code changed, no process started, no account created.

Evidence labels: **O** = observed today on this machine; **D** = provider documentation (URL); **D(s)** = search
snippet only, because the site is unreachable from this machine; **A** = assumption.

Inputs:
- `research/foundation/REPORT.md`, the `data_audit_*.md` files, `INDEX.md`, SPEC §11, `research/article14/`.
- Three read-only investigations today:
  - a source check, with raw responses in `data/raw/source_checks_20261209/` (51 files, new folder);
  - a sample-size study: `research/foundation/sample_size.py`, output in `research/foundation/output/sample_size_output.txt`,
    tests in `tests/test_foundation_sample_size.py` (descriptive only, no forward-return statistics);
  - an L2 review.

Network note (O): this machine's DNS resolves cmegroup.com, massive.com, fred.stlouisfed.org, investing.com and
www.dukascopy.com to 127.0.0.1, while the hosts file is clean. Claims about those sites are therefore weaker (D(s)).
The cause is probably a filter or DNS setting on the owner's side. Worth checking, because it also hides CME's own pages.

## 1. Independent assessment: are the current NQ/ES requirements appropriate?

**Partly. The single "overall" status is the wrong tool, but the underlying standard is not too strict.**

What was wrong with the framework:
- One overall label per asset (PASS / PARTIAL / BLOCKED) mixes five different things:
  - computing an indicator;
  - exploring;
  - validating predictive value;
  - running a credible out-of-sample backtest;
  - simulating execution.
- NQ/ES became "BLOCKED" because tier 2 needs intraday futures data and L2. That label hides the fact that daily
  research on NQ/ES is better supported than on any other asset: 25 years of futures daily data, 27 years of cash data,
  and the only volatility model that passed its declared validation (GJR-N).

What was right, and the evidence says it should stay:
- **Lower volatility does not mean fewer observations are needed.** It means the opposite on the dimension that
  matters:
  - Equity volatility is far more persistent: squared-return ACF at lag 20 is 0.15 for NQ/ES vs 0.03 for BTC; the
    volatility half-life is 36–51 sessions vs 26 days.
  - So NQ/ES produce **fewer independent regimes per year**: about one bear-market episode every 5 years (5 episodes
    in 25 years for NQ_FUT under the pre-stated 20 % rule).
  - NQ/ES also trade 243 sessions a year against 365 days for BTC.
- **Predictive validation sample sizes are set by effect size and number of tests, not by the asset** (80 % power,
  α 0.05, Holm):
  - IC 0.05 needs an effective n of 3,140 with one test, 6,524 with 36.
  - An annual Sharpe of 0.5 needs 31 years with one test, 65 with 36.
  - None of these depends on the asset's volatility.
- **Hourly data is not 22× daily data.** Within the session hours (the hourly bars between the daily closes),
  volatility clusters, and 67–68 % of NQ/ES variance falls in the 09:00–16:00 New York hours. As a result:
  - The effective n for variance estimation is about 193 a year (NQ) from about 5,350 hourly returns, about 7× the
    daily rate.
  - For an event signal limited to one trade a day, n is bounded by the number of days, whatever the bar size.
- **The intended strategy's tier 2 genuinely needs intraday futures data**, and its defining claims ("absorption",
  "liquidity pulled vs filled", "heatmap confirms") need trade and L2 data. Both are unavailable for CME without
  payment. That part of the block is real.

So the requirement to change is the **framework** (one label → a purpose × readiness matrix, §6), not the
**thresholds**. Lowering thresholds to turn NQ/ES green would change what "validated" means without adding any
evidence.

## 2. Source comparison

| source | exact instrument | history / frequency | access | timezone, closed bars | quality evidence | roll / adjustment | good for | status |
|---|---|---|---|---|---|---|---|---|
| **Yahoo chart API** NQ=F, ES=F, MNQ=F, MES=F | front-month **continuous** CME futures, not back-adjusted | 1d from 2000-09-18 (NQ/ES), 2019-05-03 (micro). **1h: last 730 days by `period1` (from 2024-12-10); the undocumented `range=730d` returns from 2024-07-18** (O). 30m/90m/15m/5m: 60 days. 2m: 59 days. 1m: 8 days per request, last 30 days (O; HTTP 422 messages) | free, no account; unofficial, no SLA, personal-use terms (A) | UTC open-time stamps; the running bar is returned and must be dropped; about 10 min delay (earlier probe) | 1h re-pull vs yesterday: 11,437 common bars, **0 OHLC changes** (O). 1h = 5m aggregate on 1,075/1,075 hours (O). About 4 % of 1h bars missing, 6-hour cash-session holes on expiry days. Daily: 24/10 invalid OHLC rows, 43 NaN closes. Daily close ≠ last 1h close on 205/249 sessions (median 21 pt), so it is probably a settlement value (A, unverified) | rolls on the expiry day or the next business day, not on volume; roll returns must be excluded (`series.roll_flags`) | daily momentum and volatility (roll-excluded); 1h description; forward collection | **viable, single source, short intraday history** |
| Yahoo single contracts (e.g. NQZ26.CME, MNQZ26.CME) | one CME contract | live contracts only: 1h from about 3 months before front month (sparse until then); 1d from listing (MNQZ26 from 2025-09-08). **Expired contracts: HTTP 404** (O) | same | same | NQ=F equals NQZ26 on 1,260/1,260 1h bars since 2026-09-22 (O) | own roll possible only for contracts saved while alive | forward collection to build an own roll and back-adjustment | **viable going forward only** |
| **Dukascopy datafeed** USATECHIDXUSD, USA500IDXUSD | **cash-index CFD**, bid side; not futures, not the index itself | tick/hour files served without login (O for 2013 day files, 2016-06 and 2026-11 hours; 2010–2012 returned 503, so the true start is unknown) | free, no account (O); terms unreadable here (DNS) | UTC; tick volume, not exchange volume | Nov 2026 hourly vs NQ=F 1h: return correlation **0.9865**, sd of the difference 8.3 bp over 445 h; basis +32 bp median (carry) (O). vs ^NDX 16:00 close: within ±10 bp on 19 days (O) | none (cash index) | **long multi-year intraday proxy for cash-session price structure** (sweeps, hourly volatility); not execution | **proxy only; promising, unverified at scale** |
| histdata.com NSXUSD / SPXUSD | 1m bars, source not stated (probably a CFD, A) | page lists 2010 → 2026-11 (O); download via web form | free, no account | unknown | not downloaded | none | possible second proxy to cross-check Dukascopy | proxy, unverified |
| Binance QQQUSDT / SPYUSDT | ETF perps priced from a composite index, 24/7 | from 2026-04-06 (O). **SPXUSDT is the SPX6900 meme coin, not the S&P 500** (O, underlyingType COIN) | free | UTC | 8 months only | none | nothing for research | proxy, too short |
| Massive (formerly Polygon) Futures Basic | CME single-contract aggregates | D(s): $0 plan, 2 years of history, 5 calls/min, data ≥ 8 h old (https://massive.com/futures, https://massive.com/docs/rest/futures/aggregates) | **needs an account (email)**; "no card" stated for free tiers in general (D(s)) | unknown | not tested (no sign-up) | single contracts → own roll | an independent second source for 2 years of CME bars | **unknown, most promising free CME source; owner decision** |
| Stooq nq.f / es.f | continuous | JavaScript bot check; robots.txt disallows (O) | — | — | — | — | — | not viable |
| MarketWatch, Barchart, Google Finance, TradingView export | — | MarketWatch 401 captcha; Barchart empty body; Google has no history endpoint (O); TradingView export needs a paid plan (D(s)) | — | — | — | — | — | not viable |
| Nasdaq Data Link CHRIS | continuous futures | catalogue page returns 404 (O) | — | — | — | — | — | not viable (A) |
| FirstRate, Kibot, Portara, Databento, CME DataMine, IB | contracts, ticks, L2 | paid, card required, or funded account (D(s); SPEC C11) | — | — | — | — | the only route to CME trades and L2 | not viable now |
| Vietnamese brokers via MXV | — | no CME equity-index futures found on mxv.com.vn (O) | — | — | — | — | — | not viable now |
| ^NDX, ^GSPC (Yahoo, existing) | **cash indices** | daily from 1999 (pre-1999 also on disk) | free | 16:00 New York close | cross-checked with Nasdaq official data 2001–2005 (earlier review) | none | long daily history of the underlying; never futures execution | viable for daily research of the index |

**Combining sources** is acceptable only where the difference is modelled and stated:
- Dukascopy CFD vs futures: carry basis about +32 bp; the CFD has no overnight Globex dynamics, tick volume only, and
  is bid-only.
- Yahoo continuous vs single contract: roll timing.
- Futures vs cash: hours and basis.

A spliced "NQ" series made of cash history before 2024 and futures after would carry a level and hours break at the
splice. **Do not splice.** Run each source as its own labelled series and compare.

## 3. Minimum data design per purpose

Readiness levels:
- **L1** compute the indicator;
- **L2** exploratory research;
- **L3** validate predictive value;
- **L4** credible out-of-sample backtest;
- **L5** realistic futures execution simulation.

Numbers marked A rest on stated assumptions; all other numbers are computed in `sample_size.py`.

| purpose (NQ/ES) | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|
| Daily momentum | 130 sessions + 30 warm-up (have) | ≥ 10 years and ≥ 2 bear episodes (have 25 years, 5 episodes) | h = 1, IC 0.05: 12.5–26 years (have 25; the smallest detectable IC with today's data is 0.036–0.052). **h = 20, IC 0.10: 62–129 years: impossible** | single-asset Sharpe 0.3–0.5: **31–87 years (one test) plus an untouched segment: impossible for one asset** | needs settlement prices and the CME roll calendar (Yahoo is probably settlement, unverified) |
| Daily volatility | 30–250 sessions (have) | ~5 years, ≥ 2 high-volatility episodes (have) | QLIKE gain 0.10: 6.5 (NQ) – 15 (ES) years; mean z² ±0.10: 6–9 years; tail 2 % vs 1 %: ~3 years. **Have; already passed (gain 5.6σ+).** Tail 0.2 % vs 0.1 %: 32 years | the same n again on a period not used for model choice: 2010–2025 was used, so independent L4 arrives only around 2032 | intraday σ for stops needs intraday data |
| Hourly momentum / volatility | have (1.37 years pre-cutoff 1h) | 2 years as description only (1 bear in the window) | effect in NY hours only, IC 0.05, m = 12: ~3 years; one trade a day: ~22 years; hourly volatility calibration ~8–10 years (A) | ≥ 15–20 years with ≥ 2 bears per half: not free for futures | as intraday entries |
| OHLCV liquidity (sweep of the previous session high/low, close back inside, NY hours) | have (1h) | **have**: 137–139 event days a year (NQ/ES), ≈ 190 events pre-cutoff | 785–1,469 events at 0.1 R mean, 1 R sd (A) = **5.7–10.7 years**; filtered variants (¼ of events, A) 23–43 years. With 1.4 years: only effects ≥ 0.20–0.28 R are detectable | ≥ 11–21 years with ≥ 2 bears in each half | intraday bar path for SL/TP ordering, ticks for fills |
| Intraday entries (M5/M15) | 60 days of 5m/15m only | ~1 year (≈ 140 events) | same as the liquidity row: 6–11 years per setup | ≥ 11–21 years: **BLOCKED** | ticks + quotes, CME calendar, rolls, MNQ fees; ~100 fills per volatility regime for slippage (A) |
| Order-book signals | CME L2 (paid): **none** | ~3 months ≈ 35 events (A): description only | 6–11 years of L2: only by purchase | impossible without paid history | MBO / queue position: impossible |

What each sample size **can** support:
- 25 years of daily futures data are enough to validate a daily volatility model and to detect a daily momentum IC
  of about 0.05 or larger. That is an unusually large effect for an index.
- 25 years are **not** enough to validate a realistic single-asset momentum Sharpe of 0.3–0.5, by any method. Pooling
  NQ and ES adds little (correlation about 0.9).
- 1.4 years of hourly data can describe intraday structure and detect only very large event effects (≥ 0.2 R).

Comparison with BTC: event frequency of OHLCV sweeps is almost the same (BTC 143 a year), so the **years needed for
intraday L3 are the same for all three assets (≈ 6–11 years)**. BTC has 4.9 free years of intraday futures data;
NQ/ES have 0.07 (15m) or 1.4 (1h).

## 4. L2 assessment

**What the strategy actually needs.** SPEC §11 line by line:
- **Price / OHLCV:**
  - tier 1 momentum (required);
  - tier 1b volatility percentiles (required);
  - NY window and DST (required);
  - liquidity levels PDH/PDL, PWH/PWL, swings, session highs/lows (RQ-E2);
  - sweep (RQ-E5);
  - rejection, micro structure break, close-through, acceptance, retest (RQ-E3/E4 parts);
  - tier 3 structural SL + volatility buffer, R:R ≥ 1.5, hold to SL/TP, risk sizing (required).
- **Trades with aggressor side:** aggressive volume and CVD divergence (RQ-E3); volume profile (RQ-E6).
- **Order book (L2):**
  - limit still resting and replenishment (RQ-E3);
  - liquidity filled vs pulled (RQ-E4), with trades;
  - heatmap (C5, **required as a rule**: support only, never simulated from OHLCV);
  - TP at an opposing limit zone when it means resting orders (RQ-P4).

Consequences:
- Honest OHLCV tests must be named **"sweep rejection"** and **"price breakout with acceptance"**, never "absorption"
  or "pulled liquidity". Article 14's null result covers only these price parts plus bar-level taker delta. Its own
  design marks the L2 parts UNVERIFIED.
- **NQ/ES should not be fully blocked because L2 is missing.** The price parts can be researched on OHLCV, within the
  sample limits of §3. The L2 parts stay BLOCKED for NQ/ES with no free path. BTC L2 results must not be transferred
  to CME.

**BTC L2 collection** (O unless marked):
- The recorder is technically sound:
  - full `depth@100ms` diff stream plus a 1000-level REST snapshot on connect and hourly;
  - sequence check (`pu` = previous `u`);
  - all 14 snapshots bracketed by the stream;
  - a rebuild of 77,183 messages gave 0 sequence breaks and 0 crossed books.
- But in practice:
  - **coverage is about 22 %**: 9.1 hours of data over 41.6 hours of wall clock;
  - **only about 1.3 hours fall in the NY 09–12 window**, all on 2026-12-07;
  - the recorder is not running now;
  - **the clock drifts**: local time lags the exchange by 1.3 s, growing to 5.1 s, because the Windows Time service is
    stopped (`w32tm` error 0x80070426);
  - 6 of 15 files have a truncated last gzip member;
  - 1000 levels cover only ±0.28 % around mid, so resting size at PDH/PDL-type levels is usually unknown;
  - 100 ms netting hides add-then-cancel within each window.
- Free complements:
  - Binance Vision `bookDepth` BTCUSDT (O): daily files 2023-01-01 → T−1, about every 30 s, 12 cumulative bands at
    ±0.2–5 %. This allows a **multi-year coarse depth-imbalance test**, but nothing per level and no replenishment.
  - Tardis without a key: only the first day of each month (O), useful for code checks.
- Expected events (from article 14 frequencies, NY window): about 11 AR0 and 16 LB0 per month per timeframe; with the
  bias filter, 1–2 a month.
  - 3 months ≈ 30–48 events: enough to build the pipeline and detect only very large effects (about 44 bp at n = 30,
    assuming a 4h σ of 120 bp, A).
  - A cost-sized effect (about 12 bp) needs about 400 events ≈ **2–3 years of near-complete NY-window coverage**.
- **Worth continuing only if all of these hold:**
  1. Near-complete NY-window coverage with NTP on.
  2. The L2 features and a small test family declared before looking.
  3. The owner accepts that 3 months is for engineering only.
  4. The bookDepth-band test runs in parallel as the cheap multi-year check.

  At 22 % coverage it is not worth continuing as is.
- Minimum design:
  - Keep the full diff stream and the hourly snapshot (top-N sampling would lose replenishment).
  - Take aggTrades from Binance Vision at T+1 instead of recording trades.
  - Record at least 07:00–13:00 New York every day: about 0.13 GB/day vs about 0.5 GB/day for 24/7. Disk free on C:
    is 242 GB.
  - Count an event only if there is no gap from (level touch − lookback) to event close; report monthly coverage, with
    a target of ≥ 95 %.
  - Daily checks: pu chain, snapshot bracketing, crossed book, rebuilt book vs the next snapshot, exchange-time
    monotonic, truncated files, rebuilt best bid/ask vs kline high/low.
- **Operational consequences:**
  - the PC must be on, awake and online about 19:00–01:00 Vietnam time in winter;
  - sleep disabled;
  - Windows Time service enabled;
  - auto-start (Task Scheduler entry not checked);
  - a staleness alert.

  Nothing was restarted.

## 5. Research designs possible with data available now (conclusions limited accordingly)

1. **NQ/ES daily volatility (tier 1b) on futures:** already at L3; usable for daily risk sizing. Cannot claim intraday
   stop calibration.
2. **NQ/ES daily momentum (tier 1) as a market-state description:** L1–L2. Within the project it cannot be validated
   as a directional signal at realistic effect sizes, by any data quantity available for one or two assets. Any
   directional use must be justified by external, pooled evidence (multi-asset literature) and stated as such, not by
   an in-sample test on NQ/ES.
3. **OHLCV sweep / breakout event study on the Dukascopy cash-index CFD (cash session hours), if the owner approves
   the source:**
   - possibly 2013 → 2025 ≈ 12 years ≈ 1,600 events: in the L3 range of §3;
   - must be declared before looking, with train/validation split by date;
   - every conclusion stated as "on the Nasdaq-100 / S&P 500 cash-index price path during NY cash hours".
   - Then **check transfer** on Yahoo NQ=F 1h (1.4 years pre-cutoff, about 190 events) with a lower bar: same sign, no
     contradiction. That is not a validation of futures execution.
   - Pre-condition: a data audit of Dukascopy (start date, gaps, revisions, DST handling, agreement with ^NDX/^GSPC
     daily) before any event is counted.
4. **Yahoo 1h NQ=F/ES=F (2024-07-18 → 2025-12-02):** exploration of intraday structure and tooling. Detects only
   effects of ≥ 0.2 R. Its post-cutoff half is already-opened holdout and cannot be used as a clean test.
5. **Forward collection from today:**
   - Yahoo 1h every week; 5m/15m every few weeks; 1m weekly;
   - front and next single contracts on every pull;
   - stack pulls with an OHLC-equality check (today's re-pull matched yesterday's file exactly).

   This builds an own futures intraday dataset with a volume roll. It is clean out-of-sample data from the day it
   starts, but single-source and about 10 minutes delayed.
6. **BTC:** the bookDepth-band study (2023→) as the cheap L2 test, and recorder data only under the §4 conditions.

## 6. Risks

- **Look-ahead:**
  - running daily/1h bars returned by Yahoo (drop by close time vs fetch time);
  - Dukascopy hour files of the current hour;
  - session labels (CME 18:00 → 17:00 New York vs UTC day);
  - "previous-day high/low" must use the closed previous CME session, not the UTC day.
- **Roll bias:**
  - Yahoo continuous rolls at expiry: roll-day returns contain the carry jump (median about 97 bp NQ, 46 bp ES);
  - holiday expiries now handled (S1 fix);
  - a back-adjusted series built later must not use future roll information.
- **Source inconsistency:** CFD vs futures basis (+32 bp median, time-varying with rates); tick volume vs exchange
  volume; bid-only CFD prices vs futures trades; Yahoo daily settlement vs last trade (205/249 sessions differ).
- **Survivorship / selection:** none for the index futures themselves. However, choosing a proxy source *because* its
  results look better would be a selection bias, so fix the source before computing any outcome.
- **Insufficient effective sample:**
  - persistent equity volatility means few independent regimes (≈ 1 bear per 5 years);
  - one-event-per-day caps;
  - hourly bars are not independent for variance;
  - Holm families grow with every variant;
  - 1.4 years of 1h data contains one bear episode (2025-04).
- **Holdout:** 2025-12-03 → 2026-12-02 was opened once; every Yahoo 1h bar after the cutoff and all forward data from
  that period are not clean. Only data collected from now on is new.
- **Operational:** single unofficial sources (Yahoo, Dukascopy) can change limits without notice. The Yahoo
  `range=730d` quirk is undocumented.

## 7. Recommended path (ranked)

| rank | action | reliability | cost | feasibility | research value |
|---|---|---|---|---|---|
| 1 | Adopt the purpose × readiness matrix (§8.1) and re-label all four assets with it. No threshold change | high | none | immediate | high: shows what is actually usable |
| 2 | Start forward collection of Yahoo NQ/ES/MNQ/MES intraday + single contracts (weekly job, append-only, OHLC-equality check) | medium (single source) | none; ~MB per week | easy; needs a scheduled task | high long-term: the only free path to own futures intraday history |
| 3 | Audit Dukascopy USATECHIDXUSD / USA500IDXUSD (history start, gaps, DST, vs ^NDX/^GSPC daily, vs NQ=F 1h) **before** any event study | medium (proxy, unverified) | none | needs site access (DNS on this machine) and the owner's approval of a new source | high: possibly ≈ 12 years of intraday price structure, the only route to L3 for OHLCV setups |
| 4 | BTC bookDepth-band study design (2023→) + decide on the recorder under the §4 conditions | high for the bands | none / disk + uptime | easy / operationally demanding | medium: the only L2-type evidence available |
| 5 | Massive Futures Basic as an independent CME source (2 years) | unknown | free tier, account needed | needs the owner's sign-up | medium: second source for CME bars; too short for L3 alone |
| 6 | Paid CME data (Databento etc.) | high | paid, card | not possible now | needed only for L2/trades/execution on NQ/ES |

## 8. Decisions that need the owner

1. **Readiness framework:** replace the single overall status with the purpose × readiness matrix (L1–L5 per
   purpose), with the thresholds in §3 unchanged. This changes how readiness is reported, so it is the owner's call.
2. **New data sources:** SPEC §1 requires approval before a new source is used. The choices are:
   - (a) Dukascopy cash-index CFD as a labelled proxy for intraday price structure;
   - (b) signing up for Massive's free tier with an email account (owner's own action; no card).
3. **Forward collection job:** approve a weekly scheduled Yahoo pull (it runs on the owner's PC).
4. **BTC L2 recorder:** either restart it under the minimum design (NY window, NTP on, sleep off, auto-start, alerts),
   or stop collecting and rely on the bookDepth bands. If restarted, about 0.13 GB/day and the PC must be on 19:00–01:00
   Vietnam time.
5. **NQ/ES directional bias:** accept that NQ/ES tier 1 momentum stays descriptive. It cannot be validated in-project,
   so any use as a filter would rest on external evidence only.

## Direct recommendation

- **Can NQ and ES stay without paid data?** Yes, with a narrower scope:
  - daily risk (tier 1b, already validated on futures) and daily market-state description (tier 1);
  - OHLCV price-structure research on clearly labelled sources.
  - Not order-flow or L2 research, and not futures execution simulation.
- **Most credible scope for each:**
  - NQ and ES are the same in kind (correlation about 0.9; treat them as one research question with two series, not
    two independent confirmations):
    - L3 daily volatility on futures;
    - L2 daily momentum description;
    - L2→L3 OHLCV sweep/breakout studies on a long cash-index intraday proxy (if Dukascopy passes an audit), with a
      transfer check on Yahoo futures 1h;
    - futures intraday L4/L5 only after years of forward collection or paid data.
- **Acceptable for exploration, unacceptable for a final backtest:**
  - single unofficial source (Yahoo / Dukascopy);
  - CFD or cash-index proxy for futures;
  - continuous series rolled at expiry;
  - 1.4 years of 1h data;
  - bar-level (not tick) fills;
  - no settlement verification;
  - ~10 minutes delay in live data.

  A final backtest needs the traded instrument (single contracts, own roll), at least two independent sources or an
  official one, ≥ 11–21 years of intraday history for event setups, and tick or quote data for fills.
- **Change the data requirements or keep them?** **Keep the thresholds; change the framework.** Report readiness per
  purpose and level instead of one overall label. Lower volatility is not a reason for smaller samples. The evidence
  points the other way: persistent volatility gives fewer independent regimes.
- **Next smallest step that materially improves reliability:** a read-only **Dukascopy audit**, about one day of work,
  once the owner approves the source and site access works. If it passes, NQ/ES gain about a decade of intraday price
  history for OHLCV setups. If it fails, that is learned before any event is counted. In parallel, start the
  zero-cost weekly forward collection: every week it is postponed is a week of futures data lost for good.
