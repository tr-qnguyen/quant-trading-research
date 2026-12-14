# Market-state / regime indicators for BTC at 1h-5d horizons: what has credible evidence

Scope: BTCUSDT perp, discretionary day/swing trader, holds hours to a few days. Owner's own results (BTC 2022-2025, block bootstrap, Holm): 0/25 TSMOM state x horizon cells informative after 12 bps round trip; mild 1-4h mean reversion of 1-2 bps; daily momentum IC -0.044 to +0.019 (not significant); swing-structure trend rule and session-bias rules rejected.

Research limit: about 17 search/fetch calls. Several papers were seen only as abstracts or search snippets. Those are flagged below, and their numbers should be checked against the full text before anything is quoted in a report.

## 1. Academic evidence on BTC time-series predictability at hourly to weekly horizons

### Takeaway
The best-cited directional effects are intraday momentum (first to last half-hour, Shen/Urquhart/Wang 2022) and weekly momentum (Liu/Tsyvinski). Both come from pre-2022 samples, both are gross or only lightly cost-adjusted, and later work disputes them. At the 1-4h horizon the most consistent finding is slight negative autocorrelation, which matches the owner's 1-2 bps reversal. That reversal does not survive about 10 bps of costs. Calendar and session return effects are unstable over time. After the ETF launch, the robust change is where volume and volatility concentrate, not where returns concentrate.

### Cited Findings
- Equity origin: Gao, Han, Li & Zhou (2018) find that the first half-hour return of SPY predicts the last half-hour return, 1993-2013, R² about 1.6% — [Gao et al.](https://c.mql5.com/forextsd/forum/173/intraday_momentum_-_the_first_half-hour_return_predicts_the_last_half-hour_return.pdf)
- Shen, Urquhart & Wang (Financial Review, 2022) report BTC intraday time-series momentum: the first half-hour predicts the last half-hour, with trading volume used to define a "market day" because BTC trades 24/7. They report economic gains, especially in downturns, and attribute the effect to liquidity provision. The strongest predictability is in the highest-volume and highest-volatility sessions. Sample is pre-2021. Costs and out-of-sample tests were not verified (only the abstract was seen) — [Birmingham repository](https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/); [Reading repository](https://centaur.reading.ac.uk/100181)
- Li, Sakkas & Urquhart replicate intraday momentum in 12 of 16 developed equity markets (equities, not crypto) — [Nottingham repository](https://nottingham-repository.worktribe.com/OutputFile/5273196)
- De Nicola (Ledger): negative return autocorrelation appears at larger intraday timeframes such as 1, 2 and 4 hours — [Ledger](https://ledger.pitt.edu/ojs/ledger/article/download/213/212/1232)
- Bysik & Ślepaczuk (2026 arXiv working paper): naive sign-based intraday BTC strategies fail once 10 bps transaction costs are imposed. A cost-aware filter that skips small-forecast trades restores profitability only "in selected configurations", which is a data-mining risk — [IDEAS/RePEc 2606.00060](https://ideas.repec.org/p/arx/papers/2606.00060.html)
- Bakker (Erasmus thesis) finds no evidence of excess returns for intraday technical strategies, but some daily strategies survive data-snooping and cost adjustment (thesis, not peer-reviewed) — [Bakker thesis](https://thesis.eur.nl/pub/41546/Bakker.pdf)
- A Springer (Annals of OR) paper using daily data reports no out-of-sample predictability for Bitcoin — [Springer s10479-019-03357-1](https://link.springer.com/article/10.1007/s10479-019-03357-1)
- Liu & Tsyvinski (RFS 2021): crypto returns are predicted by time-series momentum and investor-attention proxies, mostly at weekly horizons. Realized volatility does not predict BTC returns — [NBER w24877](https://nber.org/papers/w24877); [SSRN](https://papers.ssrn.com/abstract=3226806)
- Liu, Tsyvinski & Wu (cross-section, weekly): momentum earns about 2.7-4.1% per week before costs, a gross pre-2019 figure — [Cowles PDF](https://cowles.yale.edu/sites/default/files/2022-10/LiuTsyvinskiWu2019%20COMMON%20RISK%20FACTORS.pdf)
- Later work disputes crypto momentum (no support with monthly data 2014-2018; severe crashes). The summary was seen via search snippets, so the specific papers were not verified — [Grobys et al. 2025, FMPM](https://link.springer.com/article/10.1007/s11408-025-00474-9)
- Kim & Hansen (arXiv 2607.09426, July 2026), six Binance perps: volatility and volume burst at 1-minute, 5-minute and quarter-hour clock marks, which they link to algorithmic trading. Quarter-hour opening returns are predictable out of sample. Opening order imbalance predicts returns over 4-12 hours, with much weaker effects at finer clock frequencies. Costs were not verified (only the abstract was seen) — [arXiv abs](https://arxiv.org/abs/2607.09426)
- Time-of-day / day-of-week: Baur et al. (2019), more than 15M observations across 7 exchanges, find time-specific anomalies but "no persistent effects over time" — [Finance Research Letters via IDEAS](https://ideas.repec.org/a/eee/finlet/v31y2019icp78-92.html)
- NYSE hours lead BTC activity on-chain and on centralised exchanges. The effect strengthened over time and weakens at weekends, with an activity drop at 21:00 GMT (the NYSE close) — [Jahanshahloo, Corbet & Oxley, Cardiff](https://orca.cardiff.ac.uk/151082/1/1-s2.0-S1544612322003269-main.pdf); [RQFA "tea time"](https://ideas.repec.org/a/kap/rqfnac/v64y2025i1d10.1007_s11156-024-01304-1.html)
- Weekend effect is clearer in volatility than in returns: BTC/ETH volatility rises on weekdays and falls at weekends (Coinbase Pro, Binance) — [arXiv 2109.12142](https://arxiv.org/pdf/2109.12142v1)
- ETF era (2024): Kaiko finds a larger hourly high-low range in US hours and volume spikes at the US open and close, the close being tied to ETF NAV calculation — [Blockworks/Kaiko](https://blockworks.co/news/bitcoin-trading-activity); Coinbase similar — [Coinbase Institutional](https://www.coinbase.com/institutional/research-insights/research/market-intelligence/trading-activity-from-a-us-lens)
- ETF-era return location is contested. One analyst says most post-ETF gains came outside US hours, reversing the prior two years — [Cointelegraph](https://cointelegraph.com/news/bitcoin-price-united-states-market-hours-researcher-btc). DL News reports the European session had the highest futures returns in early 2024 — [DL News](https://www.dlnews.com/articles/markets/bitcoin-etfs-help-traders-in-europe-bag-better-returns/). Both are short windows from the trade press.

### Inferences
- The owner's null on TSMOM states and the 1-2 bps 1-4h reversal match the literature: hourly negative autocorrelation exists but is smaller than a 10-12 bps round trip.
- "Session return bias" flips sign between periods (pre-ETF vs post-ETF, US vs non-US). This is consistent with the owner rejecting session-bias rules. Session should be shown as a volatility/liquidity context (expected range), not as a direction.
- The intraday-momentum and quarter-hour order-imbalance results are the only directional candidates with some out-of-sample claims. Both still need a net-of-cost test on 2022-2025 Binance perp data before going on a dashboard as a signal.

### Gaps
- No peer-reviewed study found that tests BTC intraday momentum or session returns specifically on 2024-2026 (ETF era) data net of costs.
- Could not open the Shen/Urquhart/Wang or Kim/Hansen full texts (blocked or compressed PDF), so their cost treatment and effect sizes are unverified.

## 2. Derivatives-based state variables (funding, OI, basis, long/short, liquidations, options)

### Takeaway
No credible peer-reviewed out-of-sample evidence was found that funding, OI, long/short ratios or liquidations predict BTC direction at 1h-5d net of costs. Most claims are practitioner or event-study work. Funding and basis are well documented as carry and crowding measures, but not as directional timing signals. Options risk reversal has one recent dissertation with significant next-day predictability, which is unreplicated. Liquidation-cascade early-warning work explicitly finds no metric that warns consistently.

### Cited Findings
- He, Manela, Ross & von Wachter, "Fundamentals of Perpetual Futures": crypto perp deviations from no-arbitrage prices are much larger than in traditional FX. Their strategy is a basis/funding arbitrage, not a directional forecast — [arXiv 2212.06888](https://arxiv.org/pdf/2212.06888)
- Christin et al., "The Crypto Carry Trade": funding is the main return source of a short-perp carry position, with a high Sharpe ratio. The paper is about carry, not directional timing — [CMU PDF](https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf)
- Nimmagadda & Ammanamanchi (2019 preprint): BitMEX funding Granger-causes the perp contract within a GARCH framework. Predictive performance not verified — [arXiv 1912.03270](https://www.arxiv.org/abs/1912.03270)
- Industry: Coinbase says changes in funding are associated with price trends over longer periods. This is descriptive, with no OOS test — [Coinbase Institutional primer](https://www.coinbase.com/institutional/research-insights/research/market-intelligence/a-primer-on-perpetual-futures)
- Contrarian funding claims (long when funding is negative) come from practitioner blogs with no methodology — [Medium](https://medium.com/crypto-alpha-drip/the-signal-in-bitcoins-funding-rate-e19abee4842e). Treat as anecdotal.
- Liquidation early warning: Garcia Seuma (2026 arXiv preprint), seven Binance BTC perp cascades. No price, leverage or order-flow metric warned consistently before all seven, and the pattern inverted between Oct 2025 and Aug 2024 — [arXiv 2607.27070](https://arxiv.org/pdf/2607.27070); companion paper [arXiv 2608.03616](https://arxiv.org/pdf/2608.03616)
- Oct 10, 2025 cascade: more than $19B of liquidations in 24h. Hyperliquid liquidity recovery showed two regimes — [Lim 2026, JFDA](https://journals.lincoln.ac.nz/index.php/JFDA/article/view/1395)
- In large events, quarterly futures fall 8-10% more than spot, while perps fall only about 3% more (preliminary) — [Gornall, Rinaldi, Xiao, AEA 2026](https://ftp.aeaweb.org/conference/2026/program/paper/ByyFEfr4)
- K33 (practitioner): BTC tends to underperform over the 30 days after peak long-liquidation spikes, with a negative median, though some spikes mark local bottoms. Small, descriptive sample — [The Block](https://www.theblock.co/news/markets/2025-09-24-whats-next-after-cryptos-fourth-largest-long-liquidation-event-of-2025-372115)
- OI: Glassnode frames abnormally high OI as vulnerability to liquidations and volatility. This is a framing, not a test — [Glassnode](https://insights.glassnode.com/liquidation-heatmaps/). A 2023 study reportedly finds unexpected OI is *negatively* associated with long-run volatility. It was seen only as a secondhand mention and could not be verified.
- Options risk reversal: an SMU dissertation using Deribit daily data, Apr 2021 to Dec 2025 (1,723 observations), finds RR spread coefficients significant in most delta-tenor specifications. The butterfly also shows predictive power, and the effect is concentrated in day 1 after the signal. It is unreplicated and not net of costs — [SMU ink](https://ink.library.smu.edu.sg/etd_coll/887)
- Implied vol adds little to GARCH when forecasting BTC volatility (older sample) — [arXiv 2010.07402](https://arxiv.org/pdf/2010.07402)
- Data availability (free):
  - Binance `openInterestHist`, `globalLongShortAccountRatio`, top-trader ratios and `basis` keep only about 30 days of history. Periods run from 5m to 12h+. Rate limit is 1000 requests per 5 minutes. A backtest therefore needs a self-collected archive or a paid vendor — [Binance docs](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Open-Interest-Statistics)
  - Deribit DVOL history via `public/get_volatility_index_data`, with a currency parameter and a resolution parameter. The exact allowed resolutions and history depth were not confirmed — [Deribit docs](https://docs.deribit.com/api-reference/market-data/public-get_volatility_index_data)

### Inferences
- Funding, basis and OI are best used as **crowding/fragility context**: extreme funding plus high OI means a larger squeeze or liquidation risk and wider stops. They should not be used as a direction call. The evidence does not support a directional rule.
- The 30-day API retention means the owner cannot backtest OI or long/short ratio states without starting their own collector now (or buying data, which conflicts with the no-paid-data constraint). Funding history and klines (which include taker-buy volume) are available in full history on Binance.
- DVOL/RR are the most promising untested candidates with a free, long history (Deribit). Next-day RR predictability is a testable hypothesis inside the owner's existing framework (Holm, block bootstrap).

### Gaps
- No peer-reviewed paper found testing funding-rate *direction* predictability for BTC at 1h-5d out of sample net of costs.
- No academic study found on Binance long/short account ratios as predictors.
- DVOL-as-return-predictor: no paper found. Only a non-peer-reviewed Substack claims low IV predicts lower returns — [Substack](https://unexpectedcorrelations.substack.com/p/the-vix-of-crypto-and-how-options).

## 3. Order-flow / volume variables (taker imbalance, CVD, volume spikes)

### Takeaway
Order-flow imbalance has real but very short-lived predictive power (seconds to minutes) in Binance perp microstructure. That is below a discretionary trader's reaction time and cost threshold. The only multi-hour result is Kim & Hansen's quarter-hour-opening imbalance predicting 4-12h returns, where baseline imbalance shows little predictive association. Volume and volatility spikes predict *more volatility*, not direction.

### Cited Findings
- Binance Futures perps, 1-second order book and trade data 2022-2025, gradient-boosted trees: order flow imbalance has a monotone effect, concave at the extremes. Wider spreads reduce predictability. The horizon is very short — [arXiv 2602.00776](https://arxiv.org/html/2602.00776)
- Kim & Hansen: "baseline order imbalance and one-minute opening order imbalance exhibit little predictive association" with later returns. Imbalance in 15-minute boundary windows predicts 4-12h returns — [arXiv 2607.09426](https://arxiv.org/abs/2607.09426)
- Order-book-based measures beat VPIN and OFI benchmarks in predicting crypto volatility and expected returns — [arXiv 2308.14235](https://pdf.arxiv.org/pdf/2308.14235)
- OFI can nowcast BTC crashes (contemporaneous, not ahead of time) — [Review of Quantitative Finance and Accounting, s11156-023-01148-1](https://link.springer.com/article/10.1007/s11156-023-01148-1)
- Shen/Urquhart/Wang: intraday momentum is strongest in high-volume, high-volatility sessions, so volume acts as a conditioner — [Birmingham](https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/)
- An ML preprint on perps ranks funding-rate volatility and liquidation volume as top features. It is not peer-reviewed and was not verified — [Zenodo](https://zenodo.org/records/19132841/files/main.pdf)

### Inferences
- Rolling CVD or taker imbalance over 1h-1d is unlikely to carry a directional edge the owner can trade after 12 bps. That is consistent with their null results. It is useful as a description of *who is aggressive* and as confirmation of absorption, which they already read by eye.
- The quarter-hour-boundary imbalance result is specific and recent. If tested at all, it should be one pre-registered test, logged in `trials.csv`.

### Gaps
- No study found testing hourly or daily taker buy/sell ratio (from Binance klines) on BTC net of costs at the 1h-5d horizon.

## 4. Volatility-regime conditioning (vol-managed, RV percentile, vol-of-vol, trend strength)

### Takeaway
Volatility is highly forecastable for BTC (HAR-type models out of sample), while direction is not. The robust use of a regime label is therefore **sizing and stop/target width**, not direction. Crypto evidence on vol management comes from momentum portfolios: it reduces crash drawdowns but not tail risk. The equity evidence for Moreira-Muir is itself disputed. No credible evidence was found that variance-ratio or efficiency-ratio "trend strength" labels predict BTC returns.

### Cited Findings
- HAR-type models forecast BTC realized volatility well out of sample. Jumps and signed semivariances help at longer horizons; plain HAR is best at 1 day. HAR beats GARCH most clearly at short horizons — [Reading, Forecasting the Volatility of Bitcoin](https://centaur.reading.ac.uk/87932/1/R%26R_Forecasting%20the%20Volatility%20of%20Bitcoin_complete.pdf); [arXiv 1912.05228](https://arxiv.org/pdf/1912.05228v3.pdf); [Nottingham](https://eprints.nottingham.ac.uk/57681)
- Across 12 cryptos, HAR gives the lowest out-of-sample errors for most (Diebold-Mariano), and EGARCH is strong for large caps — [MDPI 2026](https://www.mdpi.com/2227-7072/14/4/90). HAR beats ML (LSTM) on BTC/ETH/LTC/XRP — [Dundee, Financial Innovation 2025](https://discovery.dundee.ac.uk/ws/files/159332732/s40854-025-00881-x.pdf)
- Moreira & Muir (2017): equity factor portfolios that cut risk when volatility is high earn large alphas and higher Sharpe ratios — [NBER w22208](https://www.nber.org/papers/22208)
- Cowan et al. (103 equity strategies): vol-managed portfolios do not systematically beat unmanaged ones in direct comparisons, though spanning alphas are positive — [Lehigh PDF](https://www.lehigh.edu/~xuy219/research/COWY.pdf)
- Crypto momentum (Grobys et al. 2025): vol management mitigates crashes with significant risk-adjusted intercepts. Tail risk is not significantly changed, and one outlier is 37% of the compounded return — [Springer FMPM](https://link.springer.com/article/10.1007/s11408-025-00474-9)
- Realized volatility does not predict BTC returns (Liu & Tsyvinski) — [NBER w24877](https://nber.org/papers/w24877)
- Volatility has strong weekday/weekend and US-session seasonality — [arXiv 2109.12142](https://arxiv.org/pdf/2109.12142v1); [Blockworks/Kaiko](https://blockworks.co/news/bitcoin-trading-activity)

### Inferences
- A realized-vol percentile (e.g., 24h RV vs a 90-day distribution) plus a HAR forecast of next-24h range is the best-supported context item. Use it for position size (constant-risk sizing) and stop distance. It is an evidence-based way to avoid oversizing in high-vol states.
- Vol-of-vol and efficiency or variance ratios: no BTC-specific out-of-sample evidence was found, so they should be logged as untested hypotheses rather than added as dashboard "signals".

### Gaps
- No study found that tests Moreira-Muir scaling on a single-asset BTC strategy at intraday horizons.
- No academic evidence found on the efficiency ratio or rolling variance ratio as BTC regime filters.

## 5. Most useful context / risk filters (not direction) for a discretionary trader

### Takeaway
Evidence supports context items that forecast **range, liquidity and fragility**. It does not support items that claim to forecast direction. Ranked by strength of evidence:
1. Realized vol percentile plus HAR-forecast range: strong out-of-sample evidence.
2. Session/clock volatility profile (US open and close, ETF NAV close, weekend lull, quarter-hour bursts): replicated descriptive evidence.
3. Funding / basis / OI extremes as crowding and squeeze risk: theory and practitioner evidence, no directional OOS evidence.
4. Implied vol (DVOL) vs realized vol, and the 25-delta risk reversal: one unreplicated study shows next-day RR predictability.
5. Liquidation feed: explains moves after the fact, with no consistent early warning.

### Cited Findings
- Vol forecastability — [Reading](https://centaur.reading.ac.uk/87932/1/R%26R_Forecasting%20the%20Volatility%20of%20Bitcoin_complete.pdf); [MDPI](https://www.mdpi.com/2227-7072/14/4/90)
- Clock-time volatility and volume bursts at 1m, 5m and 15m marks — [arXiv 2607.09426](https://arxiv.org/abs/2607.09426)
- US-hours volume and volatility concentration, NAV-close spike — [Blockworks/Kaiko](https://blockworks.co/news/bitcoin-trading-activity)
- No consistent liquidation early warning — [arXiv 2607.27070](https://arxiv.org/pdf/2607.27070)
- RR next-day predictability — [SMU](https://ink.library.smu.edu.sg/etd_coll/887)

### Inferences
- The board should show *expected move size* and *fragility*, leaving direction to the trader's order-flow read. Each directional candidate (RR, quarter-hour imbalance, intraday momentum) should go through the owner's existing pre-registered test pipeline and be counted in `trials.csv`.

### Gaps
- No study found that measures whether context filters improve *discretionary* trader performance. Any such claim would have to come from the owner's own trade journal, tagged with regime at entry.

## 6. Pitfalls: data mining, multiple testing, regime instability, failed replications

### Takeaway
Crypto return anomalies have a poor replication record. Calendar effects vanish over time, momentum findings are disputed and crash-prone, and cost-aware strategies are often rescued only in "selected configurations". Survivorship of rules after costs should be the default bar.

### Cited Findings
- Calendar anomalies are not persistent over time (Baur et al. 2019) — [IDEAS](https://ideas.repec.org/a/eee/finlet/v31y2019icp78-92.html)
- Crypto momentum is disputed, with no consensus and severe crashes — [Springer FMPM 2025](https://link.springer.com/article/10.1007/s11408-025-00474-9)
- Intraday sign strategies fail at 10 bps, and the "selected configurations" rescue is a multiple-testing red flag — [IDEAS 2606.00060](https://ideas.repec.org/p/arx/papers/2606.00060.html)
- Session return location flipped after the ETF launch — [Cointelegraph](https://cointelegraph.com/news/bitcoin-price-united-states-market-hours-researcher-btc)
- Liquidation precursors invert between events — [arXiv 2607.27070](https://arxiv.org/pdf/2607.27070)
- Vol-managed outperformance fails in direct equity comparisons — [Cowan et al.](https://www.lehigh.edu/~xuy219/research/COWY.pdf)

### Inferences
- The owner's Holm plus block-bootstrap null results are the expected outcome, not a methodological failure. The literature's positive findings are mostly gross, in-sample, or pre-2022.
- Any new dashboard "signal" should count as a trial. Context items that only display vol or range do not need trials because they make no return claim.

### Gaps
- No systematic replication study of BTC short-horizon anomalies over 2022-2026 was found.
