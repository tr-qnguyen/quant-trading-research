"""L2 recorder storage guard, heartbeat 'written' level, health statuses, windowed replay and the daily coverage report."""
import gzip
import json
import os
import types

import pytest

from lab.data import collector_health as ch
from lab.data import gate
from lab.data import l2_book as lb
from lab.data import l2_recorder as rec
from research.data_quality import l2_coverage as cov
from tests.test_l2_book import FakeSock, ev, server_text

GB = 1e9


def disk(*frees):
    """Fake shutil.disk_usage: returns the given free bytes in turn, then the last one forever."""
    it = iter(frees)
    state = {"last": frees[0]}

    def f(path):
        state["last"] = next(it, state["last"])
        return types.SimpleNamespace(free=state["last"])
    return f


def test_room_is_the_smaller_of_budget_left_and_free_disk_above_the_reserve():
    assert rec.room_bytes(used=10 * GB, free=500 * GB) == rec.BUDGET_BYTES - 10 * GB
    assert rec.room_bytes(used=10 * GB, free=25 * GB) == 25 * GB - rec.RESERVE_BYTES
    assert rec.room_bytes(used=150 * GB, free=500 * GB) <= 0


def test_recorder_does_not_connect_when_storage_is_full(tmp_path):
    called = []
    reason = rec.record("BTCUSDT", tmp_path, connect=lambda s: called.append(s), snapshot=lambda: (0, 1),
                        sleep=lambda s: None, max_sessions=3, disk=disk(rec.RESERVE_BYTES - 1))
    assert reason.startswith("storage full") and not called
    beat = json.loads((tmp_path / "BTCUSDT" / "heartbeat.json").read_text())
    assert beat["stopped"].startswith("storage full")
    assert not (tmp_path / "BTCUSDT" / "sessions.csv").exists()


def test_recorder_stops_cleanly_when_the_disk_fills_during_a_session_and_keeps_what_it_wrote(tmp_path):
    t = {"now": 1_797_000_000.0}

    def clock():
        t["now"] += 0.1
        return t["now"]

    frames = [server_text(ev(1, 2, 0)), server_text(ev(3, 4, 2))]
    reason = rec.record("BTCUSDT", tmp_path, connect=lambda s: FakeSock(frames), snapshot=lambda: (0, 2), clock=clock,
                        sleep=lambda s: None, max_sessions=2, disk=disk(500 * GB, rec.RESERVE_BYTES - 1))
    assert reason == "storage full: storage full"
    assert "storage full" in (tmp_path / "BTCUSDT" / "sessions.csv").read_text()
    assert [e["u"] for _, e in lb.iter_raw(lb.raw_files("BTCUSDT", tmp_path))] == [2]      # written data kept


def test_heartbeat_reports_flush_time_and_storage(tmp_path):
    t = {"now": 1_797_000_000.0}

    def clock():
        t["now"] += 6.0                                   # 6 s per frame: a flush (10 s) happens before the 2nd beat
        return t["now"]

    frames = [server_text(ev(2 * k + 1, 2 * k + 2, 2 * k)) for k in range(20)]
    rec.record("BTCUSDT", tmp_path, connect=lambda s: FakeSock(frames), snapshot=lambda: (0, 2), clock=clock,
               sleep=lambda s: None, max_sessions=1, disk=disk(500 * GB))
    beat = json.loads((tmp_path / "BTCUSDT" / "heartbeat.json").read_text())
    assert beat["flushed_ms"] is not None and beat["free_bytes"] == 500 * GB
    assert beat["room_bytes"] == rec.room_bytes(beat["used_bytes"], 500 * GB)


def test_storage_rate_days_left_and_status(tmp_path):
    d = tmp_path / "BTCUSDT" / "2026-12-15"
    d.mkdir(parents=True)
    for h in range(10):
        (d / f"{h:02d}_1.jsonl.gz").write_bytes(b"x" * (1000 if h < 9 else 5000))
    (d / "09_2.jsonl.gz").write_bytes(b"x" * 1000)       # two connections in hour 09 add up: 6000
    s = rec.storage(tmp_path, "BTCUSDT", disk=disk(rec.RESERVE_BYTES + 6000 * 24 * 10))
    assert s["bytes_per_day"] == 24 * 6000 and s["days_left"] == pytest.approx(10, abs=0.01)
    assert s["status"] == "warn"
    assert rec.storage(tmp_path, "BTCUSDT", disk=disk(500 * GB))["status"] == "ok"
    assert rec.storage(tmp_path, "BTCUSDT", disk=disk(rec.RESERVE_BYTES))["status"] == "full"


def beat(d, now, **extra):
    d.mkdir(parents=True, exist_ok=True)
    (d / "heartbeat.json").write_text(json.dumps({"pid": 1, "beat_ms": now - 60_000, "connect_ms": now - 30 * 3_600_000,
                                                  "last_event_ms": now - 60_000, "messages": 9, **extra}))


NOW = 1_797_000_000_000


def test_health_separates_received_from_written_and_reports_storage_stops(tmp_path):
    beat(tmp_path / "a" / "BTCUSDT", NOW, flushed_ms=NOW - 30_000)
    assert ch.l2_health(tmp_path / "a", "BTCUSDT", NOW, True, disk=disk(500 * GB))["status"] == gate.HEALTHY
    beat(tmp_path / "b" / "BTCUSDT", NOW, flushed_ms=NOW - 20 * 60_000)
    h = ch.l2_health(tmp_path / "b", "BTCUSDT", NOW, True, disk=disk(500 * GB))
    assert h["data_received"] and not h["data_written"] and h["status"] == gate.STALE
    beat(tmp_path / "c" / "BTCUSDT", NOW, last_event_ms=None, stopped="storage full: storage full")
    assert "storage full" in ch.l2_health(tmp_path / "c", "BTCUSDT", NOW, True, disk=disk(500 * GB))["why"]
    full = ch.l2_health(tmp_path / "a", "BTCUSDT", NOW, True, disk=disk(rec.RESERVE_BYTES))
    assert full["status"] == gate.STALE and "storage full" in full["why"]


# ---------- windowed replay and daily coverage ----------

H = 3_600_000
DAY0 = 1_796_947_200_000          # 2026-12-11 00:00 UTC


def write_hour(out, hour_ms, events, conn=1):
    import time
    t = time.gmtime(hour_ms / 1000)
    f = out / "BTCUSDT" / time.strftime("%Y-%m-%d", t) / f"{t.tm_hour:02d}_{conn}.jsonl.gz"
    f.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(f, "ab") as g:
        for ms, e in events:
            g.write(f"{ms}\t{json.dumps(e)}\n".encode())
    return f


def write_snap(out, ms, last_id):
    f = out / "BTCUSDT" / "snapshots" / f"{ms}.json.gz"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(gzip.compress(json.dumps({"lastUpdateId": last_id, "bids": [["99", "1"]], "asks": [["101", "1"]]}).encode()))


def synthetic(out):
    """Day 1 23:00-24:00 and day 2 00:00-00:30 continuous, one event per minute; snapshot at 23:00; a sequence break
    at day 2 00:10 (pu wrong) that leaves the book invalid for the rest of the data (no later snapshot)."""
    day2, u, evs = DAY0 + 24 * H, 100, []
    for i in range(90):
        ms = day2 - H + i * 60_000 + 500
        pu = u if i != 70 else u + 5
        evs.append((ms, {**ev(u + 1, u + 2, pu, b=[(99, 1 + i)]), "E": ms - 40}))
        u += 2
    write_snap(out, day2 - H + 100, 101)
    write_hour(out, day2 - H, [x for x in evs if x[0] < day2])
    write_hour(out, day2, [x for x in evs if x[0] >= day2])
    return day2


def test_replay_window_counts_only_the_window_and_matches_a_full_replay(tmp_path):
    day2 = synthetic(tmp_path)
    w = lb.replay_window("BTCUSDT", day2, day2 + 24 * H, out=tmp_path)
    assert sum(w["minutes"].values()) == 30 and w["stats"]["gaps"] == 1 and set(w["lag_ms"]) == {40}
    full = lb.Rebuilder(lb.load_snapshots("BTCUSDT", tmp_path))
    for ms, e in lb.iter_raw(lb.raw_files("BTCUSDT", tmp_path)):
        full.feed(ms, e)
        last = ms
    full.finish(last)
    assert lb.valid_ms_in(w["rebuilder"].intervals, day2, day2 + 24 * H) == lb.valid_ms_in(full.intervals, day2, day2 + 24 * H)
    assert lb.valid_ms_in(full.intervals, day2, day2 + 24 * H) == pytest.approx(9 * 60_000 + 500, abs=1)   # until the last good event


def test_daily_coverage_keeps_expected_recorded_and_valid_apart_and_reuses_finished_days(tmp_path):
    day2 = synthetic(tmp_path)
    now = day2 + 24 * H
    df = cov.build(out=tmp_path, now_ms=now, cache=tmp_path / "none.csv")
    d2 = df.set_index("day").loc["2026-12-12"]
    assert d2.expected_min == 1440 and d2.recorded_min == 30 and d2.missing_min == 1410 and d2.sequence_gaps == 1
    assert d2.valid_min == pytest.approx(9.0, abs=0.01) and d2.complete
    d1 = df.set_index("day").loc["2026-12-11"]
    assert d1.expected_min == 60 and d1.recorded_min == 60                 # expected starts at the first event
    cache = tmp_path / "cache.csv"
    df.to_csv(cache, index=False)
    calls = []
    orig = cov.day_row
    cov.day_row = lambda *a, **k: calls.append(a) or orig(*a, **k)
    try:
        cov.build(out=tmp_path, now_ms=now, cache=cache)
        assert calls == []                                                   # nothing changed: nothing replayed
        write_hour(tmp_path, day2 + H, [(day2 + H + 5, {**ev(500, 501, 400), "E": day2 + H})], conn=2)
        cov.build(out=tmp_path, now_ms=now, cache=cache)
        assert len(calls) == 1                                               # only the day whose files changed
    finally:
        cov.day_row = orig
    text = cov.to_markdown(df, now)
    assert "Coverage = valid book time / expected time" in text and "Says nothing about coverage" in text


def test_holes_are_runs_of_minutes_without_events():
    assert cov.holes({0: 1, 1: 1, 4: 2}, 0, 7) == [(2, 2), (5, 2)]
    assert cov.holes({}, 10, 10) == []


def test_ny_window_follows_daylight_saving():
    import pandas as pd
    winter = pd.Timestamp("2026-12-11", tz="UTC").value // 10**6
    summer = pd.Timestamp("2026-07-01", tz="UTC").value // 10**6
    assert cov.ny_window(winter) == (winter + 14 * H, winter + 17 * H)
    assert cov.ny_window(summer) == (summer + 13 * H, summer + 16 * H)


def test_killed_connections_still_count_as_covered_through_their_logged_heartbeats(tmp_path):
    d = tmp_path / "BTCUSDT"
    beat(d, NOW, flushed_ms=NOW - 30_000, connect_ms=NOW - 2 * 3_600_000)          # current connection: last 2 h
    old_conn = NOW - 30 * 3_600_000                                                    # killed at NOW - 2 h, no session row
    rows = [f"{b},{old_conn},{b},1" for b in range(old_conn + 60_000, NOW - 2 * 3_600_000 + 1, 60_000)]
    (d / "heartbeats.csv").write_text("beat_ms,connect_ms,last_event_ms,messages\n" + "\n".join(rows) + "\n")
    h = ch.l2_health(tmp_path, "BTCUSDT", NOW, True, disk=disk(500 * GB))
    assert h["status"] == gate.HEALTHY and h["down_min_24h"] == 0
    (d / "heartbeats.csv").unlink()
    assert ch.l2_health(tmp_path, "BTCUSDT", NOW, True, disk=disk(500 * GB))["status"] == gate.DEGRADED


def test_first_heartbeat_before_the_first_flush_is_not_a_write_failure(tmp_path):
    d = tmp_path / "BTCUSDT"
    beat(d, NOW, flushed_ms=None, connect_ms=NOW - 61_000)
    assert ch.l2_health(tmp_path, "BTCUSDT", NOW, True, disk=disk(500 * GB))["data_written"]
    beat(d, NOW, flushed_ms=None, connect_ms=NOW - 20 * 60_000)
    assert not ch.l2_health(tmp_path, "BTCUSDT", NOW, True, disk=disk(500 * GB))["data_written"]


def test_recorder_appends_every_heartbeat_to_the_log(tmp_path):
    rec._heartbeat(tmp_path, "BTCUSDT", {"beat_ms": 5, "connect_ms": 1, "last_event_ms": 4, "messages": 3})
    rec._heartbeat(tmp_path, "BTCUSDT", {"beat_ms": 6, "connect_ms": None, "stopped": "storage full"})
    assert (tmp_path / "BTCUSDT" / "heartbeats.csv").read_text().splitlines() == \
        ["beat_ms,connect_ms,last_event_ms,messages", "5,1,4,3"]


def test_a_failed_heartbeat_write_never_raises_into_the_receive_loop(tmp_path, monkeypatch):
    def denied(*a):
        raise PermissionError("file in use")
    monkeypatch.setattr(rec.os, "replace", denied)
    rec._heartbeat(tmp_path, "BTCUSDT", {"beat_ms": 5, "connect_ms": 1})


def test_session_reasons_cannot_break_the_csv_and_broken_rows_are_skipped(tmp_path):
    (tmp_path / "BTCUSDT").mkdir()
    rec._log_session(tmp_path, "BTCUSDT", (1, "", "", 2, 3, "Error: a, b\nsecond line"))
    rows = (tmp_path / "BTCUSDT" / "sessions.csv").read_text().splitlines()
    assert len(rows) == 2 and rows[1].count(",") == 5
    d = tmp_path / "BTCUSDT"
    beat(d, NOW, flushed_ms=NOW - 30_000, connect_ms=NOW - 25 * 3_600_000)
    (d / "sessions.csv").write_text("connect_ms,snapshot_ms,snapshot_update_id,end_ms,messages,reason\n12,,,"
                                    "\nnot,a,row\n")
    assert ch.l2_health(tmp_path, "BTCUSDT", NOW, True, disk=disk(500 * GB))["status"] == gate.HEALTHY
    (d / "heartbeat.json").write_text('{"beat_ms": 1')                         # half-written file
    assert ch.l2_health(tmp_path, "BTCUSDT", NOW, True, disk=disk(500 * GB))["status"] == gate.INVALID
