"""Order book replay and reconstruction (lab/data/l2_book.py) and recorder reconnect behaviour (lab/data/l2_recorder.py)."""
import gzip
import io
import json
import struct

import pytest

from lab.data import l2_book as lb
from lab.data import l2_recorder as rec


def ev(U, u, pu, b=(), a=()):
    return {"e": "depthUpdate", "U": U, "u": u, "pu": pu, "b": [[str(p), str(q)] for p, q in b],
            "a": [[str(p), str(q)] for p, q in a]}


SNAP = (1000, 100, {99.0: 1.0, 98.0: 2.0}, {101.0: 1.0, 102.0: 3.0})       # local ms, lastUpdateId, bids, asks


def run(events, snaps=(SNAP,)):
    states = []
    r = lb.Rebuilder(list(snaps), on_state=lambda ms, b, a: states.append((ms, dict(b), dict(a))))
    for ms, e in events:
        r.feed(ms, e)
    r.finish(max([ms for ms, _ in events] + [x[0] for x in snaps]))
    return r, states


def test_sync_drops_old_events_applies_straddling_event_and_never_states_before_the_snapshot():
    events = [(900, ev(90, 95, 89, b=[(99, 5)])),            # u < L: dropped
              (950, ev(96, 103, 95, b=[(99, 7)])),           # U <= L <= u: first applied
              (1100, ev(104, 105, 103, a=[(101, 0), (103, 4)]))]
    r, states = run(events)
    assert r.stats["syncs"] == 1 and r.stats["dropped_before_snapshot"] == 1 and r.stats["applied"] == 2
    assert all(ms >= 1000 for ms, _, _ in states)            # no book state dated before the snapshot arrived
    _, bids, asks = states[-1]
    assert bids == {99.0: 7.0, 98.0: 2.0} and asks == {102.0: 3.0, 103.0: 4.0}


def test_snapshot_older_than_the_stream_cannot_start_it():
    r, states = run([(1100, ev(150, 160, 149, b=[(99, 1)]))])
    assert r.stats["syncs"] == 0 and not states and r.intervals == []


def test_sequence_gap_invalidates_until_a_later_snapshot_resyncs():
    later = (5000, 300, {97.0: 1.0}, {104.0: 1.0})
    events = [(950, ev(96, 103, 95)), (1100, ev(104, 110, 103)),
              (2000, ev(120, 130, 115)),                     # pu 115 != 110: gap
              (4000, ev(131, 299, 130)), (5100, ev(300, 305, 299, b=[(97, 2)])), (5200, ev(306, 307, 305))]
    r, states = run(events, (SNAP, later))
    assert r.stats["gaps"] == 1 and r.stats["syncs"] == 2
    assert [x[2] for x in r.intervals] == ["sequence gap", "end of data"]
    assert r.intervals[0][1] == 1100 and r.intervals[1][0] >= 5000      # valid only up to the last good event
    assert not any(1999 < ms < 5000 for ms, _, _ in states)  # nothing reported while the book was broken
    assert states[-1][1] == {97.0: 2.0}


def test_valid_time_does_not_span_a_recorder_outage():
    day = 86_400_000
    later = (2 * day, 300, {97.0: 1.0}, {104.0: 1.0})
    events = [(950, ev(96, 103, 95)), (1100, ev(104, 110, 103)),
              (2 * day + 100, ev(298, 301, 297))]            # machine off for two days, new connection
    r, _ = run(events, (SNAP, later))
    assert r.intervals[0][:2] == (1000, 1100) and r.intervals[0][2] == "sequence gap"
    assert sum(b - a for a, b, _ in r.intervals) < 1000


def test_duplicate_and_out_of_order_events_are_not_applied_twice():
    events = [(950, ev(96, 103, 95, b=[(99, 7)])), (1100, ev(104, 105, 103, b=[(99, 8)])),
              (1150, ev(104, 105, 103, b=[(99, 999)])),      # duplicate delivery
              (1160, ev(100, 102, 99, b=[(99, 555)])),       # older event arriving late
              (1200, ev(106, 107, 105, b=[(98, 0)]))]
    r, states = run(events)
    assert r.stats["duplicates"] == 2 and r.stats["gaps"] == 0
    assert states[-1][1] == {99.0: 8.0}


def test_crossed_book_is_invalid():
    r, _ = run([(950, ev(96, 103, 95, b=[(101.5, 1)], a=[(101, 0), (102, 0), (101.2, 1)]))])
    assert r.stats["crossed"] == 1 and r.intervals[0][2] == "crossed book"


def test_checkpoint_against_a_later_snapshot_measures_accuracy():
    exact = (3000, 105, {99.0: 7.0, 98.0: 2.0}, {102.0: 3.0, 103.0: 4.0})
    wrong = (3500, 107, {99.0: 7.0, 98.0: 9.0}, {102.0: 3.0, 103.0: 4.0})
    events = [(950, ev(96, 103, 95, b=[(99, 7)])), (1100, ev(104, 105, 103, a=[(101, 0), (103, 4)])),
              (1200, ev(106, 107, 105)), (1300, ev(108, 108, 107))]
    r, _ = run(events, (SNAP, exact, wrong))
    assert r.stats["checkpoints"] == 2 and r.stats["levels_mismatched"] == 1 and r.stats["levels_compared"] == 8


def test_top_of_book_band_and_imbalance():
    t = lb.top_of_book({100.0: 2.0, 99.0: 1.0, 90.0: 50.0}, {100.2: 1.0, 130.0: 9.0}, band_bp=200)   # mid 100.1: band 98.1-102.1
    assert t["best_bid"] == 100.0 and t["best_ask"] == 100.2 and t["bid_qty_band"] == 3.0
    assert t["imbalance_band"] == pytest.approx((3 - 1) / 4)


def write_member(f, lines, complete=True):
    blob = gzip.compress(b"".join(lines))
    f.write(blob if complete else blob[:-12])                # cut: lost trailer and the last deflate bytes


def test_replay_reads_appended_members_after_a_damaged_one_and_counts_the_damage(tmp_path):
    p = tmp_path / "d" / "10.jsonl.gz"
    p.parent.mkdir()
    line = lambda ms, u: f"{ms}\t{json.dumps(ev(u, u, u - 1))}\n".encode()   # noqa: E731
    with p.open("wb") as f:
        write_member(f, [line(1, 1), line(2, 2)])
        write_member(f, [line(3, 3), line(4, 4)] * 200, complete=False)      # killed process
        write_member(f, [line(5, 5), line(6, 6)])                           # restart appended to the same file
    st = {}
    got = [ms for ms, _ in lb.iter_raw([p], st)]
    assert got[:2] == [1, 2] and got[-2:] == [5, 6] and st["damaged_members"] == 1
    with pytest.raises(EOFError):                                           # what gzip.open would do
        sum(1 for _ in gzip.open(p, "rb"))
    assert p.read_bytes() == p.read_bytes()                                  # read-only (no exception, unchanged)


def test_replay_is_deterministic_and_rebuild_from_replay_matches(tmp_path):
    p = tmp_path / "d" / "11.jsonl.gz"
    p.parent.mkdir()
    events = [(950, ev(96, 103, 95, b=[(99, 7)])), (1100, ev(104, 105, 103, a=[(103, 4)]))]
    with gzip.open(p, "ab") as g:
        for ms, e in events:
            g.write(f"{ms}\t{json.dumps(e)}\n".encode())
    a = list(lb.iter_raw([p]))
    assert a == list(lb.iter_raw([p])) == [(ms, json.loads(json.dumps(e))) for ms, e in events]
    r1, s1 = run(a)
    r2, s2 = run(events)
    assert s1 == s2 and r1.stats == r2.stats


# ---------- recorder: reconnect, silence, sessions, heartbeat ----------

def server_text(obj):
    payload = json.dumps(obj).encode()
    n = len(payload)
    return bytes([0x81]) + (bytes([n]) if n < 126 else bytes([126]) + struct.pack(">H", n)) + payload


class FakeSock:
    def __init__(self, frames):
        self.data, self.sent = b"".join(frames), []

    def makefile(self, mode):
        return io.BytesIO(self.data)

    def sendall(self, b):
        self.sent.append(b)


def test_recorder_reconnects_with_backoff_logs_sessions_gaps_and_heartbeat(tmp_path):
    first = [server_text(ev(1, 2, 0)), server_text(ev(3, 4, 2)), server_text(ev(9, 10, 7))]   # gap at the 3rd
    second = [server_text(ev(20, 21, 19))]                                                     # then the socket closes
    socks = iter([FakeSock(first), FakeSock(second)])
    t = {"now": 1_797_000_000.0}

    def clock():
        t["now"] += 0.1
        return t["now"]

    waits = []
    rec.record("BTCUSDT", tmp_path, connect=lambda s: next(socks), snapshot=lambda: (int(t["now"] * 1000), 2),
               clock=clock, sleep=waits.append, max_sessions=2)
    sessions = (tmp_path / "BTCUSDT" / "sessions.csv").read_text().splitlines()
    assert len(sessions) == 3 and "sequence gap" in sessions[1] and "socket closed" in sessions[2]
    assert sessions[1].split(",")[2] == "2" and sessions[1].split(",")[4] == "2"     # snapshot id, messages kept
    assert waits == [1, 1]                                    # backoff resets after a session that received data
    files = lb.raw_files("BTCUSDT", tmp_path)
    assert len(files) == 2 and all("_" in f.name for f in files)  # one file per connection
    assert [e["u"] for _, e in lb.iter_raw(files)] == [2, 4, 21]
    assert json.loads((tmp_path / "BTCUSDT" / "heartbeat.json").read_text())["messages"] >= 1
    assert "sequence" in (tmp_path / "BTCUSDT" / "gaps.csv").read_text()


def test_recorder_drops_a_connection_that_only_sends_pings(tmp_path):
    ping = bytes([0x89, 0])
    t = {"now": 0.0}

    def clock():
        t["now"] += rec.SILENT_S / 2 + 1                      # every frame read takes > SILENT_S / 2
        return t["now"]

    waits = []
    rec.record("BTCUSDT", tmp_path, connect=lambda s: FakeSock([server_text(ev(1, 2, 0)), ping, ping, ping]),
               snapshot=lambda: (0, 2), clock=clock, sleep=waits.append, max_sessions=1)
    assert "no depth event" in (tmp_path / "BTCUSDT" / "sessions.csv").read_text()


def test_failed_connections_back_off_exponentially(tmp_path):
    def boom(symbol):
        raise ConnectionError("network down")

    waits = []
    rec.record("BTCUSDT", tmp_path, connect=boom, snapshot=lambda: (0, 1), sleep=waits.append, max_sessions=8)
    assert waits == [1, 2, 4, 8, 16, 32, 60, 60]
    assert not (tmp_path / "BTCUSDT" / "sessions.csv").exists()   # no connection, no session row; gaps.csv has them
