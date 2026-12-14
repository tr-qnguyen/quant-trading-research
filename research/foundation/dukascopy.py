"""Dukascopy index CFD hourly candles: downloader, decoder, loader, NYSE-session daily view.

What the series IS: Dukascopy's CFD quotes on the Nasdaq-100 (USATECHIDXUSD) and S&P 500 (USA500IDXUSD) cash
indices, BID or ASK side, from Dukascopy's free public datafeed. It is a PROXY of the cash index, never NQ/ES futures:
no CME volume (volume is Dukascopy tick volume), no futures roll, no futures basis. Keep it a separate, labelled series.

File format (verified 2026-12-09 by decoding files fetched that day; see research notes in the audit):
- <SYMBOL>/<YYYY>/<MM0>/<SIDE>_candles_hour_1.bi5, MM0 = zero-based month, one file per month.
- LZMA ("alone" format) compressed; 24-byte big-endian records `>5if`: seconds from the month start (UTC), open,
  close, low, high as integers in units of 1/POINT, volume as float32.
- The file holds one record for EVERY hour of the month. Hours without quotes are provider fill: volume 0 and
  O=H=L=C = previous close. `load_hourly` drops exactly those (they are not observations) and counts them in attrs.
  Volume 0 alone is not fill: the 2006/2008 yearly files have volume 0 on every bar but a new price each day.
- POINT = 1000 for both symbols: 2016-06 decodes to USATECH 4517.387 / USA500 2094.707 at 2016-06-01 00:00 UTC,
  matching ^NDX / ^GSPC levels of that week.

Download etiquette: sequential requests, a delay between them, retries with backoff on 429/503. The datafeed answered
HTTP 429 to every request on 2026-12-09 from about 06:56 UTC (body points to a requester-pays S3 bucket, which needs
an AWS account: not used).
"""
import csv
import hashlib
import lzma
import os
import struct
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "dukascopy" / "reset_20261209"
FEED = "https://datafeed.dukascopy.com/datafeed"
SYMBOLS = {"USATECHIDXUSD": "Nasdaq-100 cash-index CFD", "USA500IDXUSD": "S&P 500 cash-index CFD"}
POINT = 1000
NY = "America/New_York"
RECORD = struct.Struct(">5if")
MANIFEST_FIELDS = ["fetch_start_utc", "fetch_end_utc", "symbol", "side", "month", "url", "file", "http_status",
                   "bytes", "sha256", "note"]


def month_path(symbol, side, month):
    """month: Timestamp of the month start. Dukascopy months are zero-based in the path."""
    return f"{symbol}/{month.year}/{month.month - 1:02d}/{side}_candles_hour_1.bi5"


def decode_candles(blob, month_start, point=POINT):
    """bi5 bytes -> DataFrame (open_time UTC index; open, high, low, close, volume). Empty blob = no data."""
    raw = lzma.decompress(blob) if blob else b""
    if len(raw) % RECORD.size:
        raise ValueError(f"decompressed size {len(raw)} is not a multiple of {RECORD.size}")
    rec = np.array(list(RECORD.iter_unpack(raw)), dtype="float64").reshape(-1, 6)
    idx = pd.DatetimeIndex(month_start + pd.to_timedelta(rec[:, 0], unit="s"), name="open_time")
    return pd.DataFrame({"open": rec[:, 1] / point, "high": rec[:, 4] / point, "low": rec[:, 3] / point,
                         "close": rec[:, 2] / point, "volume": rec[:, 5]}, index=idx)


def closed_at(df, fetched):
    """Bars closed at the fetch time: open_time + 1 hour <= fetched."""
    return df[df.index + pd.Timedelta(hours=1) <= fetched]


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "quant-research-downloader"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def download(symbols=tuple(SYMBOLS), sides=("BID", "ASK"), first="2006-01", last="2026-11", raw=RAW, delay=2.0,
             retries=4, fetch=http_get):
    """Fetch every monthly hourly-candle file once (existing files are skipped, never overwritten).

    A status other than 200/404 is retried with growing waits; the final status is written to the manifest, so
    "no data" (200 with an empty body, or 404) stays distinguishable from a server error (429/503)."""
    raw = Path(raw)
    raw.mkdir(parents=True, exist_ok=True)
    manifest = raw / "manifest.csv"
    lock = (raw / "download.lock").open("a+b")
    try:  # OS-held lock: released when the process dies, so a reboot never leaves a stale lock
        import msvcrt  # shortcut: Windows-only lock, add fcntl.flock if this ever runs on Linux/macOS
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        raise RuntimeError(f"another download is already running on {raw}")
    new = not manifest.exists() or manifest.stat().st_size == 0  # 0 bytes: killed before the header reached disk
    logged = set()  # files already recorded: 200 rows, and orphan rows (by URL) so a bad orphan is logged once
    if not new:
        m = pd.read_csv(manifest, dtype=str)
        logged = set(m.loc[m["http_status"] == "200", "file"])
        logged |= {u.removeprefix(FEED + "/") for u in m.loc[m["http_status"].str.startswith("orphan"), "url"]}
    with lock, manifest.open("w" if new else "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        if new:
            w.writeheader()
            fh.flush()
            os.fsync(fh.fileno())
        for symbol in symbols:
            for side in sides:
                for month in pd.date_range(first, last, freq="MS", tz="UTC"):
                    rel = month_path(symbol, side, month)
                    if (raw / rel).exists():
                        if rel not in logged:  # crash between rename and manifest row: log it only if it verifies
                            data = (raw / rel).read_bytes()
                            err = verify_blob(data, month)
                            w.writerow({"fetch_start_utc": pd.Timestamp((raw / rel).stat().st_mtime, unit="s",
                                                                        tz="UTC").isoformat(),
                                        "fetch_end_utc": "", "symbol": symbol, "side": side,
                                        "month": f"{month:%Y-%m}", "url": f"{FEED}/{rel}",
                                        "file": "" if err else rel, "http_status": f"orphan:{err}" if err else 200,
                                        "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                                        "note": "orphan file found on disk"})
                            fh.flush()
                            os.fsync(fh.fileno())
                            print(symbol, side, f"{month:%Y-%m}", f"orphan:{err}" if err else "orphan:ok")
                        continue
                    for attempt in range(retries + 1):
                        time.sleep(delay * (1 + 3 * attempt))
                        start = pd.Timestamp.now(tz="UTC")
                        try:
                            data, status = fetch(f"{FEED}/{rel}"), 200
                        except urllib.error.HTTPError as e:
                            data, status = b"", e.code
                        except OSError as e:  # URLError, socket timeouts, resets: logged and retried, never fatal
                            data, status = b"", f"error:{getattr(e, 'reason', e)}"
                        if status in (200, 404):
                            break
                    end = pd.Timestamp.now(tz="UTC")
                    if status == 200:
                        (raw / rel).parent.mkdir(parents=True, exist_ok=True)
                        part = (raw / rel).with_suffix(".part")
                        with part.open("wb") as f:
                            f.write(data)
                            f.flush()
                            os.fsync(f.fileno())  # power loss must not leave a renamed but unwritten file
                        part.rename(raw / rel)  # rename fails if the target exists; no half-written raw file
                    w.writerow({"fetch_start_utc": start.isoformat(), "fetch_end_utc": end.isoformat(),
                                "symbol": symbol, "side": side, "month": f"{month:%Y-%m}", "url": f"{FEED}/{rel}",
                                "file": rel if status == 200 else "", "http_status": status, "bytes": len(data),
                                "sha256": hashlib.sha256(data).hexdigest(), "note": f"attempts={attempt + 1}"})
                    fh.flush()
                    os.fsync(fh.fileno())
                    print(symbol, side, f"{month:%Y-%m}", status, len(data))
                    if status == 429:
                        return  # rate limited after all retries: stop instead of hammering the server


def verify_blob(blob, month):
    """None if the monthly file is complete (one record per hour of the month), else the reason.

    Only valid for finished months: the file of the running month holds only the hours up to the fetch."""
    try:
        n = len(decode_candles(blob, month)) if blob else 0
    except (lzma.LZMAError, ValueError) as e:
        return f"undecodable:{e}"
    hours = int((month + pd.offsets.MonthBegin(1) - month) / pd.Timedelta(hours=1))
    return None if n == hours else f"records={n}/hours={hours}"


def inventory(raw, symbol):
    """One row per downloaded (side, month): status ok / missing_file / sha_mismatch / incomplete, plus orphans.

    Reads files only; never changes or deletes anything."""
    raw = Path(raw)
    m = pd.read_csv(raw / "manifest.csv", dtype={"http_status": str})
    m = m[(m["symbol"] == symbol) & (m["http_status"] == "200")]
    rows = []
    for r in m.itertuples():
        f = raw / r.file
        if not f.exists():
            rows.append((r.side, r.month, "missing_file"))
            continue
        b = f.read_bytes()
        err = verify_blob(b, pd.Timestamp(r.month, tz="UTC"))
        status = ("sha_mismatch" if hashlib.sha256(b).hexdigest() != r.sha256
                  else "empty" if not b else f"incomplete:{err}" if err else "ok")
        rows.append((r.side, r.month, status))
    logged = set(m["file"])
    for f in sorted((raw / symbol).rglob("*.bi5")):
        rel = f.relative_to(raw).as_posix()
        if rel not in logged:
            rows.append((rel.split("/")[-1].split("_")[0], rel, "orphan"))
    return pd.DataFrame(rows, columns=["side", "month", "status"])

def load_hourly(symbol, side="BID", raw=RAW):
    """All downloaded months of one symbol/side, UTC hourly bars (open time), closed at fetch time, no filling.

    Provider-filled hours (volume 0, flat, unchanged close) are dropped; duplicates keep the first file's bar. Counts go to attrs."""
    m = pd.read_csv(Path(raw) / "manifest.csv", dtype={"http_status": str})
    m = m[(m["symbol"] == symbol) & (m["side"] == side) & (m["http_status"] == "200") & (m["bytes"] > 0)]
    parts = []
    for r in m.itertuples():
        bars = decode_candles((Path(raw) / r.file).read_bytes(), pd.Timestamp(r.month, tz="UTC"))
        parts.append(closed_at(bars, pd.Timestamp(r.fetch_start_utc)))
    cols = ["open", "high", "low", "close", "volume"]
    df = pd.concat(parts).sort_index(kind="stable") if parts else pd.DataFrame(columns=cols, dtype="float64")
    dup = df.index.duplicated(keep="first")
    df = df[~dup]
    flat = (df["open"] == df["high"]) & (df["high"] == df["low"]) & (df["low"] == df["close"])
    filled = ((df["volume"] == 0) & flat & (df["close"] == df["close"].shift())).to_numpy()
    out = df[~filled]
    out.attrs.update(symbol=symbol, side=side, provider_filled_hours_dropped=int(filled.sum()),
                     duplicate_bars_dropped=int(dup.sum()), files=len(parts))
    return out


def daily_from_hourly(h):
    """NYSE cash-session daily bars from hourly bars, indexed by close_time = 16:00 New York (DST-aware) in UTC.

    Uses bars opening 09:00..15:00 New York (the 09:00 bar includes 30 minutes before the 09:30 open: the hourly grid
    cannot split it). close = close of the 15:00 bar; a day without that bar has no row (never filled)."""
    local = h.index.tz_convert(NY)
    sel = (local.hour >= 9) & (local.hour <= 15)
    s = h[sel]
    day = pd.Index(s.index.tz_convert(NY).date, name="date")
    g = s.groupby(day)
    last_hour = s.index.tz_convert(NY).hour == 15
    close = pd.Series(s["close"].to_numpy()[last_hour], index=day[last_hour])
    d = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": close, "n_bars": g.size()}).dropna(subset=["close"])
    d.index = pd.DatetimeIndex([pd.Timestamp(x).tz_localize(NY) + pd.Timedelta(hours=16) for x in d.index]
                               ).tz_convert("UTC").rename("close_time")
    return d
