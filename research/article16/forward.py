"""E4 forward collection for article 16 / H1-R: BTCUSDT USD-M, one record per complete UTC day, paper ledger.
NO ORDERS: only public market-data endpoints, no API key, no account access.

Each run (idempotent, safe to repeat or to resume after a restart):
1. For every UTC day from START (or the day after the last COMPLETE record) up to yesterday (UTC), at most
   MAX_DAYS per run: GET 1d kline, 96 × 15m klines and the funding events of that day. Every response is appended
   verbatim to responses.jsonl with its SHA256, HTTP status and error.
2. A day is COMPLETE only if: the 1d bar exists, 96 contiguous 15m bars exist, the 1d OHLC equals the 15m aggregate,
   and a full funding schedule with finite rates: the interval h is read from the day's own events (not
   hard-coded), must be one of FUNDING_INTERVALS_H, the first event at 00:00 and all 24/h events each ≤ 1 s after
   its hour. A missing event or an interval change inside the day makes the day INCOMPLETE. Otherwise an INCOMPLETE record states why (nothing is filled); the day is retried on the next run.
3. The last REVISION_DAYS COMPLETE days are fetched again; any difference is appended as a `revision` record (the
   original record is kept and remains the one used).
4. The paper ledger (derived, rewritten each run, SIMULATED) applies the preregistered rule (research/article16/
   h1r.py) and the fixed 0.79 benchmark with lab.backtest.daily.run_daily (fees, slippage, funding at the position
   held at fundingTime). It stops at the first day that is not COMPLETE.
Raw files: data/raw/live/h1r_forward/{responses,days}.jsonl (append-only). Ledger:
research/article16/output/forward_paper.csv. Run: python -m research.article16.forward
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest import daily
from research.article16 import h1r

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "live" / "h1r_forward"
LEDGER = ROOT / "research" / "article16" / "output" / "forward_paper.csv"
FAPI = "https://fapi.binance.com"
SYMBOL = "BTCUSDT"
START = pd.Timestamp("2026-12-03", tz="UTC")
MAX_DAYS = 60
REVISION_DAYS = 3
LOCK_STALE_S = 2 * 3600
FUNDING_INTERVALS_H = (1, 2, 4, 8)          # intervals Binance uses; the day's own events decide which one applies


def http_fetch(path, params):
    """(status, body bytes, error). Public endpoint, no key."""
    url = f"{FAPI}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read(), None
    except urllib.error.HTTPError as e:
        return e.code, e.read() if hasattr(e, "read") else b"", repr(e)[:200]
    except Exception as e:                                                  # network down, timeout
        return None, b"", repr(e)[:200]


def _append(path, rec):
    path.parent.mkdir(parents=True, exist_ok=True)
    lead = ""
    if path.exists() and path.stat().st_size:
        with path.open("rb") as f:
            f.seek(-1, os.SEEK_END)
            lead = "" if f.read(1) == b"\n" else "\n"                         # close a line cut by a crash
    with path.open("a", encoding="utf-8") as f:
        f.write(lead + json.dumps(rec, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path):
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:                                    # a line cut by a crash: ignored, kept
                continue
    return out


def _ms(t):
    return int(pd.Timestamp(t).timestamp() * 1000)


def get(fetch, raw, path, params):
    status, body, err = fetch(path, params)
    rec = {"kind": "response", "utc": datetime.now(timezone.utc).isoformat(), "endpoint": path, "params": params,
           "status": status, "error": err, "sha256": hashlib.sha256(body).hexdigest(),
           "body": body.decode("utf-8", "replace")}
    _append(raw / "responses.jsonl", rec)
    if status != 200:
        raise ConnectionError(f"{path} {params}: HTTP {status} {err}")
    return json.loads(body), rec["sha256"]


def fetch_day(fetch, raw, day):
    """Raw inputs of one UTC day (raises ConnectionError on any failed request)."""
    s, e = _ms(day), _ms(day + pd.Timedelta("1D")) - 1
    d1, h1 = get(fetch, raw, "/fapi/v1/klines", {"symbol": SYMBOL, "interval": "1d", "startTime": s, "endTime": e,
                                                  "limit": 2})
    m15, h2 = get(fetch, raw, "/fapi/v1/klines", {"symbol": SYMBOL, "interval": "15m", "startTime": s, "endTime": e,
                                                   "limit": 100})
    fr, h3 = get(fetch, raw, "/fapi/v1/fundingRate", {"symbol": SYMBOL, "startTime": s, "endTime": e, "limit": 100})
    return d1, m15, fr, [h1, h2, h3]


def funding_interval_h(d0, times):
    """The day's funding interval in hours if its events form one full schedule from 00:00, else None."""
    if len(times) < 2:
        return None
    h = round((times[1] - times[0]) / 3_600_000)
    if h not in FUNDING_INTERVALS_H or len(times) != 24 // h:
        return None
    ok = all(0 <= t - (d0 + i * h * 3_600_000) <= 1000 for i, t in enumerate(times))
    return h if ok else None


def day_record(day, d1, m15, fr, shas):
    """Pure: validate one day's raw inputs -> COMPLETE or INCOMPLETE record (nothing filled)."""
    reasons = []
    d0 = _ms(day)
    bars = [k for k in d1 if int(k[0]) == d0]
    if len(bars) != 1:
        reasons.append(f"1d bar count {len(bars)}")
    opens = [int(k[0]) for k in m15]
    if opens != [d0 + i * 900_000 for i in range(96)]:
        reasons.append(f"15m bars {len(m15)} not the 96 contiguous bars of the day")
    events = [(int(x["fundingTime"]), x["fundingRate"]) for x in fr]
    rates = [float(r) for _, r in events]
    interval = funding_interval_h(d0, [t for t, _ in events])
    if interval is None:
        reasons.append(f"funding events {[pd.Timestamp(t, unit='ms', tz='UTC').isoformat() for t, _ in events]}")
    if not all(np.isfinite(rates)):
        reasons.append("non-finite funding rate")
    rec = {"kind": "day", "day": day.date().isoformat(), "recorded_utc": datetime.now(timezone.utc).isoformat(),
           "response_sha256": shas, "funding": [[t, r] for t, r in events], "funding_interval_h": interval}
    if not reasons:
        k = bars[0]
        o, h, l, c = (float(k[i]) for i in (1, 2, 3, 4))
        agg = (float(m15[0][1]), max(float(x[2]) for x in m15), min(float(x[3]) for x in m15), float(m15[-1][4]))
        if not np.allclose((o, h, l, c), agg, rtol=0, atol=1e-9):
            reasons.append(f"1d OHLC {(o, h, l, c)} != 15m aggregate {agg}")
        rec.update(open=o, high=h, low=l, close=c, volume=float(k[5]), m15_close=[float(x[4]) for x in m15])
    rec["status"] = "INCOMPLETE" if reasons else "COMPLETE"
    rec["reasons"] = reasons
    return rec


def complete_days(raw):
    days = {}
    for r in read_jsonl(raw / "days.jsonl"):
        if r.get("kind") == "day" and r["status"] == "COMPLETE" and r["day"] not in days:
            days[r["day"]] = r                                              # first COMPLETE record wins
    return days


class Lock:
    def __init__(self, raw):
        self.path = raw / "run.lock"

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and time.time() - self.path.stat().st_mtime > LOCK_STALE_S:
            self.path.unlink()                                              # left by a crashed run
        fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)      # raises if another run holds it
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return self

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)


def collect(fetch=http_fetch, raw=RAW, now=None):
    """Steps 1-3. Returns a summary dict. Stops at the first failed request (resume on the next run)."""
    now = pd.Timestamp(now or datetime.now(timezone.utc))
    yesterday = now.floor("D") - pd.Timedelta("1D")
    summary = {"added": [], "incomplete": [], "revisions": [], "error": None}
    with Lock(raw):
        done = complete_days(raw)
        todo = [d for d in pd.date_range(START, yesterday, freq="D") if d.date().isoformat() not in done][:MAX_DAYS]
        try:
            for day in todo:
                rec = day_record(day, *fetch_day(fetch, raw, day))
                _append(raw / "days.jsonl", rec)
                (summary["added"] if rec["status"] == "COMPLETE" else summary["incomplete"]).append(rec["day"])
            for key in sorted(done)[-REVISION_DAYS:]:
                new = day_record(pd.Timestamp(key, tz="UTC"), *fetch_day(fetch, raw, pd.Timestamp(key, tz="UTC")))
                old = done[key]
                fields = [f for f in ("open", "high", "low", "close", "volume", "m15_close", "funding", "status")
                          if new.get(f) != old.get(f)]
                if fields:
                    _append(raw / "days.jsonl", {"kind": "revision", "day": key, "fields": fields,
                                                 "recorded_utc": new["recorded_utc"], "new": new})
                    summary["revisions"].append(key)
        except ConnectionError as e:
            summary["error"] = str(e)
    return summary


def history_close():
    """Daily closes for the EWMA: pre-2021 normalised file, then the project's processed file up to the day before
    START (holdout rows included on purpose: E3 is only a seed here), then E4 COMPLETE days."""
    pre = pd.read_parquet(ROOT / "data" / "processed" / "h1r_pre2021" / "BTCUSDT_last_1d.parquet").close
    mid = pd.read_parquet(ROOT / "data" / "processed" / "BTCUSDT_last_1d.parquet").close
    pre = pre[pre.index >= pd.Timestamp("2019-09-30", tz="UTC")]
    mid = mid[(mid.index >= pd.Timestamp("2021-01-01", tz="UTC")) & (mid.index < START)]
    return pd.concat([pre, mid])


def paper_ledger(days, hist_close):
    """Pure: SIMULATED paper results for consecutive COMPLETE E4 days from START. Returns (ledger, halted_at)."""
    rows, d = [], START
    while d.date().isoformat() in days:
        rows.append(days[d.date().isoformat()])
        d += pd.Timedelta("1D")
    halted = None if not days or d > max(pd.Timestamp(k, tz="UTC") for k in days) else d.date().isoformat()
    if not rows:
        return pd.DataFrame(), halted or START.date().isoformat()
    idx = pd.DatetimeIndex([pd.Timestamp(r["day"], tz="UTC") for r in rows])
    bars = pd.DataFrame({k: [r[k] for r in rows] for k in ("open", "high", "low", "close")}, index=idx)
    ft = [(pd.Timestamp(t, unit="ms", tz="UTC"), float(x)) for r in rows for t, x in r["funding"]]
    funding = pd.DataFrame({"rate": [x for _, x in ft]}, index=pd.DatetimeIndex([t for t, _ in ft]))
    close = pd.concat([hist_close, bars.close])
    w_hold = h1r.weights(close)                                             # index = holding day
    decided = w_hold.shift(-1)                                              # run_daily wants the decision day
    out = {}
    for name, w in (("h1r", decided), ("benchmark_0.79", pd.Series(h1r.PARAMS["benchmark_weight"], index=close.index))):
        res = daily.run_daily(pd.concat([pd.DataFrame({"open": close, "high": close, "low": close, "close": close})
                                         .loc[close.index < START], bars]), w, funding, START)
        out[name] = res
    led = pd.concat(out, axis=1)
    led.columns = [f"{a}:{b}" for a, b in led.columns]
    led.insert(0, "label", "SIMULATED PAPER - NOT A TRADE")
    return led, halted


def main():
    s = collect()
    days = complete_days(RAW)
    led, halted = paper_ledger(days, history_close())
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    if len(led):
        led.to_csv(LEDGER)
    print(json.dumps({**s, "complete days": len(days), "paper days": len(led), "paper halted at": halted}))
    if s["error"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
