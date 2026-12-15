"""Replay and rebuild the Binance USD-M order book from the raw files of lab/data/l2_recorder.py. Read-only on raw data.

Rules (Binance "How to manage a local order book correctly", USD-M futures, read 2026-12-15):
  1. Load a REST snapshot (lastUpdateId L). 2. Drop events with u < L. 3. The first applied event must have
  U <= L <= u. 4. Every later event must have pu == previous u, else the book is invalid until the next snapshot
  resynchronises it. 5. Quantities are absolute; 0 removes the level (removing an unknown level is normal).

Time discipline: events are replayed in the order they were received (local ms). The book is marked valid only from
the moment a snapshot taken AFTER those events is available (its local receive time), so no later information is
used to fill an earlier moment: before the sync time the book is reported invalid.

Checkpoints: every snapshot met while the book is valid is compared with the rebuilt book at the same update id
(levels touched by the event straddling L are excluded, inside the snapshot's price range): reconstruction accuracy.

L2 here is market-by-price: total resting quantity per price level. It is not executed volume (trades are a separate
stream), and it carries no queue position, order count or trader identity.
"""
import gzip
import json
import zlib
from pathlib import Path

from lab.data.l2_recorder import OUT

TRUNCATED_ERRORS = (EOFError, OSError, zlib.error)
MAX_PENDING = 50_000       # about 80 minutes of depth@100ms events


def raw_files(symbol, out=OUT):
    return sorted((Path(out) / symbol).glob("*/*.jsonl.gz"))


HEADER = b"\x1f\x8b\x08"


def _inflate(data, pos):
    """Decompress one gzip member from data[pos:]. Returns (bytes out, end position or None if it did not end
    cleanly). Output produced before a corruption is kept; nothing is guessed."""
    d, out, step = zlib.decompressobj(16 + zlib.MAX_WBITS), [], 1 << 16
    i = pos
    while i < len(data):
        piece = data[i:i + step]
        try:
            out.append(d.decompress(piece))
        except zlib.error:
            return b"".join(out), None
        if d.eof:
            return b"".join(out), i + len(piece) - len(d.unused_data)
        i += step
    return b"".join(out), None


def read_lines(path, stats=None):
    """Complete lines of a recorder file, tolerant of members cut off by a killed process and of new members appended
    after them (gzip.open stops at the first damaged member and loses the rest). A damaged member keeps the lines
    decoded before the damage; the next member is found by its gzip header and accepted only if it decodes to valid
    recorder lines. Lines that do not parse as '<ms>\t<json>' are dropped and counted. The file is only read."""
    stats = {} if stats is None else stats
    data, pos, lines = Path(path).read_bytes(), 0, []
    while pos < len(data):
        out, end = _inflate(data, pos)
        if end is None:
            stats["damaged_members"] = stats.get("damaged_members", 0) + 1
            nxt = data.find(HEADER, pos + 10)
            while nxt >= 0:
                probe, _ = _inflate(data[:nxt + (1 << 16)], nxt)
                if probe[:1].isdigit() and b"\t{" in probe[:40]:
                    out, _ = _inflate(data[:nxt], pos)          # the damaged member, up to the next real member
                    break
                nxt = data.find(HEADER, nxt + 1)
            end = nxt if nxt >= 0 else len(data)
        chunk = out.split(b"\n")
        if not out.endswith(b"\n"):
            stats["partial_lines"] = stats.get("partial_lines", 0) + 1
        lines += [c for c in chunk[:-1]]
        pos = end
    good = []
    for line in lines:
        ms, sep, payload = line.partition(b"\t")
        if sep and ms.isdigit() and payload.startswith(b"{"):
            good.append((int(ms), payload))
        else:
            stats["bad_lines"] = stats.get("bad_lines", 0) + 1
    return good


def iter_raw(files, stats=None):
    """Replay raw lines in file order: yields (local_ms, event dict). Damage is counted in stats, never repaired."""
    stats = {} if stats is None else stats
    for f in files:
        for ms, payload in read_lines(f, stats):
            try:
                yield ms, json.loads(payload)
            except ValueError:
                stats["bad_lines"] = stats.get("bad_lines", 0) + 1


def load_snapshots(symbol, out=OUT):
    """[(local_ms, lastUpdateId, bids {price: qty}, asks {price: qty})] sorted by local time."""
    snaps = []
    for f in sorted((Path(out) / symbol / "snapshots").glob("*.json.gz")):
        try:
            d = json.loads(gzip.open(f, "rb").read())
        except TRUNCATED_ERRORS + (ValueError,):
            continue
        snaps.append((int(f.name.split(".")[0]), int(d["lastUpdateId"]),
                      {float(p): float(q) for p, q in d["bids"]}, {float(p): float(q) for p, q in d["asks"]}))
    return sorted(snaps, key=lambda s: s[0])


def apply_levels(side, levels):
    for p, q in levels:
        p, q = float(p), float(q)
        if q == 0:
            side.pop(p, None)
        else:
            side[p] = q


def compare(book_bids, book_asks, snap_bids, snap_asks, exclude=()):
    """(levels compared, mismatched levels) inside the snapshot's price range, skipping excluded prices."""
    lo, hi = min(snap_bids), max(snap_asks)
    n = bad = 0
    for mine, ref, inside in ((book_bids, snap_bids, lambda p: p >= lo), (book_asks, snap_asks, lambda p: p <= hi)):
        prices = {p for p in mine if inside(p)} | set(ref)
        for p in prices - set(exclude):
            n += 1
            bad += mine.get(p) != ref.get(p)
    return n, bad


class Rebuilder:
    """State machine over replayed events and snapshots. Call feed(local_ms, event) in receive order; on_state(ms,
    bids, asks) is called after every applied event while the book is valid. Results in .stats and .intervals."""

    def __init__(self, snapshots, on_state=None):
        self.snaps = snapshots
        self.on_state = on_state
        self.next_snap = 0                       # index of the first snapshot not yet usable
        self.bids, self.asks = {}, {}
        self.valid, self.prev_u, self.sync_L, self.last_ms = False, None, None, None
        self.pending = []                        # events buffered while waiting for a snapshot
        self.checks = sorted((s[1], i) for i, s in enumerate(snapshots))
        self.next_check = 0
        self.intervals, self._start = [], None   # [(valid_from_ms, valid_to_ms, reason the interval ended)]
        self.stats = {"events": 0, "applied": 0, "dropped_before_snapshot": 0, "duplicates": 0, "gaps": 0,
                      "syncs": 0, "sync_failures": 0, "crossed": 0, "checkpoints": 0, "levels_compared": 0,
                      "levels_mismatched": 0}

    def _invalidate(self, ms, reason):
        if self.valid:
            self.intervals.append((self._start, ms, reason))
        self.valid, self.prev_u, self.pending = False, None, []

    def _try_sync(self, ms):
        """Binance steps 1-3 with the oldest snapshot received at or before ms that can still start the buffer.
        A snapshot waits (is not consumed) until an event with u >= L has arrived."""
        while self.next_snap < len(self.snaps) and self.snaps[self.next_snap][0] <= ms:
            snap_ms, L, b, a = self.snaps[self.next_snap]
            buf = [x for x in self.pending if x[1]["u"] >= L]
            if not buf:
                return                            # the event holding L has not arrived yet
            self.next_snap += 1
            if buf[0][1]["U"] > L:                # updates between L and the buffer are missing
                if self.pending[0][1]["U"] <= L:  # the buffer did cover L but lost it: a real failure
                    self.stats["sync_failures"] += 1
                continue                          # otherwise an old snapshot (before this buffer): skip
            self.stats["dropped_before_snapshot"] += len(self.pending) - len(buf)
            self.bids, self.asks = dict(b), dict(a)
            self.valid, self.prev_u, self.sync_L, self._start = True, None, L, max(snap_ms, buf[0][0])
            self.stats["syncs"] += 1
            self.pending = []
            for k, (e_ms, e) in enumerate(buf):
                if not self._apply(e_ms, e, sync_point=snap_ms):
                    self.pending.extend(buf[k + 1:])  # kept for the next snapshot, never applied out of chain
                    break
            return

    def _checkpoint(self, e):
        """Compare with every snapshot whose L lies in (prev_u, e.u] before applying e (state = after prev_u)."""
        while self.next_check < len(self.checks) and self.checks[self.next_check][0] < e["u"]:
            L, i = self.checks[self.next_check]
            self.next_check += 1
            if self.prev_u is None or L < self.prev_u or L == self.sync_L:
                continue
            _, _, sb, sa = self.snaps[i]
            touched = {float(p) for p, _ in e["b"]} | {float(p) for p, _ in e["a"]}
            n, bad = compare(self.bids, self.asks, sb, sa, exclude=touched)
            self.stats["checkpoints"] += 1
            self.stats["levels_compared"] += n
            self.stats["levels_mismatched"] += bad

    def _apply(self, ms, e, sync_point=None):
        if self.prev_u is not None:
            if e["u"] <= self.prev_u:
                self.stats["duplicates"] += 1        # already applied or older: never applied twice
                return True
            if e["pu"] != self.prev_u:
                self.stats["gaps"] += 1
                self._invalidate(self.last_ms, "sequence gap")   # the break happened after the last good event, not at ms
                self.pending.append((ms, e))
                return False
        self._checkpoint(e)
        apply_levels(self.bids, e["b"])
        apply_levels(self.asks, e["a"])
        self.prev_u, self.last_ms = e["u"], ms
        self.stats["applied"] += 1
        if self.bids and self.asks and max(self.bids) >= min(self.asks):
            self.stats["crossed"] += 1
            self._invalidate(ms, "crossed book")
            return False
        if self.on_state:
            self.on_state(max(ms, sync_point or ms), self.bids, self.asks)
        return True

    def feed(self, ms, e):
        self.stats["events"] += 1
        if self.valid:
            self._apply(ms, e)
            return
        self.pending.append((ms, e))
        if len(self.pending) > MAX_PENDING:       # no snapshot for a long time: old events can never be synced
            del self.pending[:len(self.pending) - MAX_PENDING]
        self._try_sync(ms)

    def finish(self, ms):
        self._try_sync(ms)
        if self.valid:
            self.intervals.append((self._start, ms, "end of data"))
            self.valid = False


HOUR_MS = 3_600_000


def file_hour_ms(f):
    """Start (UTC ms) of the hour a raw file holds: <day>/<HH>[_<connect ms>].jsonl.gz, written by local receive time."""
    import calendar
    y, m, d = (int(x) for x in f.parent.name.split("-"))
    return calendar.timegm((y, m, d, int(f.name[:2]), 0, 0)) * 1000


def replay_window(symbol, start_ms, end_ms, out=OUT, warmup_ms=2 * HOUR_MS, on_state=None, snapshots=None):
    """Rebuild the book over [start_ms, end_ms) from the raw files, starting warmup_ms earlier so an hourly snapshot can
    sync it before start_ms: with the recorder connected through the warm-up, the state at start_ms is the one a replay
    from the first file would have. on_state(ms, bids, asks) sees only the window. Returns a dict: rebuilder, stats
    (counts of the window only), read (damaged members, partial / bad lines), minutes ({minute: events}), lag_ms
    (local receive ms - exchange event time E, one per event in the window), lag_by_minute (DataFrame indexed by
    exchange minute E // 60000: p50 and p99 of that lag; the local clock drifts, so a single lag per day is not enough)."""
    from collections import Counter

    files = [f for f in raw_files(symbol, out) if start_ms - warmup_ms - HOUR_MS < file_hour_ms(f) < end_ms]
    snaps = load_snapshots(symbol, out) if snapshots is None else snapshots
    inside = (lambda ms, b, a: on_state(ms, b, a) if start_ms <= ms < end_ms else None) if on_state else None
    r = Rebuilder(snaps, inside)
    read, minutes, lag, lag_min, before, last = {}, Counter(), [], [], None, None
    events = (x for f in files for x in iter_raw([f], read if file_hour_ms(f) >= start_ms else {}))
    for ms, e in events:
        if ms < start_ms - warmup_ms or ms >= end_ms:
            continue
        if ms >= start_ms and before is None:
            before = dict(r.stats)
        if ms >= start_ms:
            minutes[ms // 60_000] += 1
            lag.append(ms - e["E"])
            lag_min.append(e["E"] // 60_000)
        r.feed(ms, e)
        last = ms
    if last is not None:
        r.finish(last)
    before = before or dict(r.stats)
    stats = {k: r.stats[k] - before.get(k, 0) for k in r.stats}
    import pandas as pd
    g = pd.Series(lag, index=lag_min, dtype=float).groupby(level=0)
    by_min = pd.DataFrame({"p50": g.median(), "p99": g.quantile(0.99)}) if lag else pd.DataFrame(columns=["p50", "p99"])
    return {"rebuilder": r, "stats": stats, "read": read, "minutes": minutes, "lag_ms": lag, "lag_by_minute": by_min}


def valid_ms_in(intervals, start_ms, end_ms):
    """Valid book time inside [start_ms, end_ms) from Rebuilder.intervals."""
    return sum(max(0, min(b, end_ms) - max(a, start_ms)) for a, b, _ in intervals)

def top_of_book(bids, asks, band_bp=10.0):
    """Best bid / ask, mid, and resting quantity within band_bp of the mid on each side (book imbalance input)."""
    bb, ba = max(bids), min(asks)
    mid = (bb + ba) / 2
    lo, hi = mid * (1 - band_bp / 1e4), mid * (1 + band_bp / 1e4)
    bq = sum(q for p, q in bids.items() if p >= lo)
    aq = sum(q for p, q in asks.items() if p <= hi)
    return {"best_bid": bb, "best_ask": ba, "best_bid_qty": bids[bb], "best_ask_qty": asks[ba], "mid": mid,
            "bid_qty_band": bq, "ask_qty_band": aq,
            "imbalance_band": (bq - aq) / (bq + aq) if bq + aq else 0.0}


# ---------- normalized storage (data/processed, derived from raw; raw is never rewritten) ----------
PROCESSED = OUT.parents[1] / "processed" / "l2"


def normalize(events):
    """Long format, one row per price-level update: local_ms, E, T, U, u, pu, side (1 bid / -1 ask), price, qty."""
    import numpy as np
    import pandas as pd

    rows = [(ms, e["E"], e["T"], e["U"], e["u"], e["pu"], side, float(p), float(q))
            for ms, e in events for side, key in ((1, "b"), (-1, "a")) for p, q in e[key]]
    df = pd.DataFrame(rows, columns=["local_ms", "E", "T", "U", "u", "pu", "side", "price", "qty"])
    return df.astype({"side": np.int8})


def book_1s(events, snapshots, band_bp=10.0):
    """One row per second with a valid book: top of book and resting quantity within band_bp of the mid. Seconds
    without a valid book are absent (never carried forward). Returns (DataFrame, Rebuilder)."""
    import pandas as pd

    rows, last = [], {"sec": None}

    def on_state(ms, bids, asks):
        sec = ms // 1000
        if sec != last["sec"]:
            last["sec"] = sec
            rows.append({"second": sec, **top_of_book(bids, asks, band_bp)})

    r = Rebuilder(snapshots, on_state)
    end = 0
    for ms, e in events:
        r.feed(ms, e)
        end = ms
    r.finish(end)
    df = pd.DataFrame(rows)
    if len(df):
        df.index = pd.to_datetime(df.pop("second"), unit="s", utc=True)
    return df, r


def day_files(symbol, day, out=OUT):
    return [f for f in raw_files(symbol, out) if f.parent.name == day]


def main(argv=None):
    """python -m lab.data.l2_book normalize --day YYYY-MM-DD [--symbol BTCUSDT]"""
    import argparse
    import time

    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["normalize"])
    ap.add_argument("--day", required=True)
    ap.add_argument("--symbol", default="BTCUSDT")
    a = ap.parse_args(argv)
    files = day_files(a.symbol, a.day)
    stats = {}
    t = time.time()
    events = list(iter_raw(files, stats))
    norm = normalize(events)
    book, r = book_1s(events, load_snapshots(a.symbol))
    dest = PROCESSED / a.symbol
    dest.mkdir(parents=True, exist_ok=True)
    norm.to_parquet(dest / f"{a.day}_levels.parquet", compression="zstd")
    book.to_parquet(dest / f"{a.day}_book_1s.parquet", compression="zstd")
    print(f"{a.day}: {len(events)} events, {len(norm)} level rows, {len(book)} valid seconds, {time.time() - t:.0f} s;",
          r.stats, stats)


if __name__ == "__main__":
    main()
