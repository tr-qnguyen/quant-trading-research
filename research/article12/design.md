# Research article 12 — daily momentum with a fixed 2% risk per trade, on NQ, S&P 500, EUR/USD and BTC
(declared 2026-12-05, before any result of this test was computed; owner approved every choice below)

## Why
The owner wants to paper trade NQ, S&P 500 and EUR/USD as well as BTC, with their own risk rule: each trade risks
2–3% of equity, derivatives only (long or short, no buy & hold). Article 9's momentum was tested on crypto only.

## Data (daily, holdout from 2025-12-03 excluded via `load()`)
- **NQ** = Nasdaq-100 cash index ^NDX, **ES** = S&P 500 ^GSPC (Yahoo, from 1999-01-04).
- **EUR/USD** spot (Yahoo `EURUSD=X`, from its first day, about 2003).
- **BTC** = BTCUSDT perp daily bars and mark-price bars (Binance), from 2021-01-01, real funding.
- Rates for financing: US 13-week T-bill ^IRX (Yahoo); euro area ECB deposit facility rate (ECB Data Portal,
  series FM.B.U2.EUR.4F.KR.DFR.LEV, carried forward between changes). Index dividends: QQQ / SPY ex-date yield.

## Rules (decided at the daily close t, executed at the open of day t+1)
- **Direction:** s_t = average sign of the 20-, 60- and 120-day log return (article 9 signal). Long if s > 0,
  short if s < 0, flat if s = 0.
- **Stop:** 3 × σ̂, where σ̂ = the GARCH(1,1) forecast of day t+1's daily volatility (article 8 model, monthly
  expanding re-fit, ≥ 365 days of history), as a fraction of the entry price, set from the entry fill.
- **Size:** notional = 2% of equity / stop distance, capped at 3 × equity; fixed in units for the life of the trade.
- **Exit:** the stop is hit (trigger on the day's low / high — mark price for BTC; fill at the stop, or at the open
  if the day opens beyond it, minus slippage), **or** the signal changes sign (exit at the next open; the opposite
  trade, if any, is opened at the same open with a new stop and size).
- **After a stop:** no re-entry the same day; at the next close, if the signal still (or newly) has a sign, enter
  at the following open.

## Costs (ESTIMATED for NQ, ES and EUR/USD; no broker specification available)
- Indices and EUR/USD: 0.02% of notional per side (spread + slippage). BTC: 0.05% taker + 0.01% slippage per side.
- Financing per calendar night held: indices (^IRX + 2.5%) / 360 for longs, −(^IRX − 2.5%) / 360 for shorts,
  longs receive / shorts pay the ETF dividend yield on the ex-date; EUR/USD long pays (r_USD − r_EUR + 1%) / 360,
  short pays (r_EUR − r_USD + 1%) / 360 (1% = assumed broker markup); BTC real funding (positive rate: longs pay).

## Trials (5): NQ, ES, EUR/USD, BTC, and an equal-capital portfolio
Portfolio daily return = mean of the daily returns of the markets trading that day (each market its own 2% risk
on its own equal share of capital). Strategy `mom_risk2` 0.1.0.

## Tests
- Daily net returns, moving-block bootstrap (block 20, 10,000 draws, seed 0), one-sided H0: mean ≤ 0, for NQ, ES,
  EUR/USD and the portfolio; **Holm over these 4**. BTC is reported as a reference (its data are short).
- Reported: CAGR, Sharpe (GROSS and NET), max drawdown, worst month, trades per year, win rate, mean / median trade
  return in R (R = the 2% risk), share of stop exits, long vs short, average leverage, costs and financing paid,
  in-sample (to 2017-12-31) vs out-of-sample (2018-01-01 → 2025-12-02), and buy & hold of each market as a reference.
- **Decision:** "supported" only if the portfolio has Holm p < 0.05 and a positive out-of-sample mean. Only then is
  the daily paper-trading program built. Expectation stated before: Sharpe 0.3–0.7 for a diversified portfolio,
  weaker per market; long drawdown periods.

## Amendment (2026-12-05, before any result) — EUR/USD data
Yahoo `EURUSD=X` daily bars fail a basic check: the close equals the open on most days since 2022 and the next
day's open lies inside the day's high–low range on only ~73% of days (expected ~100% for a 24-hour market), so the
high/low (needed for stops) and the open/close come from inconsistent time windows. No substitute prices are made
(CLAUDE.md). EUR/USD and the portfolio trial wait for the owner's decision on a data source; NQ, ES and BTC run now.
