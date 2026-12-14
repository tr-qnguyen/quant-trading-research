# H1-R data readiness — BTCUSDT USD-M (2026-12-08)

Scope: data and methodology readiness only. No H1-R backtest, no article 16 trial, no strategy result was computed.
H1-R = volatility targeting as risk control (owner decision 2026-12-08), **not** an edge claim.
Scripts:
- `research/h1r/fetch.py` (download, manifest)
- `research/h1r/validate.py` → `research/h1r/output/data_validation.json`
- `research/h1r/normalize.py` → `data/processed/h1r_pre2021/`

Independent review: §8.

## 1. Inventory and provenance

Raw (new folder, nothing existing touched): `data/raw/h1r_pre2021/`, 143 files.
`manifest.jsonl` records the URL (or endpoint + query encoded in the file name), UTC download time
(2026-12-08 ≈ 13:05 UTC), size and SHA256 for each file.

| source | files | what | integrity |
|---|---|---|---|
| data.binance.vision, monthly, `futures/um` | 70 (+ 70 official `.CHECKSUM` files) | 2020-01 → 2021-02: klines 1d, 15m; markPriceKlines 1d, 15m; fundingRate | each zip's SHA256 = official `.CHECKSUM`, checked at download and again offline (`python -m research.h1r.fetch --checksums`: 70/70 match; the checksum files are kept next to the zips, added to the manifest) |
| fapi.binance.com REST (no key, free) | 73 | klines / markPriceKlines 1d + 15m and fundingRate, 2019-09-01 → 2021-03-01, plus `exchangeInfo` | verbatim responses saved before parsing; no official checksum exists |

What the archive offers (S3 listing checked 2026-12-08, not assumed from documents):
- Monthly BTCUSDT files: **2020-01 → 2026-11**, 83 months, none missing.
- Daily klines files: 2019-12-31 → 2026-12-07.
- Daily mark files: start 2019-12-23.
- **Nothing before 2019-12-23 is in the archive**, so 2019-09-08 → 2019-12-31 exists only through REST.

Contract identity (`exchangeInfo`): BTCUSDT, contractType PERPETUAL, margin/quote USDT, onboardDate **2019-09-08 17:55
UTC**, price precision 2. Same symbol and contract as the project's existing 2021+ data. Normalised output:
`data/processed/h1r_pre2021/BTCUSDT_{last_1d,last_15m,funding}.parquet`. Each row carries `source` (vision / api)
and `flag` (known defect, not repaired).

## 2. Coverage and conventions (measured)

| dataset | first | last | rows | gaps / dupes / order | notes |
|---|---|---|---|---|---|
| last 1d, Vision | 2020-01-01 | 2021-02-28 | 425 | 0 / 0 / 0 | open_time ms epoch UTC; day = 00:00 → 24:00 UTC |
| last 15m, Vision | 2020-01-01 | 2021-02-28 | 40,800 | 0 / 0 / 0 | |
| mark 1d, Vision | 2020-01-01 | 2021-02-28 | 425 | 0 / 0 / 0 | |
| mark 15m, Vision | 2020-01-01 | 2021-02-28 | 40,799 | **1 gap (2020-01-19 13:15)** | |
| funding, Vision | 2020-01-01 00:00 | 2021-02-28 16:00 | 1,275 | 0 / 0 / 0 | 3 events every day at 00/08/16 UTC (+0–45 ms), 8 h interval throughout; rate range ±0.003 (cap) |
| last 1d, REST | 2019-09-08 | 2021-02-28 | 540 | 0 / 0 / 0 | 2019-09-08 is a partial listing day |
| last 15m, REST | 2019-09-08 17:45 | 2021-02-28 | 51,769 | 0 / 0 / 0 | 15 zero-volume bars (2019-09-08 18:00 → 09-09 02:30) |
| mark 1d / 15m, REST | **2019-12-23** | 2021-02-28 | 434 / 41,616 | 15m: same 1 gap | no mark price before 2019-12-23 |
| funding, REST | **2019-09-10 08:00** | 2021-02-28 16:00 | 1,613 | 0 / 0 / 0 | `markPrice` empty on all 1,613 rows (as already known before 2023-10-31) |

The 1d and 15m outlier flags (e.g. 2020-03-12) are real market moves (the 2020-03 crash), not errors. They were
checked against the 15m path and the other channel.

## 3. Validation results

| check | result |
|---|---|
| Vision vs REST, overlap 2020-01 → 2021-02 | last 1d / 15m, mark 1d / 15m, funding rate: **max relative difference 0.0** on every common row (425 / 40,800 / 425 / 40,799 / 1,275 rows); same funding timestamps to the second |
| Vision 2021-01..02 vs the project's existing processed data | last 1d (59 rows) and funding (177 rows): **identical** |
| last 1d vs aggregation of 15m, Vision | 425 days: **identical** (volume to 6e−16) |
| last 1d vs 15m, REST 2019 | **3 defective days + 1 follow-on**: 2019-09-08 15m bars 17:45–18:45 fixed at the 10,000 placeholder (2 trades, then none), first real price 10,344.77 at 19:00, the 1d open 10,000 is the placeholder;  2019-09-24 1d bar frozen at ≈ 19:00 UTC (low = close = 8,645.61 vs 15m low 7,761.75, close 8,495.83; volume 29,759 vs 72,208); 2019-09-09 1d open 10,316.62 vs 15m 10,391.63 (listing-day fill bars). 2019-09-08 partial day |
| mark 1d vs mark 15m | **12 distinct days** (27 column mismatches: 12 open, 6 high, 8 low, 1 close): 2020-01-03, 02-19, 02-25, 07-17, 07-27, 08-28, 09-16, 12-01, 12-02, 12-17, 2021-02-22, 02-24. The 1d mark bar is the faulty side: on those days the 15m aggregate matches the previous close; e.g. 2020-12-17 1d low 22,354 vs 15m low 21,242. Identical in Vision and REST, so it is in Binance's data, not the download. Mark high/low for stops must come from 15m, never 1d |
| daily open vs previous close | 2019: 388/539 days differ, median 0.003 %; only 2019-09-25 (−1.76 %, after the bad 09-24 bar) and 2019-09-09 (−0.72 %) exceed 0.1 %. E1b: |open/prev close − 1| ≤ 5.0e−4; E2 ≤ 5.7e−4; E3 ≤ 1.1e−5; E1a (2019): max 1.8 % (the 2019-09-24 defect) |
| funding semantics | Vision `last_funding_rate` = REST `fundingRate` (the settled historical rate) on all 1,275 common events. This is actual funding, not an estimate. Interval 8 h throughout 2019-09 → 2021-02 (`funding_interval_hours` = 8) |

Only one provider (Binance) exists for this perpetual's own history. The archive and the REST API are two channels of
the same provider, not independent sources. A cross-venue check (Bybit / OKX) was done for 2026 only (review C.5)
and does not cover 2019–2020.

## 4. Status per dataset

| dataset | period | status | why |
|---|---|---|---|
| BTCUSDT last-price klines 1d + 15m | 2020-01-01 → 2020-12-31 | **VERIFIED** (single provider) | official checksum; archive = REST exactly; 1d = Σ15m exactly; no gaps; continuous with the existing 2021+ data |
| BTCUSDT funding rate | 2020-01-01 → 2020-12-31 | **VERIFIED** (single provider) | archive = REST exactly; 3 events every day; 8 h interval; matches existing data on 2021-01..02 |
| BTCUSDT last-price klines 1d + 15m | 2019-09-08 → 2019-12-31 | **PARTIALLY_VERIFIED** | REST only (no archive file, no checksum); 15m complete; 2 defective 1d bars and listing-day fill bars, flagged |
| BTCUSDT funding rate | 2019-09-10 → 2019-12-31 | **PARTIALLY_VERIFIED** | REST only; regular 8 h events after the first day (2019-09-10 has 2 events); no second channel |
| funding before 2019-09-10 08:00 | 2019-09-08 → 09-10 | **NOT_AVAILABLE** | no funding existed yet |
| mark-price klines 15m | 2020-01 → 2020-12 | **PARTIALLY_VERIFIED** | archive = REST exactly; 1 bar missing in both (2020-01-19 13:15); not needed for H1-R (cap 1×, no stop, no liquidation path) |
| mark-price klines 1d | 2020-01 → 2020-12 | **PARTIALLY_VERIFIED** (known defective) | wrong open/high/low on 12 days in both channels; use 15m-derived values if ever needed |
| mark-price klines | 2019-12-23 → 2019-12-31 | **AVAILABLE_BUT_NOT_VALIDATED** | REST only |
| mark-price klines | before 2019-12-23 | **NOT_AVAILABLE** | neither archive nor REST |
| funding `markPrice` field | all before 2021 | **NOT_AVAILABLE** | empty in REST; not in the archive files |

## 5. E1–E4 eligibility matrix

| | E1a 2019-09-10 → 2019-12-31 | **E1b 2020-01-01 → 2020-12-31** | E2 2021-01-01 → 2025-12-02 | E3 2025-12-03 → 2026-12-02 | E4 from 2026-12-03 |
|---|---|---|---|---|---|
| prior exposure of the data | never used | never used by the project (general knowledge of 2020, e.g. the March crash, cannot be removed) | article 9 vol-target arm seen; all 2021+ research | opened holdout 2026-12-07 (other rules); vol forecasts seen in article 15 | none yet |
| valid prices | PARTIAL (2 defective 1d bars) | **yes** (VERIFIED) | yes (Module 1 + review) | yes | 1 day in the project data so far |
| valid funding | PARTIAL (REST only) | **yes** (VERIFIED) | yes | yes | — |
| execution assumption (trade at the open ≈ previous close) | broken on 2019-09-24/25 | yes (≤ 5e−4) | yes | yes | latency 1–8 s measured, weekday only (C.2b) |
| volatility inputs (EWMA94 needs 30 returns to seed) | after 2019-10-10 | yes, if the EWMA is seeded on 2019-10 → 12 returns (see §6) | yes | yes | yes |
| monthly obs / weekly obs | 3 / 16 | **12 / 52** | 59 / 256 | 12 / 52 | 0 |
| days with 96 × 15m bars (for realized vol) | 113 / 113 | 366 / 366 | 1,797 / 1,797 | 365 / 365 | — |
| role | EWMA warm-up only | **the only genuinely unseen evaluation set** | descriptive only | contaminated, labelled | forward paper; nothing collected yet |

Proposed E1 definition (for the article 16 design, not yet declared):
- **Evaluate 2020-01-01 → 2020-12-31.**
- Seed the EWMA on REST returns 2019-10-01 → 2019-12-31. That window avoids the listing days and the 2019-09-24 bar.
- A remaining error in the seed decays as 0.94^92 ≈ 0.3 % by 2020-01-01.

## 6. Statistical design check

1. **Units verified in code.** `ewma_variance` (`lab/signals/volatility.py:29-37`) returns the *daily* variance of
   daily log returns. The weight is therefore w = min(0.40/√365 / √σ̂²_{t+1|t}, 1), the same convention as
   `momentum.target_weights` (forecast for day t+1 read at row t via `shift(-1)`). Without the √365, w ≡ 1.
2. **The fixed exposure 0.79 does not affect the primary metric.** For a constant weight, log RV = log w0 + log RV_BTC,
   so the dispersion SD(log RV) is the same for w0 = 0.79 and for 1×. The primary ratio is in effect
   SD(log RV_managed) / SD(log RV_BTC). The value 0.79 only matters for secondary measures (drawdown, losses). It was
   computed from σ̂ over 2021-02 → 2026-12 (no returns, no 2020 data), so it carries no information about E1.
3. **The metric is near-mechanical.** If σ̂ forecasts volatility at all (shown at the daily horizon in articles 8 and
   15), scaling by 1/σ̂ compresses realized volatility. With a 1× cap the compression is one-sided: only
   high-volatility months are scaled down. A "pass" confirms risk control, not profit.
4. **Sample is too short for the monthly unit.**
   - E1b has 12 monthly values. A block bootstrap with 1-, 2- or 3-month blocks resamples only 12, 6 or 4 blocks, so
     its intervals are not reliable.
   - The relative standard error of an SD from 12 values is ≈ 1/√(2·11) ≈ 21 %. Pairing helps, because managed and
     unmanaged RV are strongly correlated, but 12 points remain too few.
   - The weekly unit gives 52 values in E1b (blocks of 2, 4 and 8 weeks → 26, 13 and 6 blocks): usable for 2 and 4,
     weak for 8.
   - Weekly realized volatility can be computed from the verified 15m bars (w is constant within a day).
   - **Owner decision needed before article 16 is declared:** weekly as primary with monthly as secondary
     (recommended), or monthly as written. Changing this after any result is seen would be data snooping.
5. **Alpha:** report it, labelled UNDERPOWERED (expected t ≈ 0.35 on E1b; review §2.3).
6. **No pooling:** E1–E4 are reported side by side, never merged. Other perps, if ever added, are robustness checks.
7. **Forward data needed (E4):** about 12 months for a weekly-unit result of E1b's size, or about 36 months for a
   monthly unit with ≥ 10 blocks of 3 months. No collection job exists yet. E4 needs a daily download + paper log
   (no orders) to be set up.

## 7. Readiness verdict

- **Data for E1b (2020): ready** (VERIFIED prices and funding).
- **E1a (2019): warm-up only.**
- Mark price: not needed for H1-R; NOT validated.

**Article 16 can be declared without leakage** on E1b, provided that, before any H1-R number is computed:
- (a) the owner fixes the volatility unit (§6.4);
- (b) the design freezes λ 0.94, the seed window, σ* = 0.40/√365, the 1× cap, the open execution, the funding
  convention of `h1r_funding_audit.md`, fees 0.05 % + slippage 0.01 %, and w0 = 0.79;
- (c) the evaluation sets are labelled as in §5.

Missing evidence that cannot be produced now:
- a second, independent provider for 2019–2020 perp history;
- forward (E4) observations.

## 8. Independent review (subagent, read-only, own parsers, no network)

| item | verdict |
|---|---|
| manifest: 143 entries, SHA256 and sizes match all files on disk, none missing or extra | CONFIRMED |
| Vision coverage, grid (close_time = open + interval − 1 ms), UTC ms epoch, 00:00 UTC day boundary | CONFIRMED |
| Vision = REST on all 11 kline columns including trade count; funding to the ms; Vision 2021-01..02 = existing processed data | CONFIRMED |
| 2019-09-24 bar defective (not even a clean prefix of the day: volume to 19:00 is already 35,931, low 8,527.41) | CONFIRMED, stronger than stated |
| 2019-09-08 placeholder 10,000 bars; 2019-09-09 2.75 h without trades | NEW, added to §3 |
| funding = settled history (`rateType` Regular), first event 2019-09-10 08:00, `markPrice` empty | CONFIRMED |
| "27 mark mismatches" are columns, not days (12 days); the 1d mark bar is the faulty side | NEW, corrected in §3/§4 |
| `validate.py` labels: REST funding `missing_value: 1613` refers to the empty `mark_price`, not the rate; zero-volume fill bars counted but not raised as an issue | NOTED (this report states both correctly) |
| official `.CHECKSUM` files not stored | FIXED: stored, 70/70 match |

Disagreement resolved: the reviewer rated mark 15m VERIFIED; this report keeps PARTIALLY_VERIFIED because of the
missing bar (a completeness defect), and because mark price is not used by H1-R either way.
