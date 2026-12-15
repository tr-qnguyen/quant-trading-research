"""Per-instrument health of the Binance derivatives collector (lab/data/derivs_collector.py). Read-only.

A process being alive is not the same as data arriving, and HTTP 200 is not the same as fresh data, so each dataset
is judged on the timestamps actually stored:
  oi_5m, funding   last row time, last ok / failed sync run (sync_log), holes in the last 30 days
  liquidations     stream heartbeat (ws_sessions.last_alive_ms), last event of any symbol, coverage holes in 24 h.
                   No event for a symbol while the stream was connected means zero liquidation snapshots, not missing.
Statuses as lab/data/gate.py; datasets the instrument does not offer are UNSUPPORTED and do not count.
"""
import sqlite3
import time
from pathlib import Path

from lab.data import gate
from lab.data.derivs_collector import CONFIG, DB, ROOT, SILENT_MS, WS_LOCK_PORT, coverage_holes, missing_runs
from lab.data.l2_recorder import LOCK_PORT as L2_LOCK_PORT
from lab.data.l2_recorder import OUT as L2_OUT
from lab.data.l2_recorder import single_instance
from lab.data.l2_recorder import storage as l2_storage
from lab.data.quality import STANDARD_INTERVALS_H

H = 3_600_000
SYNC_MAX_MS = 26 * H              # daily sync plus slack
HEARTBEAT_MS = 5 * 60_000         # ws_sessions.last_alive_ms is refreshed every minute while frames arrive (pings: 3 min)
FUNDING_MAX_GAP_MS = 24 * H       # no Binance funding interval is longer than 24 h (staleness only)
WINDOW_MS = 30 * 86_400_000
REPORT = ROOT / "research" / "data_quality" / "collector_health.md"
L2_SYMBOLS = ("BTCUSDT",)        # order book is recorded for BTC only (owner: BTC first)


def open_ro(path):
    return sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)


def _sync(db, job, symbol):
    ok = db.execute("SELECT MAX(ended_ms) FROM sync_log WHERE job=? AND symbol=? AND status='ok'", (job, symbol)).fetchone()[0]
    last = db.execute("SELECT ended_ms, status, error FROM sync_log WHERE job=? AND symbol=? ORDER BY ended_ms DESC LIMIT 1",
                      (job, symbol)).fetchone()
    err = db.execute("SELECT ended_ms, status, error FROM sync_log WHERE job=? AND symbol=? AND status!='ok' "
                     "ORDER BY ended_ms DESC LIMIT 1", (job, symbol)).fetchone()
    return ok, last, err


def missing_funding_events(times, known_h=None):
    """Expected funding times with no event. times: sorted event times (ms). known_h: the symbol's current interval
    from fundingInfo, or None. A spacing is k x the local interval (k >= 2) -> k - 1 missed events, where the local
    interval is the spacing on BOTH sides (or known_h at the newest edge). A real interval change (8 h -> 4 h) has
    one side at the old interval, so it is not counted as missing. Spacings that are no whole multiple are
    'irregular' and listed separately. Returns (missing expected times, irregular spacing start times)."""
    hours = [round((b - a) / H, 2) for a, b in zip(times, times[1:])]
    missing, irregular = [], []
    for i, h in enumerate(hours):
        left = hours[i - 1] if i > 0 else None
        right = hours[i + 1] if i + 1 < len(hours) else known_h
        sides = [x for x in (left, right) if x is not None]
        local = min(sides) if sides and len(set(sides)) == 1 or (sides and right is not None and left is None) else None
        if local and local in STANDARD_INTERVALS_H and h > local and abs(h / local - round(h / local)) < 0.01:
            missing += [times[i] + int(j * local * H) for j in range(1, int(round(h / local)))]
        elif h not in STANDARD_INTERVALS_H and not (local and abs(h / local - round(h / local)) < 0.01):
            irregular.append(times[i])
    return missing, irregular


def _rest(db, symbol, job, table, col, now, step=None):
    times = [r[0] for r in db.execute(f"SELECT {col} FROM {table} WHERE symbol=? AND {col}>=? ORDER BY 1",
                                      (symbol, now - WINDOW_MS))]
    last_data = db.execute(f"SELECT MAX({col}) FROM {table} WHERE symbol=?", (symbol,)).fetchone()[0]
    ok, last_run, err = _sync(db, job, symbol)
    if step:
        holes = sum(n for _, n in missing_runs(times, step))
    else:
        row = db.execute("SELECT interval_hours FROM funding_info WHERE symbol=? ORDER BY snapshot_day DESC LIMIT 1",
                         (symbol,)).fetchone()          # absent = exchange default, not assumed here
        miss, irregular = missing_funding_events(times, float(row[0]) if row and row[0] else None)
        holes = len(miss) + len(irregular)
    max_age = SYNC_MAX_MS + (step or FUNDING_MAX_GAP_MS)
    if last_data is None:
        status, why = gate.INVALID, "no rows stored"
    elif ok is None or now - ok > SYNC_MAX_MS or now - last_data > max_age:
        status, why = gate.STALE, "no successful sync in 26 h or data older than the sync cycle allows"
    elif last_run and last_run[1] != "ok":
        status, why = gate.DEGRADED, f"last sync {last_run[1]}"
    elif holes:
        status, why = gate.DEGRADED, f"{holes} missing in the last 30 days"
    else:
        status, why = gate.HEALTHY, "fresh, last sync ok, no holes in 30 days"
    return {"status": status, "why": why, "last_success_ms": ok, "last_data_ms": last_data,
            "latency_min": None if last_data is None else (now - last_data) / 60_000, "missing_30d": holes,
            "last_error": None if err is None else {"ms": err[0], "status": err[1], "error": err[2]}}


def lock_held(port):
    """True when a collector holds its single-instance port (process alive). The probe socket is closed at once."""
    s = single_instance(port)
    if s is None:
        return True
    s.close()
    return False


def stream_health(db, now, process=None):
    """Liquidation stream, four levels: process alive (lock), connection alive (open session with a recent
    heartbeat), data received (an event in SILENT_MS), coverage complete (no hole in 24 h)."""
    sess = db.execute("SELECT connected_ms, last_alive_ms, disconnected_ms, reason FROM ws_sessions ORDER BY id").fetchall()
    last_event = db.execute("SELECT MAX(recv_ms) FROM liquidations").fetchone()[0]
    beat = max((s[1] for s in sess), default=None)
    alive = bool(sess) and sess[-1][2] is None and beat is not None and now - beat <= HEARTBEAT_MS
    holes = coverage_holes([(a, b) for a, b, _, _ in sess], now - 24 * H, now) if sess else [(now - 24 * H, now)]
    down_min = sum(b - a for a, b in holes) / 60_000
    if not sess:
        status, why = gate.INVALID, "stream never ran"
    elif not alive or last_event is None or now - last_event > SILENT_MS:
        status, why = gate.STALE, "no heartbeat" if not alive else "heartbeat but no event in 15 min"
    elif holes:
        status, why = gate.DEGRADED, f"stream down {down_min:.0f} min in the last 24 h (events lost)"
    else:
        status, why = gate.HEALTHY, "heartbeat and events current, no hole in 24 h"
    last_reason = next((s[3] for s in reversed(sess) if s[3] and s[3] != "stopped"), None)
    return {"status": status, "why": why, "process_alive": lock_held(WS_LOCK_PORT) if process is None else process,
            "connection_alive": alive, "data_received": last_event is not None and now - last_event <= SILENT_MS,
            "coverage_complete": not holes, "heartbeat_ms": beat, "last_event_ms": last_event,
            "down_min_24h": down_min, "last_error": last_reason}


def heartbeat_spans(d, since_ms, tail_bytes=1 << 20):
    """(connect_ms, last beat_ms) per connection from the end of heartbeats.csv (one row a minute: 1 MiB is ~11 days),
    only connections still beating after since_ms."""
    log = Path(d) / "heartbeats.csv"
    if not log.exists():
        return []
    with log.open("rb") as f:
        f.seek(max(0, log.stat().st_size - tail_bytes))
        lines = f.read().decode("utf-8", "replace").splitlines()[1:]   # first line: header or a cut row
    last = {}
    for line in lines:
        c = line.split(",")
        if len(c) >= 2 and c[0].isdigit() and c[1].isdigit():
            beat, conn = int(c[0]), int(c[1])
            last[conn] = max(last.get(conn, 0), beat)
    return [(a, b) for a, b in last.items() if b >= since_ms]


def l2_health(out, symbol, now, process=None, disk=None):
    """Order book recorder (lab/data/l2_recorder.py): process alive, connected, events received, events flushed to disk
    (heartbeats from 2026-12-15 on; older ones lack flushed_ms and skip that level), coverage, and storage room.
    Raw files written before sessions.csv existed (2026-12-15) count as not covered in this view."""
    import json

    d = Path(out) / symbol
    try:
        beat = json.loads((d / "heartbeat.json").read_text())
    except (OSError, ValueError):                  # missing, or being replaced right now: treated as no beat
        beat = None
    spans = []
    if (d / "sessions.csv").exists():
        for line in (d / "sessions.csv").read_text(errors="replace").splitlines()[1:]:
            c = line.split(",")
            if len(c) >= 4 and c[0].isdigit() and c[3].isdigit():     # a row cut by a killed process is skipped
                spans.append((int(c[0]), int(c[3])))
    if beat and beat.get("connect_ms") is not None:
        spans.append((beat["connect_ms"], beat["beat_ms"]))
    spans += heartbeat_spans(d, now - 24 * H)
    connected = beat is not None and now - beat["beat_ms"] <= HEARTBEAT_MS
    received = beat is not None and beat.get("last_event_ms") is not None and now - beat["last_event_ms"] <= HEARTBEAT_MS
    flushed = beat.get("flushed_ms") if beat else None
    written = beat is not None and ("flushed_ms" not in beat or (flushed is not None and now - flushed <= HEARTBEAT_MS)
                                    or (flushed is None and now - (beat.get("connect_ms") or 0) <= HEARTBEAT_MS))
    disk_kw = {} if disk is None else {"disk": disk}
    store = l2_storage(out, symbol, now_s=now / 1000, **disk_kw)
    holes = coverage_holes(spans, now - 24 * H, now)
    down_min = sum(b - a for a, b in holes) / 60_000
    alive = lock_held(L2_LOCK_PORT) if process is None else process
    if beat is None:
        status, why = gate.INVALID, "recorder never wrote a heartbeat"
    elif beat.get("stopped"):
        status, why = gate.STALE, f"recorder stopped: {beat['stopped']}"
    elif store["status"] == "full":
        status, why = gate.STALE, "storage full (budget or disk reserve reached): recording stops"
    elif not (alive and connected and received):
        status, why = gate.STALE, ("process not running" if not alive else "no heartbeat" if not connected
                                   else "connected but no depth event")
    elif not written:
        status, why = gate.STALE, "events received but not flushed to disk in the last 5 min"
    elif holes:
        status, why = gate.DEGRADED, f"not recording {down_min:.0f} min in the last 24 h (diffs lost for good)"
    elif store["status"] == "warn":
        status, why = gate.DEGRADED, f"storage: {store['days_left']:.0f} days left at the measured rate"
    else:
        status, why = gate.HEALTHY, "heartbeat and events current, no hole in 24 h"
    return {"status": status, "why": why, "process_alive": alive, "connection_alive": connected,
            "data_received": received, "data_written": written, "coverage_complete": not holes, "storage": store,
            "heartbeat_ms": beat and beat["beat_ms"],
            "last_event_ms": beat and beat["last_event_ms"], "down_min_24h": down_min}


def instrument_health(db, symbol, now, process=None):
    """{dataset: {...}, "status": worst of the supported datasets}. now: epoch ms."""
    if symbol not in gate.INSTRUMENTS:
        return {"status": gate.INVALID, "why": f"{symbol} is not in the instrument list"}
    out = {}
    for job, table, col, step in (("oi_5m", "oi_5m", "ts_ms", CONFIG["oi_period_ms"]),
                                  ("funding", "funding", "funding_time_ms", None)):
        out[job] = (_rest(db, symbol, job, table, col, now, step) if gate.supports(symbol, job)
                    else {"status": gate.UNSUPPORTED, "why": "not offered for this instrument"})
    if gate.supports(symbol, "liquidations"):
        s = stream_health(db, now, process)
        n = db.execute("SELECT COUNT(*), MAX(trade_ms) FROM liquidations WHERE symbol=?", (symbol,)).fetchone()
        out["liquidations"] = {**s, "symbol_events": n[0], "symbol_last_ms": n[1]}
    else:
        out["liquidations"] = {"status": gate.UNSUPPORTED, "why": "not offered for this instrument"}
    if symbol in L2_SYMBOLS:
        out["order_book"] = l2_health(L2_OUT, symbol, now, process)
    out["status"] = gate.worst(v["status"] for v in out.values())
    return out


def health(path, symbols, now, process=None):
    """{symbol: instrument_health}; a missing database makes every supported dataset INVALID."""
    if not Path(path).exists():
        return {s: {"status": gate.INVALID, "why": "collector database not found"} for s in symbols}
    db = open_ro(path)
    try:
        return {s: _safe_instrument_health(db, s, now, process) for s in symbols}
    finally:
        db.close()


def _safe_instrument_health(db, symbol, now, process):
    """A broken collector file must mark that collector, never stop the Board build."""
    try:
        return instrument_health(db, symbol, now, process)
    except Exception as e:
        return {"status": gate.INVALID, "why": f"health check failed: {type(e).__name__}: {e}"[:200]}


def utc(ms):
    return "–" if ms is None else time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(ms / 1000))


def to_markdown(result, now):
    out = [f"# Collector health per instrument ({utc(now)})", "",
           "Read-only view of data/raw/binance_derivs/derivs.sqlite (`python -m lab.data.collector_health`). Statuses: "
           "HEALTHY / DEGRADED / STALE / INVALID as lab/data/gate.py; UNSUPPORTED = not offered for the instrument.", "",
           "| instrument | dataset | status | why | last data (liquidations: last event of this symbol) | last ok sync / heartbeat | latency min | missing 30d | last error |",
           "|---|---|---|---|---|---|---|---|---|"]
    for sym, h in result.items():
        out.append(f"| **{sym}** | all | **{h['status']}** | {h.get('why', 'worst of the datasets')} | | | | | |")
        for name in ("oi_5m", "funding", "liquidations", "order_book"):
            x = h.get(name)
            if not x:
                continue
            err = x.get("last_error")
            err = (f"{utc(err['ms'])} {err['status']}: {err['error']}" if isinstance(err, dict) else err or "–")
            lat = x.get("latency_min")
            out.append(f"| {sym} | {name} | {x['status']} | {x['why']} | {utc(x.get('last_data_ms') or x.get('symbol_last_ms'))} | "
                       f"{utc(x.get('last_success_ms') or x.get('heartbeat_ms'))} | {'–' if lat is None else f'{lat:.0f}'} | "
                       f"{x.get('missing_30d', '–')} | {str(err).replace('|', '/')} |")
    for sym, h in result.items():
        st = (h.get("order_book") or {}).get("storage")
        if st:
            days = "unknown" if st["days_left"] is None else f"{st['days_left']:.0f}"
            rate = "–" if not st["bytes_per_day"] else f"{st['bytes_per_day'] / 1e9:.2f}"
            out += ["", f"{sym} L2 storage: {st['used_bytes'] / 1e9:.1f} GB used of the {st['budget_bytes'] / 1e9:.0f} GB "
                    f"budget, {st['free_bytes'] / 1e9:.0f} GB free on the disk (reserve {st['reserve_bytes'] / 1e9:.0f} GB), "
                    f"{rate} GB/day at the 90th-percentile hour → **{days} days left** ({st['status']})."]
    out += ["", "Liquidations are Binance snapshots (at most one per symbol per second): a lower bound, never the full "
            "feed. No event for a symbol while the stream was connected means zero snapshots, not missing data."]
    return "\n".join(out) + "\n"


def main():
    now = int(time.time() * 1000)
    res = health(DB, CONFIG["symbols"], now)
    REPORT.write_text(to_markdown(res, now), encoding="utf-8")
    print("\n".join(f"{s}: {h['status']}" for s, h in res.items()), "\nreport:", REPORT)


if __name__ == "__main__":
    main()
