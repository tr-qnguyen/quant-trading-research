# Volatility forecasting for BTCUSDT perp at 15m–120h: is "model B" reasonable, what to add

Scope note: research done 2026-12-14 with a ~15-call budget. Several sources were only reachable as abstracts or search snippets (marked). Some PDFs were blocked: Reading/Shen et al. was blocked by bot protection, and the Hansen–Kim–Kimbrough PDF would not decode. Claims taken from training knowledge are marked as such and placed under Inferences or Gaps, not Cited Findings.

## 1. Which model family wins for BTC realised volatility, at which horizon?

### Takeaway
For BTC the published evidence is almost entirely at *daily* horizons (1, 5/7, 22/30 days), not intraday. In most of it, plain HAR-RV is the strongest or joint-strongest model at 1 day. Jump, semivariance and quarticity (HARQ) terms help mostly at longer horizons (7–30 days), and the gains are modest. Realized GARCH is the only GARCH-family model that competes with HAR. No source found gives a clean QLIKE % improvement for BTC at 15m–120h horizons.

### Cited Findings
- Hu, Kuo & Härdle, "Risk of Bitcoin Market" (arXiv 1912.05228). Sample: Jan 2017–Dec 2020, 5-minute data, 1,385 days, Gemini plus a synthetic multi-exchange price. Models: HAR on log RV with 1/7/30-day lags, RVJ (jumps), RSV (semivariances), RSVSJ (signed jumps). Horizons h = 1, 7, 30 days. Results:
  - At h = 1, HAR with only lagged RV outperforms all jump and signed-jump models.
  - At h = 30, separating jumps significantly improves accuracy (Diebold–Mariano test), worth "up to 19 bps annually" in a utility framework.
  - Rolling 90-day coefficients drift over time, which the authors read as structural breaks.
  - Sources: [ar5iv full text](https://ar5iv.arxiv.org/html/1912.05228); [HU Berlin IRTG DP 2019-024](https://www.wiwi.hu-berlin.de/de/forschung/irtg/results/discussion-papers/discussion-papers-2017-1/irtg1792dp2019-024.pdf)
- Same paper, size of jumps: mean RV 0.86 vs mean continuous component 0.70, so jumps are roughly 19% of average RV (my arithmetic from their table). Jumps are detected on 64% of days with the corrected estimator and 42% with the uncorrected one. The introduction says discontinuities "do not contribute much to the risk." — [ar5iv](https://ar5iv.arxiv.org/html/1912.05228)
- Shen, Urquhart & Wang, "Forecasting the volatility of Bitcoin: the importance of jumps and structural breaks". The best 1-day out-of-sample model is HARQ-F-J (HARQ with jumps and structural breaks). This comes from a search snippet; the full text was blocked, so sample and loss magnitudes are not verified. — [Reading repository](https://centaur.reading.ac.uk/87932/1/R%26R_Forecasting%20the%20Volatility%20of%20Bitcoin_complete.pdf)
- Note that the two papers above conflict at h = 1: Hu et al. find plain HAR best, while Shen et al. find HARQ-F-J best. The difference is likely due to different samples and model sets.
- A 2026 MDPI study of 12 cryptocurrencies finds HAR has the lowest out-of-sample forecast errors (Diebold–Mariano tests) for most coins, though EGARCH does very well for the largest-cap coins (search snippet). — [MDPI 2227-7072/14/4/90](https://www.mdpi.com/2227-7072/14/4/90)
- "Neural Realized Measures" (arXiv 2611.07287, 2026 preprint). On 6 cryptocurrencies with 5-minute data, learning the intraday aggregation weights from the forecast objective, instead of plain sum-of-squares RV, improved QLIKE in all 54 paired out-of-sample comparisons. The average gain was about 8% under HAR (search snippet, not verified in full text). — [arXiv 2611.07287](https://arxiv.org/pdf/2611.07287)
- Realized GARCH vs HAR:
  - A 2024 IHS working paper finds Realized GARCH is the only GARCH model that can compete with HAR-RV out of sample, and that jump components matter for BTC. — [IHS WP 2024 (Kunst)](https://irihs.ihs.ac.at/id/eprint/6927/33/ihs-working-paper-2024-gabriel-kunst-cointegrated-portfolios-volatility-modeling-cryptocurrency.pdf)
  - A 2023 *Risks* paper reports Realized GARCH outperforms its counterparts out of sample. — [RePEc jrisks v11 i12 p211](https://ideas.repec.org/a/gam/jrisks/v11y2023i12p211-d1295004.html)
  - An Erasmus thesis finds Realized GARCH best of 6 models on RMSE/MAE. — [EUR thesis](https://thesis.eur.nl/pub/65822/Scriptie-Ries-Schoot-Uiterkamp.pdf)
- Chi & Hao (arXiv 2010.07402, 2020) compare HIST, EMA, ARCH, GARCH and EGARCH on BTC (no HAR). They find GARCH and EGARCH "perform much better than other models", including EMA. The EGARCH asymmetry term is positive and insignificant, so BTC shows no leverage effect in their sample. — [arXiv 2010.07402](https://arxiv.org/abs/2010.07402)
- Erasmus thesis (Verschoor): adding the negative realized semivariance (leverage) to HAR-RV-J improves in- and out-of-sample BTC forecasts. — [EUR thesis](https://thesis.eur.nl/pub/63410/Final_version_thesis_Johan_Verschoor.pdf)
- Aalborg thesis on 4 cryptos: HAR is best on MSE but a small neural network is best on QLIKE, so the choice of loss function can reorder models. — [AAU thesis](https://projekter.aau.dk/projekter/files/484145663/thesis.pdf)
- HARQ background: Bollerslev, Patton & Quaedvlieg (2016), J. Econometrics 192(1):1–18. HAR coefficients are made to depend on estimated RV measurement error (realized quarticity). When the error is low the model is more persistent and reacts faster. The evidence is from S&P 500 and DJIA stocks, 1997–2013. — [Maastricht repository](https://cris.maastrichtuniversity.nl/en/publications/exploiting-the-errors-a-simple-approach-for-improved-volatility-f/); [EconPapers](https://econpapers.repec.org/RePEc:eee:econom:v:192:y:2016:i:1:p:1-18)

### Inferences
- Model B is essentially an intraday-deseasonalised RiskMetrics (IGARCH-like) model. The literature's default challenger is HAR, which is a restricted long-memory AR on RV. HAR's practical advantage over EWMA 0.94 is mean reversion: forecasts for 72–120h pull toward a longer-run level instead of staying flat at v_t. EWMA 0.94 has no mean reversion. That fits the owner's finding that calibrated z² is about 1.00 in-sample but 1.25–1.40 at 72–120h out of sample. A flat EWMA term structure combined with a static scalar c_h cannot adapt when the vol regime shifts.
- The owner's own daily result (HAR best on QLIKE but not significant after Holm) matches the literature: HAR's edge over EWMA at 1 day is real but small. Gains, where they exist, appear at multi-day horizons.
- From training knowledge, not re-verified here: Corsi (2009, J. Financial Econometrics) introduced HAR-RV. Hansen, Huang & Shek (2012, J. Applied Econometrics) introduced Realized GARCH. Patton (2011, J. Econometrics) showed MSE and QLIKE are robust to noise in the volatility proxy, and QLIKE is less sensitive to extreme observations. Using QLIKE plus DM tests with a Holm correction, as the owner does, is standard best practice.

### Gaps
- I found no peer-reviewed BTC study that evaluates forecasts at 15m, 1h or 4h horizons with QLIKE, comparing EWMA-with-periodicity against HAR-on-intraday-RV. The intraday-horizon question is essentially unstudied for BTC in what I could reach.
- I found no QLIKE % improvement numbers for HAR vs EWMA on BTC in 2022–2026 samples, apart from the unverified ~8% "neural realized measures" figure.
- I did not search MIDAS or FIGARCH/long-memory GARCH for BTC specifically. Two 2026 arXiv long-memory GARCH preprints appeared in results ([2609.06422](https://arxiv.org/pdf/2609.06422), [2607.25189](https://arxiv.org/pdf/2607.25189)) but were not read.

## 2. Intraday periodicity in BTC: magnitude, sessions, macro releases, weekend, ETF era; estimation methods

### Takeaway
BTC volatility has strong, statistically robust hour-of-day, day-of-week and even within-hour periodicity. These patterns have strengthened over time and are partly tied to futures funding times. Weekend volatility is about 75% of weekday volatility (CME, 2026), and weekend volume share fell to a record low of about 16% after the 2024 ETFs. Evidence on US macro releases is mixed: the NY Fed found BTC largely orthogonal to macro news, while later studies find CPI/FOMC volatility spikes. Model B's profile (15m slot × weekday/weekend, re-estimated monthly over 365 days) matches the documented structure. Its main risks are noise in a 96×2-slot mean, and the plain mean being inflated by jumps.

### Cited Findings
- Hansen, Kim & Kimbrough, "Periodicity in Cryptocurrency Volatility and Liquidity" (arXiv 2109.12142, 2021). Data: BTC and ETH on Coinbase Pro, Binance and Uniswap V2.
  - There is strong periodicity in volatility and volume by day of week, hour of day, and within the hour.
  - The patterns "have strengthened over the years" and are linked to algorithmic trading and to futures funding times.
  - Models that include periodicity perform substantially better in and out of sample (snippet; magnitudes not extracted).
  - Sources: [arXiv abstract](https://arxiv.org/abs/2109.12142); [PDF](https://arxiv.org/pdf/2109.12142)
- CME Group (2026): BTC weekend volatility "has consistently remained at approximately 75% of weekday levels". The highest weekend vol event was 10 Oct 2025, during the largest crypto-futures liquidation on record (search snippet; the page fetch failed). — [CME Group 2026](https://www.cmegroup.com/articles/2026/aligning-cryptocurrency-derivatives-with-spot-markets-measuring-the-247-trading-opportunity.html)
- Kaiko, June 2024: the weekend share of BTC volume fell to an all-time low of 16%. Kaiko calls this a multi-year trend that spot ETFs have exacerbated. — [The Block](https://www.theblock.co/news/ecosystems/2024-06-30-bitcoin-sees-all-time-low-weekend-trading-levels-following-etf-approvals-kaiko-302705); [Bloomberg](https://www.bloomberg.com/news/articles/2024-06-29/-boring-bitcoin-sends-weekend-trading-volume-to-all-time-lows)
- Macro news, conflicting evidence:
  - NY Fed Staff Report 1052 (intraday event study): Bitcoin is orthogonal to monetary and macroeconomic news, unlike other US asset classes. — [NY Fed SR1052](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1052.pdf)
  - Volmex Labs: CPI and Fed decisions have the largest effects on BTC implied vol (the BVIV index). After CPI, BVIV's range rises by 104.3 points within 1 hour. This is an industry study. — [Volmex PDF](https://volmex.finance/Macroeconomic%20Announcements%20Fuel%20Volatility%20An%20In-Depth%20Analysis.pdf)
  - Int. Review of Economics & Finance (2025): ETH is more sensitive to US announcements than BTC, and pre- and post-announcement windows both matter. — [IDEAS/RePEc](https://ideas.repec.org/a/eee/reveco/v103y2025ics1059056025006720.html)
- Classic estimators: Boudt, Croux & Laurent (2011, J. Empirical Finance) proposed a jump-robust intraday periodicity estimator. My search did not return its page, so it is not verified here. See Gaps.

### Inferences
- Macro-release spikes at 12:30/13:30 UTC (CPI, NFP) happen on specific dates, not every weekday. A slot-mean profile averaged over all weekdays smears them, which slightly inflates the 12:30/13:30 slot on non-release days and understates release days. If the 2022–2026 data show a clear 12:30/13:30 bump, one option is an event-day multiplier for scheduled CPI/NFP/FOMC dates. This is my suggestion, not a tested result from the literature.
- Weekday/weekend is the right first split given the 75% ratio, which works out to a weekend variance ratio of about 0.56. The ETF-era change argues for the existing rolling 365-day re-estimation rather than a fixed profile. A shorter window, such as 180 days, would track changes faster at the cost of more noise.
- From training knowledge, not re-verified: Andersen & Bollerslev (1997, J. Empirical Finance; 1998, J. Finance) used a flexible Fourier form (FFF) to smooth the periodic component. Boudt et al. (2011) replace the mean of r² with robust scale estimators (shortest-half, weighted standard deviation), so a few jumps do not inflate a slot. For model B with 365 days × 96 slots × 2 day types, each weekday slot has only about 260 observations and each weekend slot about 104. A robust or smoothed estimator would reduce noise in the weekend profile.

### Gaps
- I found no BTC-specific magnitudes for session effects by UTC hour (peak/trough ratios for Asia, London and NY) in a source I could read. The Hansen–Kim–Kimbrough PDF did not decode.
- I found no study quantifying how much the BTC intraday profile changed after the January 2024 ETF launch.
- No source I reached tested Boudt–Croux–Laurent vs plain-mean periodicity for BTC forecasting.

## 3. Jumps and heavy tails: do jump-robust measures help BTC forecasts?

### Takeaway
Jumps make up a meaningful but minority share of BTC RV (about 19% in 2017–2020) and occur on most days. Separating jumps (HAR-J, HAR-CJ, signed jumps) does not help at the 1-day horizon in the best-documented study, but it does help at about 30 days. Evidence on intraday jump-robust measures (bipower variation, MedRV) improving BTC forecasts at short horizons is thin.

### Cited Findings
- At h = 1 day, HAR with RV only beats the jump and signed-jump variants. At h = 30, modelling jumps significantly improves forecasts. Positive jumps lower future RV at 7 and 30 days. — [Hu, Kuo & Härdle, ar5iv](https://ar5iv.arxiv.org/html/1912.05228)
- Jumps are about 19% of mean RV and present on 64% of days (corrected estimator), 2017–2020. — [ar5iv](https://ar5iv.arxiv.org/html/1912.05228)
- The 1-day winner in Shen, Urquhart & Wang was HARQ-F-J, a jump-augmented model (snippet). — [Reading repository](https://centaur.reading.ac.uk/87932/1/R%26R_Forecasting%20the%20Volatility%20of%20Bitcoin_complete.pdf)
- Dutta (2024), CME BTC futures: jump-induced volatility gives incremental information beyond the Bitcoin implied vol index (BVIN), and HAR with leverage plus jumps beats standard HAR-type models. — [Springer s40745-024-00517-4](https://link.springer.com/article/10.1007/s40745-024-00517-4); [Osuva PDF](https://osuva.uwasa.fi/bitstream/10024/16910/2/Osuva_Dutta_2024.pdf)
- Nottingham dissertation: HAR-RV-SJ and HAR-RV-J perform best out of sample for BTC. — [Nottingham eprints](https://eprints.nottingham.ac.uk/57681)

### Inferences
- For model B the more relevant jump question is not adding a jump regressor. It is that a single jump r² enters the EWMA with weight (1−λ) and then decays slowly. The owner's example, where the forecast stayed at 5.7% while realised vol fell to 1.9%, is that mechanism. Two literature-consistent fixes:
  1. Feed the EWMA/HAR with a jump-robust input (bipower variation or MedRV at 15m), or winsorise deseasonalised r² before the update. This shortens the memory of isolated spikes.
  2. Use HAR-CJ, where the jump component gets its own small coefficient. The literature typically finds the jump coefficient is small or even negative for the next day, which matches Hu et al.'s finding that positive jumps lower future RV.
- Model B uses 15m returns, so a 4h horizon has only 16 observations of r². With so few observations, bipower variation is noisy. Robustness via winsorisation, or MedRV computed on the 1-day window feeding the update, is probably safer than per-bar BV. This is my judgement and was not tested in a source.

### Gaps
- No BTC study I found compares BV/MedRV vs RV as the *input* to forecasts at horizons shorter than 1 day.
- No source quantified BTC's post-shock forecast lag for EWMA vs HAR directly.

## 4. Implied volatility (Deribit DVOL) as forecast or regressor

### Takeaway
Bitcoin option-implied vol from Deribit contains incremental information beyond HAR/ARMA forecasts at all horizons tested. As a stand-alone forecast it is worse than HAR at short horizons and better at 7–15 days (Hoang & Baur 2020, J. Futures Markets). One preprint finds IV adds little to GARCH. DVOL is a 30-day constant-maturity index, live since 31 Mar 2021. It is free through Deribit's public API with no authentication, at resolutions from 1 s to 1 day. For a 72–120h σ, a DVOL term in a HAR-type regression is the best-supported "new information" upgrade. It cannot help the 15m–4h horizons much, because DVOL is a 30-day quantity.

### Cited Findings
- Hoang & Baur (2020), "Forecasting bitcoin volatility: Evidence from the options market", J. Futures Markets 40(10):1584–1602, using Deribit option trades:
  - IV is less accurate than ARMA/HAR at short horizons but better for 7-, 10- and 15-day-ahead forecasts.
  - "Regardless of forecasting horizon, IV consistently contains incremental information that is not available in model-based forecasts" (abstract and snippets; sample period not verified).
  - Sources: [IDEAS/RePEc](https://ideas.repec.org/a/wly/jfutmk/v40y2020i10p1584-1602.html); [EconPapers](https://econpapers.repec.org/RePEc:wly:jfutmk:v:40:y:2020:i:10:p:1584-1602)
- Contradicting evidence: Chi & Hao (2020 preprint) report that option-implied vol adds little to GARCH in forecasting BTC realised vol (search snippet). — [arXiv 2010.07402](https://arxiv.org/pdf/2010.07402)
- Dutta (2024): jump volatility adds information beyond the BTC implied-vol index (BVIN), so IV does not subsume HAR-type information. — [Springer](https://link.springer.com/article/10.1007/s40745-024-00517-4)
- DVOL facts:
  - Launched 31 Mar 2021. — [CoinDesk](https://coindesk.com/markets/2021/03/31/crypto-options-giant-deribit-launches-bitcoin-volatility-index); [The Block](https://www.theblock.co/news/ecosystems/2021-03-31-deribit-bitcoin-volatility-index-99971)
  - Built from the implied-vol smile of the relevant expiries into one 30-day annualised IV number. — [Deribit on Medium](https://medium.com/deribitofficial/dvol-deribit-implied-volatility-index-72bda8b22ce6)
  - Uses the full strike range, not just ATM. — [Glassnode](https://studio.glassnode.com/charts/derivatives.DvolOhlc?a=BTC&e=deribit)
  - VIX-like, 30-day constant expiration. — [Amberdata docs](https://docs.amberdata.io/docs/analytics/derivatives/volatility-index)
  - Expected daily move is about DVOL/√365, e.g. DVOL 90 implies about 4.5% per day. The raw series is computed every second and smoothed with an EMA of the last 240 points (search snippet of Deribit Insights; not verified on the page itself).
- API: `public/get_volatility_index_data` takes `currency` (BTC/ETH/…), `start_timestamp` and `end_timestamp` in ms, and `resolution` ∈ {1, 60, 3600, 43200, 1D}. It returns OHLC candles and is paginated via `continuation`. It is public, needs no authentication, and the docs state no history limit. — [Deribit API docs](https://docs.deribit.com/api-reference/market-data/public-get_volatility_index_data.md)

### Inferences
- Look-ahead care: use DVOL's *close* of the candle ending at or before t. DVOL is risk-neutral and carries a variance risk premium, since IV is usually above subsequent RV. Use it as a regressor with an estimated coefficient (for example log RV(t, t+h) on log HAR terms plus log DVOL²·h/365), not as a raw σ. Otherwise the forecast will be biased upward.
- DVOL reacts immediately to a regime change, for example the post-shock collapse. That directly addresses model B's lag weakness at 24–120h, which is where the z² = 1.25–1.40 deterioration is seen.

### Gaps
- No peer-reviewed study found that uses DVOL itself (rather than self-computed Deribit IV or BVIN) with 2022–2026 data in a HAR + IV encompassing regression. QLIKE gains from adding DVOL to HAR at 1–5 days for BTC are not quantified in any source I reached.
- The maximum history depth per API call was not documented.

## 5. Practical recommendation for a small discretionary trader (σ at 15m–120h)

### Takeaway
Model B is a sound, literature-consistent design. Deseasonalising with an Andersen–Bollerslev profile is the textbook approach, periodicity is strongly documented for BTC, and the owner's evaluation (QLIKE, DM tests with Holm) is best practice. The single most promising upgrade is to replace the single λ = 0.94 EWMA with a HAR-type, multi-component recursion on deseasonalised 15m RV. That means short (about 1 day), medium (about 1 week) and long (about 1 month) components with estimated weights, optionally with log DVOL as an extra regressor for 24–120h. This targets both known weaknesses: the post-shock lag, and the lack of mean reversion at 72–120h. The literature supports HAR as the BTC benchmark, but its 1-day gain over EWMA is small and often not significant. Expect modest gains, and judge them on out-of-sample QLIKE with DM tests at 72–120h.

### Cited Findings
- HAR is the most frequent best BTC model at 1 day. — [MDPI 2026](https://www.mdpi.com/2227-7072/14/4/90); [Hu, Kuo & Härdle](https://ar5iv.arxiv.org/html/1912.05228)
- Jump and semivariance additions pay off mainly at the 30-day horizon. — [Hu, Kuo & Härdle](https://ar5iv.arxiv.org/html/1912.05228)
- IV helps most at 7–15 days and always carries incremental information. — [Hoang & Baur 2020](https://ideas.repec.org/a/wly/jfutmk/v40y2020i10p1584-1602.html)
- Coefficients drift over time (rolling 90-day windows), which is evidence of structural breaks. — [Hu, Kuo & Härdle](https://ar5iv.arxiv.org/html/1912.05228)
- HARQ makes forecasts more responsive when measurement error is low. — [Bollerslev, Patton & Quaedvlieg 2016](https://cris.maastrichtuniversity.nl/en/publications/exploiting-the-errors-a-simple-approach-for-improved-volatility-f/)
- The choice of loss function can reorder models (MSE vs QLIKE). — [AAU thesis](https://projekter.aau.dk/projekter/files/484145663/thesis.pdf)

### Inferences (ranked upgrade list, all to be tested under the project's trial-logging rules)
1. **HAR on deseasonalised 15m variance (the "intraday HAR").** Build the deseasonalised r² series exactly as in model B, then compute rolling means over about 1 day (96 bars), 1 week (672 bars) and about 1 month (2,880 bars). Regress the future deseasonalised realised variance per horizon on them, in logs, then re-apply the profile sum over future slots.
   - This adds mean reversion, which addresses the 72–120h z² drift, and a fast component, which addresses the post-shock lag.
   - It needs only 3–4 coefficients per horizon, so overfitting risk is low. Estimate on a rolling or expanding window, refit no more often than monthly, and use only data ≤ t.
2. **DVOL regressor for 24–120h.** This is free and adds forward-looking information shown to matter at multi-day horizons. Fit its coefficient to absorb the variance risk premium. History starts in 2021, so 2022–2025 is fully covered.
3. **Jump-robust input.** Winsorise deseasonalised r², or use MedRV/BV over the daily window, so single spikes decay faster. The gain is expected at short horizons after shocks. Literature support for this at the 1-day horizon is weak, so treat it as a hypothesis.
4. **Robust or smoothed periodicity profile.** Options are Boudt–Croux–Laurent style robust scale, or FFF/smoothing across adjacent slots, especially for weekend slots with about 104 observations each. Optionally add an event-day multiplier for scheduled CPI/NFP/FOMC. Expected gain is small but cheap to test.
5. **Calibration c_h.** The trailing-365-day scalar is slow. Once (1) is in place, the HAR regression intercept and slopes already calibrate, so c_h may become redundant. If kept, consider a shorter window and check z² by year.

Pitfalls:
- **Look-ahead.** The profile, HAR coefficients and c_h must be estimated only on data before the forecast origin. The owner already does this for the profile.
- **Overlapping targets.** 72–120h targets overlap heavily, so DM tests need HAC/Newey–West variance with lag ≥ horizon in bars or days.
- **QLIKE needs positive forecasts.** Fit in logs and use a bias correction when exponentiating, e.g. exp(σ²_resid/2), or calibrate after exponentiating.
- **Multiple testing.** Every variant (lags, windows, DVOL on/off, winsorisation level) is a trial and must be logged in `research/trials.csv` and Holm-corrected.
- **Holdout.** Do not tune on the holdout year where z² was 1.25–1.40. That year has already been seen once, so treat further inspection of it as spending holdout.

### Gaps
- No source gives an expected QLIKE improvement for intraday-HAR vs periodic-EWMA on BTC. The owner's own DM test is the only way to know.
- I did not find BTC evidence on MIDAS or on GARCH with intraday periodicity (Andersen–Bollerslev style intraday GARCH) at hourly horizons.
