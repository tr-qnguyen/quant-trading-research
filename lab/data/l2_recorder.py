"""Record Binance USD-M order book diffs (depth@100ms) into data/raw/binance_l2/ (article 14, owner 2026-12-07).

Free, forward-only Level 2 history: nothing before the first recorded hour exists. Raw files are append-only and never
rewritten (CLAUDE.md rule 2); building the book is a separate processing step. Trades are not recorded: the same
trades come free later from Binance Vision aggTrades and are joined by timestamp.

Files, per UTC hour: <out>/<SYMBOL>/<YYYY-MM-DD>/<HH>.jsonl.gz, one line per message: "<local receive ms>\t<raw json>".
A REST snapshot (limit 1000) is saved on every (re)connect and every hour to snapshots/<ms>.json.gz, so the book can be
rebuilt from any hour. Sequence breaks (pu != previous u) are written to gaps.csv and force a reconnect.
Run: python -m lab.data.l2_recorder --symbol BTCUSDT   (stop with Ctrl+C; lab/live/run_l2_recorder.cmd starts it)

Uses only the standard library: a minimal RFC 6455 client (text, ping/pong and close frames; server frames unmasked).
"""
import argparse
import base64
import gzip
import json
import os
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
LOCK_PORT = 47391          # single-instance lock: two recorders would append the same messages twice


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


def hour_path(out, symbol, ms):
    t = time.gmtime(ms / 1000)
    return out / symbol / time.strftime("%Y-%m-%d", t) / f"{t.tm_hour:02d}.jsonl.gz"


def _connect(symbol):
    s = socket.create_connection((HOST, 443), timeout=30)
    s = ssl.create_default_context().wrap_socket(s, server_hostname=HOST)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall((f"GET /ws/{symbol.lower()}@depth@100ms HTTP/1.1\r\nHost: {HOST}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    head = b""
    while b"\r\n\r\n" not in head:
        head += s.recv(1)
    if b" 101 " not in head.split(b"\r\n")[0]:
        raise ConnectionError(head.split(b"\r\n")[0].decode(errors="replace"))
    return s


def _snapshot(symbol, out):
    raw = urllib.request.urlopen(REST.format(symbol=symbol), timeout=30).read()
    ms = int(time.time() * 1000)
    path = out / symbol / "snapshots" / f"{ms}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wb") as f:
        f.write(raw)
    return ms


def _log_gap(out, symbol, ms, reason):
    path = out / symbol / "gaps.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        f.write(("local_ms,reason\n" if new else "") + f"{ms},{reason}\n")


def record(symbol, out=OUT):
    while True:
        writer, path, prev_u = None, None, None
        try:
            sock = _connect(symbol)
            buf = sock.makefile("rb")

            def read(n):
                b = buf.read(n)
                if len(b) < n:
                    raise ConnectionError("socket closed")
                return b

            last_snap = _snapshot(symbol, out)
            last_flush = time.time()
            while True:
                op, payload = read_frame(read)
                now = int(time.time() * 1000)
                if op == OP_PING:
                    sock.sendall(encode_frame(OP_PONG, payload))
                    continue
                if op == OP_CLOSE:
                    raise ConnectionError("server closed")
                if op != OP_TEXT:
                    continue
                msg = json.loads(payload)
                if sequence_gap(prev_u, msg):
                    _log_gap(out, symbol, now, "sequence")
                    raise ConnectionError("sequence gap")
                prev_u = msg["u"]
                p = hour_path(out, symbol, now)
                if p != path:
                    if writer:
                        writer.close()
                    p.parent.mkdir(parents=True, exist_ok=True)
                    writer, path = gzip.open(p, "ab"), p       # appending a new gzip member keeps the file valid
                writer.write(f"{now}\t".encode() + payload + b"\n")
                if time.time() - last_flush > 10:
                    writer.flush()
                    last_flush = time.time()
                if now - last_snap > 3_600_000:
                    last_snap = _snapshot(symbol, out)
        except KeyboardInterrupt:
            if writer:
                writer.close()
            return
        except Exception as e:                       # network errors: log, wait, reconnect with a fresh snapshot
            _log_gap(out, symbol, int(time.time() * 1000), type(e).__name__)
            if writer:
                writer.close()
            time.sleep(5)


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
    record(ap.parse_args().symbol)
