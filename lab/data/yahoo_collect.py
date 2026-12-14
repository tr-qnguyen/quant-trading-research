"""Forward collector for Yahoo intraday CME equity-index futures bars (manual runs only, no scheduler).

Yahoo serves only a short intraday window (1h: about 730 days, 15m/5m: 60 days, 1m: 8 days per request inside the
last 30 days), and expired single contracts return HTTP 404. Pulling regularly and stacking the pulls is the only free
way to keep a longer intraday history of NQ/ES/MNQ/MES, including single contracts for an own roll later.

Raw: every response is saved unchanged under data/raw/yahoo_collect/<YYYYMMDD>/ (never overwritten; the pull refuses
to start if any target exists) with a manifest row: fetch start/end UTC, url, HTTP status, bytes, sha256.
Processed: data/processed/yahoo_collect/<symbol>_<interval>.parquet, append-only. A bar enters only once it was closed
at the fetch start time; its first-seen OHLC is kept forever. A later pull with different OHLC for the same bar is
written to revisions.csv and never applied.

Manual use (suggested cadence: weekly, e.g. every Saturday after the CME weekly close; 1m needs at least one pull every
8 days to leave no hole, 5m/15m every few weeks, 1h every few months is enough):
    .venv/Scripts/python.exe -m lab.data.yahoo_collect --pull --dry-run
    .venv/Scripts/python.exe -m lab.data.yahoo_collect --pull
    .venv/Scripts/python.exe -m lab.data.yahoo_collect --merge
"""
import argparse
import csv
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

from lab.data.cme_calendar import LAST_TRADE

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "yahoo_collect"
PROCESSED = ROOT / "data" / "processed" / "yahoo_collect"
CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?"
CONTINUOUS = ["NQ=F", "ES=F", "MNQ=F", "MES=F"]
ROOTS = ["NQ", "ES", "MNQ", "MES"]
INTERVAL_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600}
# Yahoo CME data lag about 10 min (lab/live/presession.py); a bar stored before it is final would be frozen forever
CLOSED_MARGIN = pd.Timedelta(minutes=30)
OHLC = ["open", "high", "low", "close"]
MANIFEST_FIELDS = ["fetch_start_utc", "fetch_end_utc", "symbol", "interval", "url", "file", "http_status", "bytes",
                   "sha256"]


def contracts(now):
    """Front and next quarterly contract of each root as Yahoo symbols (e.g. NQZ26.CME).

    A contract is front until 09:30 New York on its CME last trading day (trading terminates then)."""
    alive = [code for code, day in sorted(LAST_TRADE.items(), key=lambda kv: kv[1])
             if pd.Timestamp(day).tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=30) > now]
    if len(alive) < 2:
        raise ValueError("cme_calendar.LAST_TRADE has fewer than two live contracts: extend it")
    return [f"{root}{code}.CME" for root in ROOTS for code in alive[:2]]


def plan(now):
    """Every request of one pull: dicts with symbol, interval, url, file, and period1/period2 for 1m windows."""
    rows = []
    now_s = int(pd.Timestamp(now).timestamp())
    for symbol in CONTINUOUS + contracts(now):
        for interval, rng in (("1h", "730d"), ("15m", "60d"), ("5m", "60d")):
            rows.append({"symbol": symbol, "interval": interval, "file": f"{symbol}_{interval}_{rng}.json",
                         "query": {"interval": interval, "range": rng}})
        # 1m: Yahoo accepts at most 8 days per request and nothing older than 30 days; stay 1 day inside that limit
        edges = [now_s - d * 86400 for d in (0, 8, 16, 24, 29)]
        for end, start in zip(edges[:-1], edges[1:]):
            rows.append({"symbol": symbol, "interval": "1m", "period1": start, "period2": end,
                         "file": f"{symbol}_1m_{start}_{end}.json",
                         "query": {"interval": "1m", "period1": start, "period2": end}})
    for r in rows:
        r["url"] = CHART.format(symbol=urllib.parse.quote(r["symbol"])) + urllib.parse.urlencode(r.pop("query"))
    return rows


def http_get(url):
    """Bytes of the response; raises urllib.error.HTTPError on an HTTP error status."""
    req = urllib.request.Request(url, headers={"User-Agent": "quant-research-downloader"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def utc_now():
    return pd.Timestamp.now(tz="UTC")


def pull(raw_root=RAW, now=None, fetch=http_get, delay=1.0, plan_rows=None, dry_run=False, clock=utc_now):
    """Download every planned request once into raw_root/<YYYYMMDD>/. Return the manifest rows written."""
    now = clock() if now is None else now
    day = Path(raw_root) / now.strftime("%Y%m%d")
    rows = plan(now) if plan_rows is None else plan_rows
    existing = [r["file"] for r in rows if (day / r["file"]).exists()]
    if existing:
        raise FileExistsError(f"{len(existing)} target(s) already exist in {day} (e.g. {existing[0]}); raw files are"
                              " never overwritten")
    if dry_run:
        for r in rows:
            print(r["url"], "->", day / r["file"])
        return []
    day.mkdir(parents=True, exist_ok=True)
    manifest = day / "manifest.csv"
    new_manifest = not manifest.exists()
    written = []
    with manifest.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        if new_manifest:
            w.writeheader()
        for i, r in enumerate(rows):
            if i and delay:
                time.sleep(delay)
            start = clock()
            try:
                data, status = fetch(r["url"]), 200
            except urllib.error.HTTPError as e:
                data, status = b"", e.code
            except urllib.error.URLError as e:
                data, status = b"", f"error:{e.reason}"
            end = clock()
            if status == 200:
                with (day / r["file"]).open("xb") as out:  # "x": fail rather than overwrite
                    out.write(data)
            row = {"fetch_start_utc": start.isoformat(), "fetch_end_utc": end.isoformat(), "symbol": r["symbol"],
                   "interval": r["interval"], "url": r["url"], "file": r["file"] if status == 200 else "",
                   "http_status": status, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            w.writerow(row)
            fh.flush()
            written.append(row)
            print(status, len(data), r["file"])
    return written


def parse_intraday(raw):
    """Yahoo chart JSON -> DataFrame indexed by UTC bar open time; rows with no price at all are dropped."""
    r = raw["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    idx = pd.to_datetime(pd.Series(r.get("timestamp", []), dtype="int64"), unit="s", utc=True)
    df = pd.DataFrame({k: q.get(k, []) for k in OHLC + ["volume"]}, dtype="float64")
    df.index = pd.DatetimeIndex(idx, name="open_time")
    df = df[df[OHLC].notna().any(axis=1)]
    return df[~df.index.duplicated(keep="first")].sort_index()


def closed_only(df, interval, fetched):
    """Keep bars final at the fetch time: open_time + interval + CLOSED_MARGIN <= fetched.
    Yahoo's running bar is stamped with its last trade time, so it always fails this test."""
    return df[df.index + pd.Timedelta(seconds=INTERVAL_SECONDS[interval]) + CLOSED_MARGIN <= fetched]


def merge(store, new, fetched, source_file):
    """Append bars not yet in store; return (store, revisions). Existing bars are never changed.

    revisions: one row per bar already stored whose OHLC differs in `new` (NaN equal to NaN)."""
    new = new.assign(first_seen_utc=fetched, source_file=source_file)
    if store is None or store.empty:
        return new.copy(), pd.DataFrame()
    common = new.index.intersection(store.index)
    old, cur = store.loc[common, OHLC], new.loc[common, OHLC]
    same = (old.to_numpy() == cur.to_numpy()) | (old.isna().to_numpy() & cur.isna().to_numpy())
    changed = common[~same.all(axis=1)]
    rev = pd.concat([store.loc[changed, OHLC].add_prefix("old_"), new.loc[changed, OHLC].add_prefix("new_")], axis=1)
    rev = rev.assign(first_seen_utc=store.loc[changed, "first_seen_utc"], fetched_utc=fetched, source_file=source_file)
    out = pd.concat([store, new.loc[new.index.difference(store.index)]]).sort_index()
    return out, rev.reset_index()


def merge_all(raw_root=RAW, proc_root=PROCESSED, dry_run=False):
    """Merge every successful raw pull not merged before, oldest fetch first. Return {store name: counts}."""
    raw_root, proc_root = Path(raw_root), Path(proc_root)
    done_path = proc_root / "merged_files.csv"
    done = set(pd.read_csv(done_path)["raw_file"]) if done_path.exists() else set()
    pulls = []
    for m in sorted(raw_root.glob("*/manifest.csv")):
        rows = pd.read_csv(m, dtype={"http_status": str})
        rows = rows[(rows["http_status"] == "200") & rows["file"].notna()]
        for r in rows.itertuples():
            key = f"{m.parent.name}/{r.file}"
            if key not in done:
                pulls.append((pd.Timestamp(r.fetch_start_utc), key, r.symbol, r.interval))
    summary, stores, revisions = {}, {}, []
    for fetched, key, symbol, interval in sorted(pulls):
        name = f"{symbol}_{interval}"
        if name not in stores:
            path = proc_root / f"{name}.parquet"
            stores[name] = pd.read_parquet(path) if path.exists() else None
        bars = closed_only(parse_intraday(json.loads((raw_root / key).read_bytes())), interval, fetched)
        before = 0 if stores[name] is None else len(stores[name])
        stores[name], rev = merge(stores[name], bars, fetched, key)
        s = summary.setdefault(name, {"new_bars": 0, "revisions": 0})
        s["new_bars"] += len(stores[name]) - before
        s["revisions"] += len(rev)
        if len(rev):
            revisions.append(rev.assign(store=name))
    if dry_run or not pulls:
        return summary
    proc_root.mkdir(parents=True, exist_ok=True)
    for name, df in stores.items():
        df.to_parquet(proc_root / f"{name}.parquet")
    if revisions:
        rev_path = proc_root / "revisions.csv"
        pd.concat(revisions).to_csv(rev_path, mode="a", header=not rev_path.exists(), index=False)
    pd.DataFrame({"raw_file": [k for _, k, _, _ in sorted(pulls)], "merged_utc": pd.Timestamp.now(tz="UTC")}).to_csv(
        done_path, mode="a", header=not done_path.exists(), index=False)
    return summary


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--pull", action="store_true", help="download one pull into data/raw/yahoo_collect/<YYYYMMDD>/")
    p.add_argument("--merge", action="store_true", help="merge new raw pulls into data/processed/yahoo_collect/")
    p.add_argument("--dry-run", action="store_true", help="print what would happen, download/write nothing")
    a = p.parse_args(argv)
    if not (a.pull or a.merge):
        p.error("give --pull and/or --merge")
    if a.pull:
        rows = pull(dry_run=a.dry_run)
        if rows:
            print("status counts:", pd.Series([r["http_status"] for r in rows]).value_counts().to_dict())
    if a.merge:
        for name, s in merge_all(dry_run=a.dry_run).items():
            print(name, s)


if __name__ == "__main__":
    main()
