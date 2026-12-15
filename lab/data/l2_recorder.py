"""Record Binance USD-M order book diffs (depth@100ms) into data/raw/binance_l2/ (article 14, owner 2026-12-07).

Free, forward-only Level 2 history: nothing before the first recorded hour exists. Raw files are append-only and never
rewritten (CLAUDE.md rule 2); building the book is a separate processing step. Trades are not recorded: the same
trades come free later from Binance Vision aggTrades and are joined by timestamp.

Files, per UTC hour and connection: <out>/<SYMBOL>/<YYYY-MM-DD>/<HH>_<connect ms>.jsonl.gz (before 2026-12-15: <HH>.jsonl.gz), one line per message: "<local receive ms>\t<raw json>".
A REST snapshot (limit 1000) is saved on every (re)connect and every hour to snapshots/<ms>.json.gz, so the book can be
rebuilt from any hour. Sequence breaks (pu != previous u) are written to gaps.csv and force a reconnect.
Every connection is a row of sessions.csv (connect, snapshot lastUpdateId, end, messages, reason) and heartbeat.json is
rewritten every minute and appended to heartbeats.csv (a killed process cannot log its session row; its beats remain),
so lab.data.collector_health can tell "process alive", "connected", "data received" and "covered" apart.
A connection that sends no depth event for SILENT_S seconds is dropped (connected but silent); reconnects back off
1 s -> 60 s. Binance closes every connection after 24 h; the reconnect takes a new snapshot.
Storage: raw L2 data may use at most BUDGET_BYTES (owner, 2026-12-15: 150 GB, lowered the same night to 50 GB to keep disk for study files) and must leave RESERVE_BYTES free on the
disk. The room left is checked every heartbeat; when it is gone the recorder stops writing (reason "storage full" in
sessions.csv and heartbeat.json) and exits. Nothing is ever deleted to make room.
Run: python -m lab.data.l2_recorder --symbol BTCUSDT   (stop with Ctrl+C; lab/live/run_l2_recorder.cmd starts it)

Uses only the standard library: a minimal RFC 6455 client (text, ping/pong and close frames; server frames unmasked).
"""
import argparse
import base64
import gzip
import json
import os
import shutil
import socket
import ssl
import struct
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "binance_l2"
HOST = "fstream.binance.com"
REST = "https://fapi.binance.com/fapi/v1/depth?symbol={symbol}&limit=1000"
OP_TEXT, OP_CLOSE, OP_PING, OP_PONG = 1, 8, 9, 10
# Binance routes market streams by path since 2026 (Important WebSocket Change Notice); depth is on /public
WS_PATH = "/public/ws/{symbol}@depth@100ms"
SILENT_S = 30              # depth@100ms sends about 10 events per second on BTCUSDT
HEARTBEAT_S = 60
LOCK_PORT = 47391          # single-instance lock: two recorders would append the same messages twice
BUDGET_BYTES = 50e9        # owner 2026-12-15: L2 raw data may use at most 50 GB (~75 days of recording)
RESERVE_BYTES = 50e9       # always leave 50 GB free on the disk for the owner's own files, the system and other collectors
WARN_DAYS = 30             # warn when the room left lasts fewer days than this at the measured rate


class StorageFull(Exception):
    pass


def dir_bytes(path):
    return sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())


def room_bytes(used, free, budget=BUDGET_BYTES, reserve=RESERVE_BYTES):
    """Bytes that may still be written: the smaller of what is left of the budget and of the free disk above the reserve."""
    return min(budget - used, free - reserve)


def bytes_per_day(out, symbol, days=7, now_s=None):
    """24 x the 90th percentile of the bytes of one recorded UTC hour over the last `days` days (all connections of the
    hour summed); a high percentile, so the estimate assumes continuous recording on a busy day. None without data."""
    now_s = time.time() if now_s is None else now_s
    hours = {}
    for f in (Path(out) / symbol).glob("*/*.jsonl.gz"):
        if now_s - f.stat().st_mtime <= days * 86400:
            key = (f.parent.name, f.name[:2])
            hours[key] = hours.get(key, 0) + f.stat().st_size
    if not hours:
        return None
    sizes = sorted(hours.values())
    return 24 * sizes[min(len(sizes) - 1, int(0.9 * len(sizes)))]


def storage(out=OUT, symbol="BTCUSDT", disk=shutil.disk_usage, now_s=None):
    """Storage state of the L2 raw folder: used, free, room left, bytes per day, days left and a status
    (ok / warn / full)."""
    Path(out).mkdir(parents=True, exist_ok=True)
    used, free = dir_bytes(out), disk(out).free
    room, rate = room_bytes(used, free), bytes_per_day(out, symbol, now_s=now_s)
    days = room / rate if rate else None
    status = "full" if room <= 0 else "warn" if days is not None and days < WARN_DAYS else "ok"
    return {"used_bytes": used, "free_bytes": free, "room_bytes": room, "bytes_per_day": rate, "days_left": days,
            "status": status, "budget_bytes": BUDGET_BYTES, "reserve_bytes": RESERVE_BYTES}


def single_instance(port=LOCK_PORT):
    """A socket bound to a fixed local port; None when another recorder already holds it. Released on exit."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
    except OSError:
        s.close()
        return None
    return s


def encode_frame(opcode, payload, mask=None):
    """Client frame (always masked, RFC 6455 5.3)."""
    mask = os.urandom(4) if mask is None else mask
    n = len(payload)
    head = bytes([0x80 | opcode])
    head += bytes([0x80 | n]) if n < 126 else (bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536
                                               else bytes([0x80 | 127]) + struct.pack(">Q", n))
    return head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


def read_frame(read):
    """(opcode, payload) of one complete message; read(n) returns exactly n bytes. Handles continuation frames."""
    data, first_op = b"", None
    while True:
        h = read(2)
        fin, op, masked, n = h[0] & 0x80, h[0] & 0x0F, h[1] & 0x80, h[1] & 0x7F
        if n == 126:
            n = struct.unpack(">H", read(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", read(8))[0]
        mask = read(4) if masked else None
        p = read(n)
        if mask:
            p = bytes(b ^ mask[i % 4] for i, b in enumerate(p))
        if op >= 8:                       # control frames are never fragmented
            return op, p
        first_op = op if first_op is None else first_op
        data += p
        if fin:
            return first_op, data


def sequence_gap(prev_u, msg):
    """Futures diff depth: each event's pu must equal the previous event's u (Binance 'manage a local order book')."""
    return prev_u is not None and msg["pu"] != prev_u


def hour_path(out, symbol, ms, part=None):
    """<day>/<HH>.jsonl.gz, or <HH>_<connect ms>.jsonl.gz per connection: a killed process leaves its damaged gzip
    member at the end of its own file, never in front of the next connection's data. Paths sort in time order."""
    t = time.gmtime(ms / 1000)
    name = f"{t.tm_hour:02d}" + ("" if part is None else f"_{part}")
    return out / symbol / time.strftime("%Y-%m-%d", t) / f"{name}.jsonl.gz"


def _connect(symbol):
    s = socket.create_connection((HOST, 443), timeout=30)
    s = ssl.create_default_context().wrap_socket(s, server_hostname=HOST)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall((f"GET {WS_PATH.format(symbol=symbol.lower())} HTTP/1.1\r\nHost: {HOST}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    head = b""
    while b"\r\n\r\n" not in head:
        head += s.recv(1)
    if b" 101 " not in head.split(b"\r\n")[0]:
        raise ConnectionError(head.split(b"\r\n")[0].decode(errors="replace"))
    return s


def _snapshot(symbol, out):
    """Save the REST snapshot verbatim; returns (local ms, lastUpdateId)."""
    raw = urllib.request.urlopen(REST.format(symbol=symbol), timeout=30).read()
    ms = int(time.time() * 1000)
    path = out / symbol / "snapshots" / f"{ms}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wb") as f:
        f.write(raw)
    return ms, json.loads(raw)["lastUpdateId"]


def _log_session(out, symbol, row):
    path = out / symbol / "sessions.csv"
    new = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        f.write(("connect_ms,snapshot_ms,snapshot_update_id,end_ms,messages,reason\n" if new else "")
                + ",".join(str(x).replace(",", ";").replace("\n", " ").replace("\r", " ") for x in row) + "\n")


def _heartbeat(out, symbol, info):
    """Best effort: a failed write (Windows denies os.replace while a reader holds the file) skips one beat and must
    never drop the connection, which would lose diffs for good."""
    try:
        _write_heartbeat(out, symbol, info)
    except OSError as e:
        print("heartbeat not written:", e)


def _write_heartbeat(out, symbol, info):
    path = out / symbol / "heartbeat.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(info), encoding="utf-8")
    os.replace(tmp, path)                       # atomic: a reader never sees a half-written file
    if info.get("connect_ms") is not None:
        log = out / symbol / "heartbeats.csv"
        new = not log.exists()
        with log.open("a", encoding="utf-8") as f:
            f.write(("beat_ms,connect_ms,last_event_ms,messages\n" if new else "")
                    + f"{info['beat_ms']},{info['connect_ms']},{info.get('last_event_ms') or ''},{info.get('messages', '')}\n")


def _log_gap(out, symbol, ms, reason):
    path = out / symbol / "gaps.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        f.write(("local_ms,reason\n" if new else "") + f"{ms},{reason}\n")


def record(symbol, out=OUT, connect=None, snapshot=None, clock=time.time, sleep=time.sleep, max_sessions=None,
           disk=shutil.disk_usage):
    """Record until Ctrl+C or until storage is full. connect / snapshot / clock / sleep / max_sessions / disk are
    injectable for tests. Returns the reason it stopped."""
    connect = connect or _connect
    snapshot = snapshot or (lambda: _snapshot(symbol, out))
    backoff, sessions = 1, 0
    while max_sessions is None or sessions < max_sessions:
        sessions += 1
        writer, path, prev_u, n = None, None, None, 0
        conn_ms = snap_ms = snap_id = None
        reason = ""
        try:
            used = dir_bytes(out)
            if room_bytes(used, disk(out).free) <= 0:
                raise StorageFull("storage full before connecting")
            sock = connect(symbol)
            buf = sock.makefile("rb")

            def read(k):
                b = buf.read(k)
                if len(b) < k:
                    raise ConnectionError("socket closed")
                return b

            conn_ms = int(clock() * 1000)
            snap_ms, snap_id = snapshot()
            last_snap, last_flush, last_beat, last_event = snap_ms, clock(), 0.0, clock()
            flushed_ms = None
            while True:
                op, payload = read_frame(read)
                now = int(clock() * 1000)
                if op == OP_PING:
                    sock.sendall(encode_frame(OP_PONG, payload))
                elif op == OP_CLOSE:
                    raise ConnectionError("server closed")
                elif op == OP_TEXT:
                    msg = json.loads(payload)
                    if sequence_gap(prev_u, msg):
                        _log_gap(out, symbol, now, "sequence")
                        raise ConnectionError("sequence gap")
                    prev_u, n, last_event = msg["u"], n + 1, clock()
                    backoff = 1
                    p = hour_path(out, symbol, now, part=conn_ms)
                    if p != path:
                        if writer:
                            writer.close()
                        p.parent.mkdir(parents=True, exist_ok=True)
                        writer, path = gzip.open(p, "ab"), p       # appending a new gzip member keeps the file valid
                    writer.write(f"{now}\t".encode() + payload + b"\n")
                if clock() - last_event > SILENT_S:
                    raise ConnectionError(f"no depth event for {SILENT_S} s")
                if writer and clock() - last_flush > 10:
                    writer.flush()                        # handed to the OS: survives a killed process
                    last_flush = clock()
                    flushed_ms = int(last_flush * 1000)
                if clock() - last_beat >= HEARTBEAT_S:
                    free = disk(out).free
                    _heartbeat(out, symbol, {"pid": os.getpid(), "beat_ms": now, "connect_ms": conn_ms,
                                             "last_event_ms": int(last_event * 1000), "messages": n,
                                             "flushed_ms": flushed_ms, "used_bytes": used, "free_bytes": free,
                                             "room_bytes": room_bytes(used, free)})
                    last_beat = clock()
                    if room_bytes(used, free) <= 0:
                        raise StorageFull("storage full")
                if now - last_snap > 3_600_000:
                    last_snap, _ = snapshot()
                    used = dir_bytes(out)                 # refreshed hourly: at most one hour of data over the budget
        except KeyboardInterrupt:
            reason = "stopped (Ctrl+C)"
            return reason
        except StorageFull as e:                     # stop, never delete: the owner decides what to archive
            reason = f"storage full: {e}"
            _heartbeat(out, symbol, {"pid": os.getpid(), "beat_ms": int(clock() * 1000), "connect_ms": conn_ms,
                                     "last_event_ms": None, "messages": n, "stopped": reason})
            return reason
        except Exception as e:                       # network errors: log, back off, reconnect with a fresh snapshot
            reason = f"{type(e).__name__}: {e}"[:200].replace(",", ";")
            _log_gap(out, symbol, int(clock() * 1000), type(e).__name__)
        finally:
            if writer:
                writer.close()
            if conn_ms is not None:
                _log_session(out, symbol, (conn_ms, snap_ms or "", snap_id or "", int(clock() * 1000), n, reason))
        if reason != "stopped (Ctrl+C)":
            sleep(backoff)
            backoff = min(60, backoff * 2)


def status(symbol="BTCUSDT", out=OUT):
    """Human-readable health line: is the lock held, newest file, its size and minutes since it was last written."""
    running = single_instance() is None              # lock held = a recorder is running
    files = sorted((out / symbol).glob("*/*.jsonl.gz"))
    if not files:
        return f"recorder running: {running}; no files yet"
    f = files[-1]
    age = (time.time() - f.stat().st_mtime) / 60
    head = "OK - recording" if age < 5 else "PROBLEM - nothing written for over 5 min: start the recorder"
    note = "" if running or age >= 5 else " (old instance without the lock: restart the computer once)"
    return (f"{head}{note}; newest file {f.parent.name}/{f.name}, {f.stat().st_size / 1e6:.1f} MB, last write "
            f"{age:.1f} min ago; {len(files)} hourly files in total")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="BTCUSDT")
    ap.add_argument("--status", action="store_true")
    if ap.parse_args().status:
        raise SystemExit(print(status(ap.parse_args().symbol)))
    lock = single_instance()
    if lock is None:
        raise SystemExit("another l2_recorder is already running")
    print(record(ap.parse_args().symbol))
