# GOLD data recovery: Dukascopy XAUUSD (2026-12-09)

**Status: PARTIAL. The history exists and decodes correctly, but the download is incomplete, so the research
requirements are NOT yet met.** GOLD is research-only.

- **Code:** `research/gold/xauusd_audit.py`, which reuses the Dukascopy decoder in `research/foundation/dukascopy.py`.
- **Output:** `research/gold/output/xauusd_audit.json`.
- **Raw data:** `data/raw/dukascopy/xauusd_20261209/`, with `manifest.csv` logging every request and its HTTP status.

## Instrument

- **What it is:** Dukascopy XAUUSD is an OTC spot-gold quote in USD, with BID and ASK sides, as free public
  datafeed hourly candles.
- **What it is not:** it is **not** XAUUSDT, which is a Binance USDT perpetual with funding.
- **Rule:** the two series are kept separate and are never concatenated.

## Findings

| item | result |
|---|---|
| available history | 2003 files hold only a placeholder quote (1.25 USD; 1 bar dropped and counted). **Real data starts 2004-01.** Levels match known gold prices: 2004-01 396–428, 2008-01 833–934, 2012-01 1 564–1 745, 2024-06 ≈ 2 327 |
| timeframes | hourly candles work. Daily-candle requests returned HTTP 503 on 2026-12-09; whether daily files exist is unverified |
| timezone and session | timestamps are UTC (the file offset is seconds from the month start, UTC). The week opens at 22:00 or 23:00 UTC, which follows New York DST (64 / 53 weeks), and at 00:00 for 22 New-Year weeks. Weekend hours are provider-filled flat bars: 8 549 were dropped and counted, never used |
| integrity | 0 bars with high < low; 0 closes outside [low, high]; no negative spreads |
| bid/ask spread | 11 150 common hours: median 0.46 USD (2.2 bp), p99 1.89 USD |
| large moves | 18 hourly returns above 5 %, the largest 0.43 log. These are measured across **non-adjacent sampled months**, so they are artefacts of the sampling, not proven data errors; recheck once the history is contiguous |
| vs XAUUSDT (UTC day) | 209 common days from 2026-01-02: daily return correlation 0.9989, return-difference std 0.10 %/day, median XAUUSDT premium +0.087 % |
| download | 30 BID and 27 ASK monthly files so far: January of each year 2004–2026 plus most of 2025-12 → 2026-11. The datafeed answers slowly (13–60 s per file) with frequent 503s and timeouts. Failed months are logged and retried on the next run |

## Research requirements (judged on the unbroken run of BID months ending at the cutoff month 2025-11)

| requirement | met? |
|---|---|
| volatility, N ≥ 500 scored days before the cutoff | **NO** (the contiguous run is not downloaded yet) |
| GJR first fit, 750 days | NO |
| momentum, ≥ 5 years | NO |

The sampled months show that ≈ 22 years (2004-01 → 2025-11) exist. When all 263 BID months download without gaps,
all three requirements would be met, for XAUUSD only.

## Fix made

`dukascopy.download` crashed on a plain socket `TimeoutError`, because it only caught `URLError`. It now logs any
`OSError` and retries, and a new test covers this.

## Resume

The download is idempotent, and existing files are skipped:

```
.venv\Scripts\python.exe -c "from research.foundation import dukascopy as d; d.download(symbols=('XAUUSD',), sides=('BID',), first='2004-01', last='2026-11', raw=d.ROOT/'data/raw/dukascopy/xauusd_20261209', delay=1.0)"
.venv\Scripts\python.exe -m research.gold.xauusd_audit
```


## Recovery after the shutdown, 2026-12-10

- **Machine state:** it rebooted at 2026-12-10 00:10 local time. No downloader process was running, and no old PID
  was assumed.
- **Verified state before resuming:**
  - `dukascopy.inventory`: all 73 files are `ok`. Each sha256 matches the manifest and each file holds one record
    per hour of its month.
  - There were 0 orphan files and 0 `.part` files.
  - Months: BID 43 real months (2004-01 → 2026-11, sampled) and ASK 27 months.
- **Resume safety fixed before the restart** (`research/foundation/dukascopy.py`, with 5 new tests in
  `tests/test_foundation_dukascopy.py`):
  - The data is fsynced before the `.part` rename, and the manifest is fsynced after every row.
  - A file that is on disk but has no manifest row is logged only if it verifies, as `orphan:<reason>` otherwise.
    It is never overwritten.
  - An OS-held lock file, `download.lock`, refuses a second downloader on the same folder. It is released
    automatically when the process dies, so a reboot never leaves a stale lock.
- **Restarted 2026-12-10:** one process runs BID 2004-01 → 2026-11, then ASK, logging to
  `research/gold/output/download_20261210.log`. In the first 25 minutes it made about 1 attempt every 2–3 minutes,
  and 8 of 12 attempts succeeded (the rest were 503 errors and timeouts). At that rate the full history needs about
  a day, plus a second pass for the failed months.

### Check and resume (safe to repeat; it skips verified files, and a second copy is refused by the lock)

```
.venv\Scripts\python.exe -c "from research.foundation import dukascopy as d; print(d.inventory(d.ROOT/'data/raw/dukascopy/xauusd_20261209','XAUUSD').status.value_counts())"
.venv\Scripts\python.exe -u -c "from research.foundation import dukascopy as d; r=d.ROOT/'data/raw/dukascopy/xauusd_20261209'; d.download(symbols=('XAUUSD',), sides=('BID',), first='2004-01', last='2026-11', raw=r, delay=1.0); d.download(symbols=('XAUUSD',), sides=('ASK',), first='2004-01', last='2026-11', raw=r, delay=1.0)" >> research\gold\output\download_20261210.log 2>&1
.venv\Scripts\python.exe -m research.gold.xauusd_audit
```

Any inventory status other than `ok` (`sha_mismatch`, `incomplete:*`, `missing_file`, `orphan`) needs a decision
before that month is used. Do not delete or overwrite the file without one.

Next step after the download: the data gate and the DRAFT trial design in `XAUUSD_TRIAL_DESIGN.md`.
