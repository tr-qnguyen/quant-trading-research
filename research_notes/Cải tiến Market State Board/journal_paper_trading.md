# Paper trading and trade journaling for a beginner discretionary BTCUSDT perp trader (statistical lens)

Context: Binance USD-M BTCUSDT perpetual, ~200 USDT, discretionary order-flow/liquidity setups, 15m to a few days holding. The pre-trade plan row (side, entry, stop, target, setup tag, market state) is copied into the journal. The outcome is computed from 1m klines (first hit of stop or target; both in the same minute = loss).

Numbers marked "computed" were calculated for these notes (Python, standard formulas). They are not quoted from a source.

## 1. Which metrics matter, and which hold up with small samples

### Takeaway
Use the R-multiple (P&L / initial risk) as the base unit. Expectancy (mean R, net of costs) is the main metric. Win rate only means something next to the break-even win rate implied by the planned R:R. Profit factor, SQN and max drawdown are unstable for n < ~100. With 20–60 trades, report mean R and win rate with confidence intervals, not point estimates.

### Cited Findings
- SQN = sqrt(N) x mean(R) / stdev(R). Each trade is first expressed as a multiple of its initial risk (1R). Some practitioners cap N at 100 so that large samples do not inflate the score — [LuxAlgo SQN](https://www.luxalgo.com/library/concept/sqn/); [TradesViz glossary](https://www.tradesviz.com/glossary/system-quality-number/); primary reference is Tharp, *The Definitive Guide to Position Sizing* (cited via [TradingView SQN script](https://in.tradingview.com/script/vTaMXYEn-SQN)).
- SQN rating bands disagree between sources. NexusFi puts "Poor" below 1.6, "Superb" at 5.0–6.9, and calls >7 a sign of curve-fitting. LuxAlgo calls ~2.5–3 good and 3–5 excellent. TradesViz uses other thresholds — [NexusFi](https://nexusfi.com/a/risk-management/system-quality-number-sqn); [LuxAlgo](https://www.luxalgo.com/library/concept/sqn/); [TradesViz](https://www.tradesviz.com/glossary/system-quality-number/). Treat the bands as informal.
- MAE (maximum adverse excursion) comes from John Sweeney, *Maximum Adverse Excursion: Analyzing Price Fluctuations for Trading Management* (1996). Plot MAE/MFE per trade against the final outcome, with winners and losers shown separately, to judge where stops and targets belong — [NexusFi MAE](https://nexusfi.com/a/risk-management/maximum-adverse-excursion-mae); [LuxAlgo MAE/MFE distributions](https://www.luxalgo.com/library/concept/mae-mfe-distributions.md).
- Measure MAE/MFE in R or ATR units, not raw price — [LuxAlgo MAE/MFE-informed management](https://www.luxalgo.com/library/concept/mae-mfe-informed-management.md).
- Practitioner warnings: optimising a stop on 30 trades is overfitting; 200+ trades are recommended for MAE-based stop work. If the winner and loser MAE distributions overlap heavily, MAE gives no clean stop — [NexusFi MAE wiki](https://nexusfi.com/wiki/trading-wiki/MAE) (practitioner rules of thumb, not peer-reviewed).
- The "SQN is a variant of a t-statistic" view: NexusFi says this; I could not verify it in Tharp's own text — [NexusFi](https://nexusfi.com/a/risk-management/system-quality-number-sqn).

### Inferences
- SQN with N uncapped is exactly the one-sample t-statistic of mean R against 0. So "SQN > 2" is roughly "mean R significantly > 0 at ~5%, single test". That makes it the most statistically honest of the trader metrics, as long as N is the true trade count and the R values are net of costs.
- Break-even win rate for a planned reward of W R (gross): p_BE = 1/(1+W). With costs c (in R) per trade: p_BE = (1+c)/(W+1). The tool already computes this. In the journal, compare the Wilson CI of the realised win rate to p_BE, not the point estimate.
- Robustness ranking for small n (inference):
  - Most robust: win rate as a binomial with a Wilson CI; mean R with a bootstrap or t CI.
  - Moderately robust: median R; average MAE/MFE in R.
  - Fragile: profit factor (a ratio, which blows up when there are few losses), max drawdown in R (path-dependent, a single realisation), and largest win/loss.
- Max drawdown: report it, but also bootstrap-resample the trade R sequence to get a distribution of drawdowns. The realised drawdown is one draw from that distribution.
- Store the planned R:R and the realised R separately. The gap between them measures execution or management deviation.
- MAE/MFE can be computed automatically from the same 1m klines used for the outcome. Store them for free; do not use them to tune stops until n is in the hundreds.

### Gaps
- I found no peer-reviewed study of the small-sample behaviour of profit factor or SQN specifically. The robustness ranking above is reasoned from standard statistics, not cited.
- I did not access Tharp's or Sweeney's books directly. Their content is cited through secondary practitioner sites.

## 2. Sample size, confidence intervals, sequential testing, comparing setups

### Takeaway
One to two months of discretionary trading (perhaps 20–60 trades) cannot statistically confirm a modest edge. With 50 trades at a 40% win rate, the 95% Wilson CI is about 28%–54%. For a 2R-target system with a true 45% win rate, about 70 trades are needed for the expectancy to reach t = 1.96, and about 160 to reach t = 3. Use the paper period to check process and catch clearly bad setups, not to prove an edge. SPRT can stop early on a bad setup.

### Cited Findings
- Wilson score interval: (k + z²/2 ± z·sqrt(k(n−k)/n + z²/4)) / (n + z²). The Wald interval is unreliable for small n or p near 0/1 and "many statisticians [advocate] that it not be used". Brown, Cai and DasGupta (2001) found Wilson among the most accurate and robust. Agresti–Coull ("add 2 successes and 2 failures") is an alternative. Clopper–Pearson is conservative — [Wikipedia: Binomial proportion CI](https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval).
- Wald's SPRT: cumulative log-likelihood ratio S_i = S_{i−1} + log Λ_i. Continue while a < S_i < b, with a ≈ log(β/(1−α)) and b ≈ log((1−β)/α). Accept H1 at S ≥ b and H0 at S ≤ a. The bounds are approximate in discrete time — [Wikipedia: SPRT](https://en.wikipedia.org/wiki/Sequential_probability_ratio_test).
- Multiple testing: a t-ratio of 3.0 that is highly significant in a single test may not be significant once multiple tests are counted. The required haircut is nonlinear: marginal Sharpe ratios are penalised heavily, top ones lightly. A flat 50% haircut is "a serious mistake" — [Harvey & Liu, Backtesting (Duke PDF)](https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF); [Man Institute summary](https://www.man.com/maninstitute/backtesting); [CFA digest](https://rpc.cfainstitute.org/research/cfa-digest/2016/03/backtesting-digest-summary).

Computed (95% Wilson CI, observed win rate 40%):

| n trades | 95% CI | ± half-width |
|---|---|---|
| 20 | 21.9%–61.3% | ±19.7 pp |
| 30 | 24.6%–57.7% | ±16.5 pp |
| 50 | 27.6%–53.8% | ±13.1 pp |
| 100 | 30.9%–49.8% | ±9.4 pp |
| 200 | 33.5%–46.9% | ±6.7 pp |
| 400 | 35.3%–44.9% | ±4.8 pp |

Computed (trades needed for the expectancy t-stat to reach a threshold; fixed 2R target / 1R stop, gross of costs; sd(R) = 3·sqrt(p(1−p))):

| true win rate | mean R | sd R | n for t=1.96 | n for t=3.0 |
|---|---|---|---|---|
| 40% | +0.20R | 1.47 | 208 | 486 |
| 45% | +0.35R | 1.49 | 70 | 164 |

Computed (SPRT on win/loss for a 2R-target setup: H0 p = 1/3 (break-even) vs H1 p = 0.45). Each win adds ln(0.45/0.333) = +0.300 and each loss adds ln(0.55/0.667) = −0.192:

| α / β | bounds (a, b) | E[N] if H1 true | E[N] if H0 true | fixed-sample n (same α, β) |
|---|---|---|---|---|
| 0.05 / 0.05 | (−2.94, +2.94) | ~91 | ~94 | 187 |
| 0.10 / 0.20 | (−1.50, +2.08) | ~47 | ~41 | 77 |

### Inferences
- Realistic paper-period yield: a discretionary 15m–multi-day trader may take ~0.5–1.5 trades per day, so 1–2 months gives ~15–90 trades. That is enough to reject a clearly broken setup or to detect process failures, but generally not enough to confirm an edge of +0.2R. Frame the paper period's conclusion as "no evidence against; continue", not "proven".
- The SPRT above treats every trade as an exact +2R or −1R Bernoulli outcome. This fits the plan exactly when the rule is a fixed stop and target (which the 1m-kline auto-scoring enforces). Costs shift p_BE upward, so set H0 at the net p_BE from the tool, not 1/3. Run one SPRT per setup tag, pre-declared. SPRT is designed to be checked after every trade without inflating α; peeking at a fixed-sample t-test is not.
- Bootstrap CI for mean R: resample the n trade R-values with replacement (e.g. 10,000 times) and take the 2.5/97.5 percentiles. It does not need normality, but with n < ~30 it undercovers too. It does not fix serial dependence: block-bootstrap by day or week if trades cluster.
- Comparing setups without multiple-testing traps:
  - Pre-declare the list of setup tags and the one primary metric (net mean R) before the period starts.
  - Count every tag ever evaluated as a test, consistent with the project rule of logging trials.
  - Apply Holm or Bonferroni to per-tag p-values, or require t ≥ 3 in the spirit of Harvey & Liu.
  - Do not split by "market state" after the fact and then report the best cell.
  - With ~5 tags and ~50 trades total, each tag has ~10 trades, which is far too few. Pool the tags for the main test and treat per-tag stats as descriptive only.
- The "both hit in the same minute = loss" rule is conservative. Keep it, and also record a count of how many trades were decided by that tie rule. If that share is large, the stop or target is too tight relative to 1m noise.
- Wilson vs bootstrap: use Wilson for the win rate and bootstrap or t for the mean R. Report both against the net p_BE and 0R respectively.

### Gaps
- I did not fetch a primary source for the bootstrap (Efron), Holm or Bonferroni. These are standard methods but uncited here.
- I found no published guidance specific to trading on SPRT. The SPRT application above is the author's construction from the general SPRT definition.

## 3. Paper vs live biases and how to make paper trading realistic

### Takeaway
Paper trading overstates results mainly through:
- optimistic limit-order fills (touch counted as a fill, no queue position),
- ignored liquidity and slippage,
- trade selection after the fact,
- missing emotional pressure.

Countermeasures:
- Timestamp the plan before entry.
- Count a limit fill only if price trades through the limit.
- Model stop exits as market orders with slippage.
- Use the same trigger price type (mark vs last) as the live order.
- Charge fees and actual funding (fundingTime/fundingRate).

### Cited Findings
- Paper platforms generally do not model queue position. A limit order can "fill" when price briefly touches the level, while live it would sit behind other orders unfilled. Paper also ignores order size versus available liquidity — [TradersPost blog](https://blog.traderspost.io/article/paper-trading-vs-live-results) (vendor blog); [Alpaca forum](https://forum.alpaca.markets/t/paper-trading-fill-delays-of-50-260-seconds-limit-orders-filled-minutes-after-price-crossed/18223).
- Interactive Brokers says its paper fills are simulated from the top of book, with no deep book access, and are "in no way" indicative of real-market fills when they do not match live conditions — [IBKR FAQ: paper limitations](https://www.interactivebrokers.com/support/faq/content/limitations-paper-trading-account-35807733); [IBKR FAQ: paper execution](https://www.interactivebrokers.com/support/faq/content/1112354621).
- Academic: Albers et al. (2025, *Quantitative Finance*) ran live experiments on crypto exchanges. The backtest-to-live discrepancies were strongly correlated with volatility, latency and LOB liquidity. Marketable limit orders have a substantial probability of failing to fill immediately — cited via the search summary of [TradersPost](https://blog.traderspost.io/article/paper-trading-vs-live-results) and an [Oxford Maths page](https://www.maths.ox.ac.uk/node/72052). The primary paper was not fetched; verify.
- Binance stop triggers:
  - Conditional orders (STOP/STOP_MARKET/TAKE_PROFIT…) take `workingType` = `MARK_PRICE` or `CONTRACT_PRICE` (last price). The API default is `CONTRACT_PRICE`.
  - A SELL stop triggers when the chosen price is ≤ triggerPrice.
  - `priceProtect` (default false) blocks triggering when the mark/last spread exceeds a threshold.
  - Source: [Binance USD-M Trade API](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api).
- Binance uses the mark price for liquidation and unrealised PnL. In the UI, the trigger for stop orders is selectable between Last and Mark. A search summary claims the stop-market UI default is Mark Price, but I could not confirm this on the primary page — [Binance FAQ 360033779452](https://www.binance.com/en/support/faq/360033779452); [Binance blog: stop orders](https://www.binance.com/en/blog/futures/what-are-stop-orders-in-binance-futures-2094497753519691034). **Conflict:** API default = last (CONTRACT_PRICE) vs the reported UI default = Mark. Record which one is actually used.

### Inferences
- Fill rules to apply in the auto-scorer:
  1. A limit entry fills only if a 1m bar trades strictly through the limit (low < limit for a buy). A touch is not a fill.
  2. A stop exit fills at the trigger plus a slippage allowance; the tool's cost model already includes slippage.
  3. A target set as a limit fills at the limit, but only on trade-through.
  4. Entries never filled are logged as "missed", not deleted. Missed trades are data: if most winners were "missed", the paper result is biased.
- Mark vs last: if live stops will use MARK_PRICE, the paper scorer should use mark-price 1m klines (Binance provides markPriceKlines) for the trigger and last-price klines for the fill price. This matches the project rule "trigger price ≠ execution price".
- Funding: charge actual fundingRate × notional at each fundingTime the position is held across. Do not assume an 8h interval.
- Selection bias: the plan row must be written, with a UTC timestamp, before the entry price is reached. Any idea that is seen but not taken should still be logged with a "skipped" flag and a reason. Otherwise the journal shows only the trades the trader felt good about.
- Psychology: paper cannot reproduce loss aversion. A sensible step is to go live with minimum size (risk ≈ 0.5–1% of 200 USDT, i.e. 1–2 USDT per trade) after the paper period. Keep journaling identically, and compare the paper and live distributions of R and rule adherence.
- With a 200 USDT account, Binance BTCUSDT minimum notional and lot size may force a larger risk per trade than intended on tight stops. The tool's position sizing should flag this. Not verified here.

### Gaps
- I did not fetch the Albers et al. paper. Its magnitudes are unverified.
- I did not confirm the current Binance UI default trigger (Mark vs Last) or the BTCUSDT minimum notional on a primary page.
- I found no quantitative study measuring the paper-vs-live performance gap for discretionary retail traders.

## 4. Journal fields and low-effort workflows

### Takeaway
The journal should be mostly automatic:
- **Pre-trade (manual, before entry):** plan row, setup tag, market state, confidence, and one screenshot.
- **Post-trade (automatic):** outcome, R, MAE/MFE, fees, funding, hold time.
- **Post-trade (manual, one line):** rule adherence (yes/no + which rule) and emotional state.

Practitioner sources rank rule adherence as the most important process column.

### Cited Findings
- Steenbarger: observations only matter if converted into "simple, concrete goals" — [BabyPips on Steenbarger](https://www.babypips.com/blogs/pipsychology/make-the-most-out-of-your-trading-journal.html). Steenbarger's work with professional traders links consistent journaling, as deliberate practice, to faster skill development — claim reported by [TradeZella](https://www.tradezella.com/blog/what-to-write-in-trading-journal) (secondary, vendor).
- Use a consistent, pre-defined setup label, not free-text descriptions — [MQL5 blog](https://www.mql5.com/en/blogs/post/774480).
- Log rule adherence as yes/no plus which rule was broken; several sources call this the most important process column — [TradeZella](https://www.tradezella.com/blog/what-to-write-in-trading-journal); [Tradeify](https://tradeify.co/education/how-to-keep-a-trading-journal).
- Record emotional state as a separate field — [Journal Plus](https://journalplus.co/learn/guides/what-to-track-trading-journal).
- Prefer process metrics over P&L, since process shows whether the plan was followed independent of market luck — [Tradeify](https://tradeify.co/education/how-to-keep-a-trading-journal); [Botter](https://botter-dev.pages.dev/articles/trading-journal-feedback-loop).

### Inferences
Suggested schema (one row per idea, including skipped ones):

- **Pre-trade, copied from the tool:** `plan_ts_utc`, `side`, `entry`, `stop`, `target`, `planned_RR`, `p_BE_net`, `MC_p_stop_first`, `setup_tag`, `market_state`, `order_type` (limit/market), `trigger_type` (mark/last), `risk_usdt`, `size`.
- **Pre-trade, manual (≤ 15 s):** `confidence_1to3`, `screenshot_path`, `taken/skipped` + `skip_reason`.
- **Auto from 1m klines:** `filled` (Y/N), `fill_ts`, `exit_ts`, `exit_reason` (stop/target/tie-loss/time/manual), `R_gross`, `fees_R`, `funding_R`, `R_net`, `MAE_R`, `MFE_R`, `bars_held`, `tie_rule_applied`.
- **Post-trade, manual (≤ 30 s):** `followed_plan` (Y/N), `rule_broken`, `emotion` (calm/FOMO/fear/revenge/bored), `note` (one line).
- **Weekly review (~20 min):**
  - net mean R with CI; win rate vs p_BE_net with a Wilson CI;
  - SPRT state per pre-declared tag;
  - adherence %;
  - R of rule-following vs rule-breaking trades;
  - tie-rule share; missed-fill share;
  - one concrete goal for next week (Steenbarger).
- Calibration check: compare the tool's Monte Carlo P(stop before target) with the realised stop-first frequency, binned. This tests the tool itself, and the auto-scorer makes it free.

### Gaps
- I found no primary source that documents actual prop-firm journal templates (e.g. SMB Capital); the sources are vendor or education blogs.

## 5. API-based automated journaling once live (Binance read-only)

### Takeaway
Use a dedicated read-only API key with an IP whitelist. Pull fills from `GET /fapi/v1/userTrades` and fees, funding and realised PnL from `GET /fapi/v1/income`. Both keep only about 3 months of history, so sync at least weekly and store everything locally.

### Cited Findings
- `GET /fapi/v1/userTrades` (signed, weight 5):
  - `symbol` is required; `limit` max 1000.
  - The `startTime`–`endTime` window can be at most 7 days.
  - "Only support querying trade in the past 3 months".
  - Fields: `id`, `orderId`, `side`, `positionSide`, `price`, `qty`, `quoteQty`, `commission`, `commissionAsset`, `realizedPnl`, `maker`, `buyer`, `time`.
  - Source: [Binance Account Trade List](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/Account-Trade-List).
- `GET /fapi/v1/income` (signed, weight 30):
  - `incomeType` includes `REALIZED_PNL`, `FUNDING_FEE`, `COMMISSION`, `TRANSFER`, and others; `limit` max 1000.
  - Defaults to the last 7 days; "Income history only contains data for the last three months".
  - Fields: `symbol`, `incomeType`, `income`, `asset`, `time`, `tranId`, `tradeId`.
  - The asynchronous bulk export (`/fapi/v1/income/asyn`) covers up to 1 year per request, limited to 100 requests per month.
  - Source: [Binance Get Income History](https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Get-Income-History).
- Key security:
  - Binance recommends "Restrict access to trusted IPs only" and enabling only the permissions needed. A new key defaults to "Enable Reading"; withdrawals need an explicit UI change.
  - Binance has stated that keys without an IP whitelist get deleted after 30 days of inactivity. Binance.US resets them to read-only after 90 days. The policies differ by entity; verify.
  - Sources: [Binance Academy: API keys](https://www.binance.com/en/academy/articles/what-are-api-keys-and-security-types); [Binance.US best practices](https://support.binance.us/hc/en-us/articles/9842812-Binance-US-API-Keys-Best-Practices-Safety-Tips).

### Inferences
- Use a separate key for journaling with only Enable Reading: no Futures trading, no withdrawals. Whitelist the home public IP. A dynamic residential IP will break the key when it changes; that is the trade-off, and it is acceptable for a weekly sync.
- Keep the key in `.env` (already gitignored per project rules) and never log the signed query string.
- Join: `userTrades.orderId` ↔ the journal plan row (record the orderId when placing the order, or match by time and side). Aggregate `commission`, and `FUNDING_FEE` income between the entry and exit times, into `fees_R` and `funding_R`.
- Because of the 7-day window and 3-month retention, run an incremental sync (`fromId` for trades, `tranId`/time for income) and append to a local immutable raw file. This matches the project's `data/raw` immutability rule.

### Gaps
- I did not verify the current Binance (global) inactive-key policy on a primary page.

## 6. Evidence on retail day-trader outcomes (expectation setting)

### Takeaway
Large-population evidence says almost all retail day traders lose net of costs, and losers rarely learn or quit:
- Taiwan: less than 1% predictably profitable after fees.
- Brazil: 97% of persistent day traders lost money; 0.4% earned more than a bank teller's wage.

The base rate for "my discretionary setup has a real edge" is therefore low, and a short paper period should not overturn it.

### Cited Findings
- Barber, Lee, Liu, Odean (2014, *Journal of Financial Markets* 18:1–24), Taiwan day traders 1992–2006:
  - Traders were sorted by year-y returns. The top 500 earned 61.3 bps/day before fees and 37.9 bps/day after fees in year y+1. Bottom-ranked traders earned −11.5 bps/day before fees and −28.9 bps/day after.
  - "Less than 1% of the day trader population is able to predictably and reliably earn positive abnormal returns net of fees."
  - Source: [IDEAS/RePEc abstract](https://ideas.repec.org/a/eee/finmar/v18y2014icp1-24.html); [working paper PDF](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf).
- The companion learning paper by the same authors reports:
  - more than 90% of day-trading volume comes from investors who predictably lose money;
  - experienced day traders with losing histories keep trading at nearly the same rate as profitable ones.
  - This is reported via search summary of [Barber et al., Learning, fast or slow](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/day%20trading%20and%20learning%20110217.pdf); not fetched in full.
- Chague, De-Losso, Giovannetti, "Day Trading for a Living?" (2019 working paper), Brazil:
  - Sample: everyone who began day trading Brazilian equity futures in 2013–2015 and persisted at least 300 days.
  - "97% of them lost money, only 0.4% earned more than a bank teller (US$54 per day)".
  - The top individual earned US$310/day with an SD of US$2,560; "no evidence of learning by day trading".
  - Source: [EconPapers abstract](https://econpapers.repec.org/paper/spawpaper/2019wpecon47.htm); [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3423101).
  - Note: a search summary quoted 0.5% and 1.1% thresholds from another version. The abstract says 0.4%, so prefer the abstract.
- Follow-up: Chague & Giovannetti, "The COVID-19 and day-trade pandemics in Brazil" (Brazilian Review of Finance), conclude that day trading is systematically unfavourable to individuals — [FGV](https://periodicos.fgv.br/rbfin/article/view/94291) (from the search summary).

### Inferences
- The Brazil 97% figure applies to a survivor group (≥300 days). It is not directly the probability that a new trader fails, but it is still a sobering base rate.
- Both studies are on equities and futures, not crypto perps. Crypto perps add funding, 24/7 trading and leverage, so the cost drag is unlikely to be smaller.
- Practical implication for the decision rule: before risking more than minimum size, require net mean R > 0 with a 95% CI lower bound above 0, or an SPRT accept decision against net p_BE, over a pre-registered set of setups. This most likely takes 100+ trades, i.e. several months, not 1–2.

### Gaps
- I found no comparable large-sample academic study of retail crypto perpetual day traders' P&L.
