# QQQUSDT perpetual: contract, data audit, momentum and volatility status (2026-12-09)

Trial T00324 (descriptive, no trades). Code: `research/qqqusdt/run.py`; loader `research/foundation/series.py`
(`qqqusdt_perp`, `qqqusdt_funding`, key `QQQ_PERP`); output `research/qqqusdt/output/results.json`; tests
`tests/test_qqqusdt.py`. Raw API pages are stored verbatim in `data/raw/binance_api/qqqusdt_20261209/`, including
the exchangeInfo snapshot.

**QQQUSDT is its own instrument.** It is not the QQQ ETF and not NQ futures. No NQ, ^NDX or QQQ-ETF result is
transferred to it.

## 1. Contract (exchangeInfo, 2026-12-09)

- **Contract:** `QQQUSDT`, type `TRADIFI_PERPETUAL`, underlying type EQUITY, margin in USDT, status TRADING.
- **Listing:** onboardDate is 2026-04-06. The first 1h bar opens at 13:00 UTC; the mark price starts on 2026-04-03.
- **Price and size:**
  - tick 0.01, lot 0.01, minimum notional 5 USDT;
  - maintenance margin 2.5 %, required margin 5 %.
- **Fees:** still NOT verified (recheck 2026-12-10). There is no `.env`/API key, so `fapi/v1/commissionRate` cannot
  be called. Public secondary sources disagree: standard USDⓈ-M tier 0.02 % maker / 0.05 % taker; TradFi promotions
  quoted at 0 % / 0.04 % (one guide dated 2026-11-04) and 0 % / 0.025 % (undated); DefiLlama shows 0.0268 % / 0.0568 %
  for TQQQUSDT (a different contract). Decision: keep 0.02 % / 0.05 %. It is the standard tier, so it is
  conservative relative to every promotion found, though not relative to the DefiLlama TQQQ figure. Owner action:
  read the fee on the QQQUSDT contract page, or add a read-only key.
- **Liquidation fee:** 1.5 % (`liquidationFee` 0.015 in exchangeInfo); funding cap/floor ±2 % (`fundingInfo`).

## 2. Data audit

| item | result |
|---|---|
| hourly last-price bars | 5 915, from 2026-04-06 13:00 to 2026-12-08 23:00 UTC, **0 missing hours**, 0 flat bars, 0 zero-volume bars |
| trading hours | 24/7: weekend hours are 28 % of bars, and the mean |hourly return| at weekends is 0.09 %, against 0.18 % on weekdays (the underlying is closed at weekends) |
| last vs mark price | |last/mark − 1|: p99 0.067 %, max 0.38 % |
| daily bars (UTC day) | 245 returns, close_time 2026-04-08 → 2026-12-09; the partial listing day is dropped |
| funding | see the list below this table |
| tracking vs QQQ ETF | 169 common days, perp last price at the ETF close hour vs QQQ close: daily return correlation 0.9994, tracking error 0.073 %/day, mean premium +0.085 % |

**Funding:** 763 events.
- **Intervals:** 745 are 8 h apart, 12 are 1 h, 3 are 4 h, and 2 events have `rateType` "Special"
  (2026-06-22 8 ms after a Regular event; 2026-09-21, the day `fundingInfo.updateTime` changed). Correction
  2026-12-10: they are NOT at the same instant; the loader keeps millisecond times (index unique) and
  `run_daily` charges both, which is right for a position held through both.
- **Cost:** the mean rate is 0.002 % per event, with a maximum |rate| of 0.51 %. A long position held all year
  would pay about 2.2 %.
- **Rule:** the funding engine must use the actual fundingTime of each event, never a fixed 8 h interval.

**Holdout:** every QQQUSDT bar is after the 2025-12-03 holdout cutoff. The ETF tracking check used QQQ data from the
opened holdout, and only as a data audit.

## 3. Momentum and volatility

| module | L1 Calculation Ready | L2 Research Validated | L3 Trading Support |
|---|---|---|---|
| Momentum (ROC/z 130/65/14/2) | READY | **BLOCKED**: 245 days; the 130-day z has only 116 scored days; the rule needs multi-year samples | BLOCKED |
| Volatility (EWMA 0.94) | READY | **BLOCKED**: 215 scored days < 500 (foundation rule) | BLOCKED |

These numbers are descriptive only. With n ≈ 215 the minimum detectable IC is about 0.14, and the sample sits in
the opened-holdout period.
- **Volatility:**
  - mean z² is 1.37, so EWMA σ is too low on average;
  - 2.8 % of days have |z| > 2.576, against 1 % nominal;
  - QLIKE is −7.517 for EWMA94 and −7.551 for RW30, so RW30 is not worse.
- **Momentum:** next-day Spearman IC is −0.16, −0.12, −0.10 and −0.18 for n = 2, 14, 65, 130. All are within or
  near noise, and none is a signal.

The first date validation could be possible: about 500 scored daily returns, which comes around mid-2027. This
needs forward data, never the cash index or NQ.

## 4. Dashboard

QQQ was added to `lab/live/presession.py` as a Binance perp:
- EWMA 0.94 on the calendar clock;
- model evidence shows NOT VALIDATED, because there is no model comparison;
- the volatility percentile is withheld below 250 observations.
