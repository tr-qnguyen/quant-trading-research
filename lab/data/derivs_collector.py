"""Forward collector for Binance USD-M public derivatives data: open interest, funding, liquidation snapshots.

Why: Binance keeps only ~30 days of 5m open-interest history and serves liquidations only live, so anything not
collected now is lost for good. Public endpoints only, no API key.

Storage: one SQLite file, data/raw/binance_derivs/derivs.sqlite (WAL). Data tables are append-only: rows are only
ever inserted with INSERT OR IGNORE on a natural key, never updated or deleted, so re-running, overlapping windows and
restarts cannot duplicate or change a record. Every row keeps the verbatim JSON it came from. Times are epoch
milliseconds (UTC by definition); the report prints them as UTC.
  oi_5m            (symbol, ts_ms) <- /futures/data/openInterestHist, period 5m (only the last 30 days exist)
  funding          (symbol, funding_time_ms) <- /fapi/v1/fundingRate
  funding_info     (snapshot_day, symbol) <- /fapi/v1/fundingInfo, one snapshot per UTC day. It lists ONLY symbols
                   with adjusted cap/floor/interval; a symbol absent from a snapshot was on the exchange default.
  liquidations     UNIQUE(raw) <- wss !forceOrder@arr, every symbol the stream sends
  sync_log, ws_sessions: collection health (start/end, status, rows, errors; connect/last-alive/disconnect).

LIQUIDATION FEED IS INCOMPLETE BY DESIGN: Binance pushes at most ONE liquidation order per symbol per 1000 ms, the
latest one, and drops the others. The table is a lower bound on liquidation activity, never the total liquidation
count or volume. On top of that, nothing is received while this computer sleeps, is off or offline (ws_sessions shows
those holes; events inside them are unrecoverable).

Run (normally started by Windows Task Scheduler, see lab/live/install_derivs_tasks.ps1):
    python -m lab.data.derivs_collector sync      # REST: OI 30-day bootstrap/catch-up, funding, fundingInfo
    python -m lab.data.derivs_collector ws        # liquidation stream, runs until stopped
    python -m lab.data.derivs_collector report    # health report -> research/data_quality/binance_derivs_health.md
"""
import argparse
import json
import logging
import signal
import socket
import sqlite3
import sys
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from lab.data.l2_recorder import OP_CLOSE, OP_PING, OP_PONG, OP_TEXT, encode_frame, read_frame, single_instance

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "raw" / "binance_derivs" / "derivs.sqlite"
REPORT = ROOT / "research" / "data_quality" / "binance_derivs_health.md"
FAPI = "https://fapi.binance.com"
WS_HOST = "fstream.binance.com"
# Binance moved market streams to /market/ws in 2026: the legacy /ws path still completes the handshake but sends
# no events (checked 2026-12-15)
WS_PATH = "/market/ws/!forceOrder@arr"
CONFIG = {
    "symbols": ["BTCUSDT", "XAUUSDT", "QQQUSDT"],   # sumOpenInterest is in each asset's own unit: compare *_value
    "oi_period_ms": 300_000,
    "oi_page": 500,                       # Binance maximum per request
    "oi_history_ms": 30 * 86_400_000,     # Binance keeps only the latest 30 days
    "oi_overlap_ms": 3_600_000,
    "funding_page": 1000,
    "funding_start_ms": 1_567_296_000_000,  # 2019-09-01, before BTCUSDT perp listing
    "funding_overlap_ms": 86_400_000,
    "retries": 5,
    "pause_s": 0.3,
}
SYNC_LOCK_PORT, WS_LOCK_PORT = 47392, 47393
WS_READ_TIMEOUT_S = 600     # Binance pings every 3 min; 10 min of silence means the connection is dead
ALIVE_EVERY_MS = 60_000
SILENT_MS = 15 * 60_000     # all-market liquidations arrive every few seconds; 15 min of none = dead stream
log = logging.getLogger("derivs_collector")

SCHEMA = """
CREATE TABLE IF NOT EXISTS oi_5m (symbol TEXT, ts_ms INTEGER, sum_oi REAL, sum_oi_value REAL, raw TEXT,
    fetched_ms INTEGER, PRIMARY KEY (symbol, ts_ms));
CREATE TABLE IF NOT EXISTS funding (symbol TEXT, funding_time_ms INTEGER, funding_rate REAL, mark_price REAL,
    rate_type TEXT, raw TEXT, fetched_ms INTEGER, PRIMARY KEY (symbol, funding_time_ms));
CREATE TABLE IF NOT EXISTS funding_info (snapshot_day TEXT, symbol TEXT, adjusted_cap REAL, adjusted_floor REAL,
    interval_hours INTEGER, raw TEXT, fetched_ms INTEGER, PRIMARY KEY (snapshot_day, symbol));
CREATE TABLE IF NOT EXISTS liquidations (recv_ms INTEGER, event_ms INTEGER, trade_ms INTEGER, symbol TEXT,
    side TEXT, order_type TEXT, time_in_force TEXT, orig_qty REAL, price REAL, avg_price REAL, status TEXT,
    last_filled_qty REAL, filled_qty REAL, raw TEXT UNIQUE);
CREATE INDEX IF NOT EXISTS liq_symbol_time ON liquidations (symbol, trade_ms);
CREATE TABLE IF NOT EXISTS sync_log (started_ms INTEGER, ended_ms INTEGER, job TEXT, symbol TEXT, status TEXT,
    rows_new INTEGER, requests INTEGER, error TEXT);
CREATE TABLE IF NOT EXISTS ws_sessions (id INTEGER PRIMARY KEY, connected_ms INTEGER, last_alive_ms INTEGER,
    disconnected_ms INTEGER, messages INTEGER, reason TEXT);
"""


class RateLimited(Exception):
    """HTTP 418: Binance banned this IP for ignoring 429s. Stop all requests until retry_after."""


def now_ms():
    return int(time.time() * 1000)


def connect_db(path=DB):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30, check_same_thread=False)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    return db


def http_get(url):
    """(status, headers, body bytes). HTTP errors are returned, not raised; network errors raise OSError."""
    req = urllib.request.Request(url, headers={"User-Agent": "quant-research-collector"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


def get_json(path, params, get=http_get, sleep=time.sleep, retries=CONFIG["retries"]):
    """GET FAPI path, honouring rate limits. 429 waits Retry-After; 5xx/network retries with backoff; 418 raises."""
    url = f"{FAPI}{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(retries + 1):
        try:
            status, headers, body = get(url)
        except OSError as e:
            status, headers, body = None, {}, str(e).encode()
        if status == 200:
            return json.loads(body)
        wait = int(headers.get("Retry-After") or 0)
        if status == 418:
            raise RateLimited(f"HTTP 418 IP ban, Retry-After {wait}s")
        if status is not None and 400 <= status < 500 and status != 429:
            raise ValueError(f"HTTP {status} {url}: {body[:200]!r}")   # bad request: retrying cannot help
        if attempt == retries:
            raise ConnectionError(f"HTTP {status} after {retries + 1} attempts {url}: {body[:200]!r}")
        sleep(wait if status == 429 and wait else min(60, 2 ** attempt))


def _log_sync(db, started, job, symbol, status, rows, requests, error=""):
    db.execute("INSERT INTO sync_log VALUES (?,?,?,?,?,?,?,?)",
               (started, now_ms(), job, symbol, status, rows, requests, error))
    db.commit()


def _insert(db, sql, rows):
    before = db.total_changes
    db.executemany(sql, rows)
    db.commit()           # commit per page: an interrupted run keeps everything already fetched
    return db.total_changes - before


def sync_oi(db, symbol, now, get=http_get, sleep=time.sleep, cfg=CONFIG):
    """Fill 5m open interest from max(last stored - overlap, now - 30 days) to now, in 500-bar windows."""
    period, page = cfg["oi_period_ms"], cfg["oi_page"]
    last = db.execute("SELECT MAX(ts_ms) FROM oi_5m WHERE symbol=?", (symbol,)).fetchone()[0]
    oldest = now - cfg["oi_history_ms"] + 10 * 60_000      # margin: Binance rejects startTime past its 30-day edge
    t = oldest if last is None else max(oldest, last - cfg["oi_overlap_ms"])
    new = requests = 0
    while t < now:
        end = min(t + page * period - 1, now)
        rows = get_json("/futures/data/openInterestHist", {"symbol": symbol, "period": "5m", "limit": page,
                                                            "startTime": t, "endTime": end}, get, sleep)
        requests += 1
        fetched = now_ms()
        new += _insert(db, "INSERT OR IGNORE INTO oi_5m VALUES (?,?,?,?,?,?)",
                       [(symbol, int(r["timestamp"]), float(r["sumOpenInterest"]), float(r["sumOpenInterestValue"]),
                         json.dumps(r, separators=(",", ":")), fetched) for r in rows])
        t = end + 1
        sleep(cfg["pause_s"])
    return new, requests


def sync_funding(db, symbol, now, get=http_get, sleep=time.sleep, cfg=CONFIG):
    """Funding events after the last stored one (minus overlap); full history on the first run."""
    last = db.execute("SELECT MAX(funding_time_ms) FROM funding WHERE symbol=?", (symbol,)).fetchone()[0]
    t = cfg["funding_start_ms"] if last is None else last - cfg["funding_overlap_ms"]
    new = requests = 0
    while t < now:
        rows = get_json("/fapi/v1/fundingRate", {"symbol": symbol, "startTime": t, "endTime": now,
                                                 "limit": cfg["funding_page"]}, get, sleep)
        requests += 1
        fetched = now_ms()
        new += _insert(db, "INSERT OR IGNORE INTO funding VALUES (?,?,?,?,?,?,?)",
                       [(symbol, int(r["fundingTime"]), float(r["fundingRate"]),
                         float(r["markPrice"]) if r.get("markPrice") not in (None, "") else None,  # old rows: empty
                         r.get("rateType"), json.dumps(r, separators=(",", ":")), fetched) for r in rows])
        if len(rows) < cfg["funding_page"]:
            break
        t = int(rows[-1]["fundingTime"]) + 1
        sleep(cfg["pause_s"])
    return new, requests


def sync_funding_info(db, now, get=http_get, sleep=time.sleep):
    """Today's fundingInfo snapshot for every listed symbol; one per UTC day (later runs that day are ignored)."""
    rows = get_json("/fapi/v1/fundingInfo", {}, get, sleep)
    day = time.strftime("%Y-%m-%d", time.gmtime(now / 1000))
    num = lambda v: None if v in (None, "") else float(v)  # noqa: E731
    new = _insert(db, "INSERT OR IGNORE INTO funding_info VALUES (?,?,?,?,?,?,?)",
                  [(day, r["symbol"], num(r.get("adjustedFundingRateCap")), num(r.get("adjustedFundingRateFloor")),
                    r.get("fundingIntervalHours"), json.dumps(r, separators=(",", ":")), now_ms()) for r in rows])
    return new, 1


# Staleness limits, not interval assumptions: OI is a 5m series; no Binance funding interval is longer than 24 h
FRESH_MS = {"oi_5m": ("oi_5m", "ts_ms", 30 * 60_000), "funding": ("funding", "funding_time_ms", 86_400_000)}


def freshness(db, job, symbol, now):
    """'ok' only if stored data is recent: a successful request that returned nothing (unknown symbol answers 200
    with []) is 'empty', old data is 'stale'."""
    table, col, limit = FRESH_MS[job]
    last = db.execute(f"SELECT MAX({col}) FROM {table} WHERE symbol=?", (symbol,)).fetchone()[0]
    return "empty" if last is None else "stale" if now - last > limit else "ok"


def sync(db, symbols=None, get=http_get, sleep=time.sleep, now=None):
    """All REST jobs. A failing job is logged and the next one still runs; a 418 ban stops everything."""
    now = now or now_ms()
    jobs = [("funding_info", None, lambda: sync_funding_info(db, now, get, sleep))]
    for s in symbols or CONFIG["symbols"]:
        jobs += [("oi_5m", s, lambda s=s: sync_oi(db, s, now, get, sleep)),
                 ("funding", s, lambda s=s: sync_funding(db, s, now, get, sleep))]
    ok = True
    for job, symbol, fn in jobs:
        started = now_ms()
        try:
            new, req = fn()
            status = "ok" if symbol is None else freshness(db, job, symbol, now)
            _log_sync(db, started, job, symbol, status, new, req)
            ok = ok and status == "ok"
        except RateLimited as e:
            _log_sync(db, started, job, symbol, "banned", 0, 0, str(e))
            return False
        except Exception as e:  # noqa: BLE001 - logged; rows committed before the failure are kept
            _log_sync(db, started, job, symbol, "error", 0, 0, f"{type(e).__name__}: {e}")
            ok = False
    return ok


# ---------- liquidation websocket ----------

def parse_force_order(payload, recv_ms):
    """Rows for liquidations from one stream message (a single event, or a list of events)."""
    msg = json.loads(payload)
    events = msg if isinstance(msg, list) else [msg]
    rows = []
    for e in events:
        if e.get("e") != "forceOrder":
            continue
        o = e["o"]
        rows.append((recv_ms, e["E"], o["T"], o["s"], o["S"], o["o"], o["f"], float(o["q"]), float(o["p"]),
                     float(o["ap"]), o["X"], float(o["l"]), float(o["z"]),
                     payload.decode() if len(events) == 1 else json.dumps(e, separators=(",", ":"))))
    return rows


def ws_connect():
    """Open the stream; returns (read(n), send(bytes), close())."""
    s = socket.create_connection((WS_HOST, 443), timeout=30)
    s = ssl.create_default_context().wrap_socket(s, server_hostname=WS_HOST)
    s.settimeout(WS_READ_TIMEOUT_S)
    s.sendall((f"GET {WS_PATH} HTTP/1.1\r\nHost: {WS_HOST}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    head = b""
    while b"\r\n\r\n" not in head:
        chunk = s.recv(1)
        if not chunk:
            raise ConnectionError("closed during handshake")
        head += chunk
    if b" 101 " not in head.split(b"\r\n")[0]:
        raise ConnectionError(head.split(b"\r\n")[0].decode(errors="replace"))
    f = s.makefile("rb")

    def read(n):
        b = f.read(n)
        if len(b) < n:
            raise ConnectionError("socket closed")
        return b

    def close():
        try:
            s.sendall(encode_frame(OP_CLOSE, b""))
            s.shutdown(socket.SHUT_RDWR)     # also unblocks a read waiting in another thread
        except OSError:
            pass
        s.close()

    return read, s.sendall, close


def run_ws(db, stop, connect=ws_connect, clock=now_ms, wait=None, active=None):
    """Keep the stream open until stop is set: reconnect after any failure (backoff 1 s .. 60 s).

    Every connection is a ws_sessions row; last_alive_ms is refreshed at least every minute while frames arrive, so
    a killed process still leaves an honest end of coverage. active["close"] closes the live socket from another
    thread (shutdown). A connection that only sends pings for SILENT_MS is treated as dead."""
    wait = wait or stop.wait
    active = {} if active is None else active
    backoff = 1
    while not stop.is_set():
        sid, close, reason, n = None, None, "", 0
        try:
            read, send, close = connect()
            active["close"] = close
            t = clock()
            sid = db.execute("INSERT INTO ws_sessions (connected_ms, last_alive_ms, messages) VALUES (?,?,0)",
                             (t, t)).lastrowid
            db.commit()
            backoff, alive, last_event = 1, t, t
            while not stop.is_set():
                op, payload = read_frame(read)
                t = clock()
                if op == OP_PING:
                    send(encode_frame(OP_PONG, payload))
                elif op == OP_CLOSE:
                    raise ConnectionError("server closed")
                elif op == OP_TEXT:
                    n += _insert(db, "INSERT OR IGNORE INTO liquidations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                 parse_force_order(payload, t))
                    last_event = t
                if t - last_event > SILENT_MS:
                    raise ConnectionError(f"no event for {SILENT_MS // 60_000} min, only pings")
                if t - alive >= ALIVE_EVERY_MS:
                    db.execute("UPDATE ws_sessions SET last_alive_ms=?, messages=? WHERE id=?", (t, n, sid))
                    db.commit()
                    alive = t
            reason = "stopped"
        except KeyboardInterrupt:
            reason = "stopped (Ctrl+C)"
            stop.set()
        except Exception as e:  # noqa: BLE001 - every failure means: record it, wait, reconnect
            reason = "stopped" if stop.is_set() else f"{type(e).__name__}: {e}"[:300]
            log.warning("ws disconnected: %s", reason)
        finally:
            if close:
                close()
            if sid is not None:
                t = clock()
                db.execute("UPDATE ws_sessions SET last_alive_ms=?, disconnected_ms=?, messages=?, reason=? "
                           "WHERE id=?", (t, t, n, reason, sid))
                db.commit()
        if not stop.is_set():
            wait(backoff)
            backoff = min(60, backoff * 2)


# ---------- health report ----------

def utc(ms):
    return "–" if ms is None else time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(ms / 1000))


def missing_runs(times, step):
    """[(first_missing_ms, n_missing)] for holes in a sorted, step-aligned timestamp list."""
    return [(a + step, (b - a) // step - 1) for a, b in zip(times, times[1:]) if b - a > step]


def coverage_holes(sessions, start, end, min_ms=60_000):
    """Holes longer than min_ms in [start, end] not covered by any (connected_ms, last_alive_ms) interval."""
    holes, cur = [], start
    for a, b in sorted(sessions):
        if a - cur > min_ms:
            holes.append((cur, a))
        cur = max(cur, b)
    if end - cur > min_ms:
        holes.append((cur, end))
    return holes


def report(db, now=None, symbols=None):
    now = now or now_ms()
    out = [f"# Binance derivatives collector — health ({utc(now)})", "",
           "Source: Binance USD-M public endpoints, collected by `lab/data/derivs_collector.py`. Counts are what is "
           "stored in `data/raw/binance_derivs/derivs.sqlite`; nothing is filled or interpolated.", ""]
    for s in symbols or CONFIG["symbols"]:
        oi = [r[0] for r in db.execute("SELECT ts_ms FROM oi_5m WHERE symbol=? ORDER BY ts_ms", (s,))]
        out.append(f"## {s}")
        if oi:
            holes = missing_runs(oi, CONFIG["oi_period_ms"])
            span = (oi[-1] - oi[0]) // CONFIG["oi_period_ms"] + 1
            out += [f"- Open interest 5m: {len(oi)} bars, {utc(oi[0])} → {utc(oi[-1])}; {len(oi)}/{span} = "
                    f"{len(oi) / span:.2%} of the 5m grid; {sum(n for _, n in holes)} missing bars in "
                    f"{len(holes)} holes" + "".join(f"\n  - hole from {utc(a)}: {n} bars" for a, n in holes[:10])]
        else:
            out.append("- Open interest 5m: no rows")
        f = db.execute("SELECT COUNT(*), MIN(funding_time_ms), MAX(funding_time_ms) FROM funding WHERE symbol=?",
                       (s,)).fetchone()
        ft = [r[0] for r in db.execute("SELECT funding_time_ms FROM funding WHERE symbol=? ORDER BY 1", (s,))]
        gaps = {}
        for a, b in zip(ft, ft[1:]):
            h = round((b - a) / 3_600_000, 2)
            gaps[h] = gaps.get(h, 0) + 1
        out.append(f"- Funding: {f[0]} events, {utc(f[1])} → {utc(f[2])}; spacing between events (hours: count) "
                   f"{dict(sorted(gaps.items()))}. Spacing is reported, not assumed: a spacing that is not one of "
                   "the symbol's interval settings is a hole or an interval change.")
        info = db.execute("SELECT snapshot_day, interval_hours, adjusted_cap, adjusted_floor FROM funding_info "
                          "WHERE symbol=? ORDER BY 1", (s,)).fetchall()
        days = [r[0] for r in db.execute("SELECT DISTINCT snapshot_day FROM funding_info ORDER BY 1")]
        changes = [r for prev, r in zip([None] + info, info) if prev is None or prev[1:] != r[1:]]
        out.append(f"- fundingInfo: {len(days)} daily snapshots; {s} listed in {len(info)} of them "
                   "(not listed = exchange default settings)" +
                   "".join(f"\n  - from {d}: interval {h} h, cap {c}, floor {fl}" for d, h, c, fl in changes))
        lq = db.execute("SELECT COUNT(*), MIN(trade_ms), MAX(trade_ms) FROM liquidations WHERE symbol=?",
                        (s,)).fetchone()
        out += [f"- Liquidation snapshots: {lq[0]}, {utc(lq[1])} → {utc(lq[2])}", ""]
    total = db.execute("SELECT COUNT(*), COUNT(DISTINCT symbol), MAX(recv_ms) FROM liquidations").fetchone()
    sess = db.execute("SELECT connected_ms, last_alive_ms FROM ws_sessions ORDER BY 1").fetchall()
    out += ["## Liquidation stream (`!forceOrder@arr`, all symbols)",
            "**Incomplete by design:** Binance sends at most one liquidation order per symbol per second (the latest)"
            " and drops the rest. These rows are a lower bound, NOT the number or volume of liquidations. Nothing "
            "is received while the computer sleeps, is off or offline.",
            f"- Stored snapshots: {total[0]} across {total[1]} symbols; last received {utc(total[2])}"]
    if total[2] is None or now - total[2] > SILENT_MS:
        out.append(f"- **WARNING: no liquidation received in the last {SILENT_MS // 60_000} min** (collector down, "
                   "computer asleep/offline, or Binance changed the stream)")
    if sess:
        holes = coverage_holes(sess, sess[0][0], now)
        down = sum(b - a for a, b in holes)
        out.append(f"- Connected sessions: {len(sess)} since {utc(sess[0][0])}; time not covered: "
                   f"{down / 3_600_000:.1f} h ({down / max(1, now - sess[0][0]):.1%}) in {len(holes)} holes > 1 min"
                   + "".join(f"\n  - {utc(a)} → {utc(b)}" for a, b in holes[-10:]))
    else:
        out.append("- No stream session yet")
    out += ["", "## Last REST runs"]
    for job, sym, st, ok_ms in db.execute(
            "SELECT job, symbol, status, MAX(ended_ms) FROM sync_log GROUP BY job, symbol, status ORDER BY 1, 2, 3"):
        out.append(f"- {job} {sym or ''}: last `{st}` at {utc(ok_ms)}")
    for r in db.execute("SELECT ended_ms, job, symbol, error FROM sync_log WHERE status!='ok' "
                        "ORDER BY ended_ms DESC LIMIT 5"):
        out.append(f"  - failure {utc(r[0])} {r[1]} {r[2] or ''}: {r[3]}")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["sync", "ws", "report"])
    ap.add_argument("--symbols", default=",".join(CONFIG["symbols"]))
    ap.add_argument("--db", default=str(DB))
    a = ap.parse_args(argv)
    symbols = a.symbols.split(",")
    Path(a.db).parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=Path(a.db).parent / "collector.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    db = connect_db(a.db)
    if a.command == "report":
        text = report(db, symbols=symbols)
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(text, encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)
        return
    lock = single_instance(SYNC_LOCK_PORT if a.command == "sync" else WS_LOCK_PORT)
    if lock is None:
        log.info("%s already running, exit", a.command)
        return
    if a.command == "sync":
        ok = sync(db, symbols)
        log.info("sync finished ok=%s", ok)
        raise SystemExit(0 if ok else 1)
    # The stream runs in a worker thread: on Windows a blocking socket read ignores Ctrl+C, the main thread does not
    stop, active = threading.Event(), {}
    for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGBREAK", signal.SIGTERM)):
        signal.signal(sig, lambda *_: stop.set())
    worker = threading.Thread(target=run_ws, args=(db, stop), kwargs={"active": active}, daemon=True)
    log.info("ws start")
    worker.start()
    while worker.is_alive() and not stop.wait(1):
        pass
    if "close" in active:
        active["close"]()
    worker.join(15)
    log.info("ws stopped")


if __name__ == "__main__":
    main()
