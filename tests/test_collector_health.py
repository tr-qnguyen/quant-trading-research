"""Per-instrument collector health (lab/data/collector_health.py)."""
import pytest

from lab.data import collector_health as ch
from lab.data import derivs_collector as dc
from lab.data import gate

@pytest.fixture(autouse=True)
def no_real_l2(monkeypatch):
    """Instrument health must not read this computer's L2 recorder files; L2 health has its own tests."""
    monkeypatch.setattr(ch, "L2_SYMBOLS", ())


NOW = 1_797_300_000_000          # 2026-12-15, a multiple of 5 minutes
MIN, H = 60_000, 3_600_000


def make_db(path, symbol="BTCUSDT", oi_end=NOW - 10 * MIN, oi_skip=(), funding_end=NOW - 2 * H, sync_status="ok",
            sync_at=NOW - 30 * MIN, beat=NOW - MIN, last_event=NOW - 2 * MIN, connected=NOW - 30 * H, closed=False,
            symbol_events=0):
    db = dc.connect_db(path)
    if oi_end is not None:
        db.executemany("INSERT INTO oi_5m VALUES (?,?,1,1,'{}',0)",
                       [(symbol, t) for t in range(oi_end - 3 * 86_400_000, oi_end + 1, 300_000) if t not in oi_skip])
    if funding_end is not None:
        db.executemany("INSERT INTO funding VALUES (?,?,0.0001,1,'','',0)",
                       [(symbol, funding_end - k * 8 * H) for k in range(10)])
    for job in ("oi_5m", "funding"):
        db.execute("INSERT INTO sync_log VALUES (?,?,?,?,?,0,1,?)",
                   (sync_at - MIN, sync_at, job, symbol, sync_status, "" if sync_status == "ok" else "HTTP 500 after 6 attempts"))
    if connected is not None:
        db.execute("INSERT INTO ws_sessions (connected_ms, last_alive_ms, disconnected_ms, messages, reason) VALUES (?,?,?,0,?)",
                   (connected, beat, beat if closed else None, "ConnectionError: socket closed" if closed else None))
    if last_event is not None:
        db.execute("INSERT INTO liquidations (recv_ms, symbol, raw) VALUES (?, 'ETHUSDT', 'e')", (last_event,))
    for k in range(symbol_events):
        db.execute("INSERT INTO liquidations (recv_ms, trade_ms, symbol, raw) VALUES (?,?,?,?)",
                   (NOW - H, NOW - H, symbol, f"s{k}"))
    db.commit()
    db.close()
    return path


def h(tmp_path, symbol="BTCUSDT", process=True, **kw):
    return ch.health(make_db(tmp_path / "d.sqlite", symbol=symbol, **kw), [symbol], NOW, process)[symbol]


def test_fresh_data_and_live_stream_are_healthy_and_zero_liquidations_is_not_missing(tmp_path):
    x = h(tmp_path)
    assert x["status"] == gate.HEALTHY
    assert x["oi_5m"]["missing_30d"] == 0 and x["oi_5m"]["latency_min"] == pytest.approx(10)
    assert x["liquidations"]["process_alive"] and x["liquidations"]["symbol_events"] == 0


def test_never_successful_sync_is_stale_and_keeps_last_error(tmp_path):
    x = h(tmp_path, sync_status="error")
    assert x["oi_5m"]["status"] == gate.STALE              # no ok sync ever: stale, whatever is stored
    assert "HTTP 500" in x["oi_5m"]["last_error"]["error"]


def test_failure_after_a_good_sync_degrades(tmp_path):
    path = make_db(tmp_path / "d.sqlite")
    db = dc.connect_db(path)
    db.execute("INSERT INTO sync_log VALUES (?,?,'oi_5m','BTCUSDT','error',0,1,'ConnectionError: timeout')", (NOW - 5 * MIN, NOW - 4 * MIN))
    db.commit()
    db.close()
    x = ch.health(path, ["BTCUSDT"], NOW)["BTCUSDT"]
    assert x["oi_5m"]["status"] == gate.DEGRADED and x["status"] == gate.DEGRADED and x["funding"]["status"] == gate.HEALTHY


def test_ok_sync_on_old_data_is_stale_not_healthy(tmp_path):
    """A sync that answers HTTP 200 but stores nothing new (delisted symbol, empty page) must not look healthy."""
    x = h(tmp_path, oi_end=NOW - 30 * H)
    assert x["oi_5m"]["status"] == gate.STALE and x["status"] == gate.STALE


def test_symbol_without_rows_is_invalid(tmp_path):
    assert h(tmp_path, oi_end=None)["oi_5m"]["status"] == gate.INVALID


def test_oi_holes_in_30_days_degrade_and_are_counted(tmp_path):
    t0 = NOW - 10 * MIN - 86_400_000
    x = h(tmp_path, oi_skip={t0, t0 + 300_000})
    assert x["oi_5m"]["status"] == gate.DEGRADED and x["oi_5m"]["missing_30d"] == 2


def test_stream_process_dead_or_silent_is_stale(tmp_path):
    dead = h(tmp_path, beat=NOW - 20 * MIN, closed=True)["liquidations"]
    assert dead["status"] == gate.STALE and not dead["connection_alive"] and "socket closed" in dead["last_error"]


def test_stream_heartbeat_without_events_is_stale(tmp_path):
    x = h(tmp_path, last_event=NOW - 40 * MIN)["liquidations"]
    assert x["connection_alive"] and not x["data_received"] and x["status"] == gate.STALE and "no event" in x["why"]


def test_stream_started_recently_is_degraded_for_the_uncovered_hours(tmp_path):
    x = h(tmp_path, connected=NOW - 2 * H)["liquidations"]
    assert x["status"] == gate.DEGRADED and x["down_min_24h"] == pytest.approx(22 * 60)


def test_unsupported_dataset_is_not_counted_and_unknown_symbol_is_invalid(tmp_path, monkeypatch):
    monkeypatch.setitem(gate.INSTRUMENTS, "QQQUSDT", {**gate.INSTRUMENTS["QQQUSDT"], "liquidations": False})
    x = h(tmp_path, symbol="QQQUSDT")
    assert x["liquidations"]["status"] == gate.UNSUPPORTED and x["status"] == gate.HEALTHY
    assert ch.health(tmp_path / "d.sqlite", ["ETHUSDT"], NOW)["ETHUSDT"]["status"] == gate.INVALID


def test_missing_database_is_invalid_and_health_never_writes(tmp_path):
    assert ch.health(tmp_path / "none.sqlite", ["BTCUSDT"], NOW)["BTCUSDT"]["status"] == gate.INVALID
    assert not (tmp_path / "none.sqlite").exists()


def test_markdown_report_lists_every_dataset_status(tmp_path):
    res = ch.health(make_db(tmp_path / "d.sqlite", sync_status="error"), ["BTCUSDT", "ETHUSDT"], NOW)
    md = ch.to_markdown(res, NOW)
    assert "| BTCUSDT | oi_5m | STALE |" in md and "| **ETHUSDT** | all | **INVALID** |" in md and "lower bound" in md


def test_missing_funding_event_in_a_4h_series_is_found_and_an_interval_change_is_not():
    t0 = NOW - 100 * H
    four = [t0 + k * 4 * H for k in range(8)]
    miss, irr = ch.missing_funding_events(four[:4] + four[5:], known_h=4.0)
    assert miss == [four[4]] and irr == []
    change = [t0 + k * 8 * H for k in range(4)] + [t0 + 24 * H + k * 4 * H for k in range(1, 5)]   # 8 h then 4 h
    assert ch.missing_funding_events(change, known_h=4.0) == ([], [])
    newest_missing = four[:-1] + [four[-1] + 4 * H]              # last spacing 8 h while fundingInfo says 4 h
    assert ch.missing_funding_events(newest_missing, known_h=4.0)[0] == [four[-1]]
    assert ch.missing_funding_events([t0, t0 + 5 * H, t0 + 13 * H])[1] == [t0]        # 5 h: irregular


def test_funding_dataset_degrades_on_a_missed_event(tmp_path):
    path = make_db(tmp_path / "d.sqlite")
    db = dc.connect_db(path)
    db.execute("DELETE FROM funding WHERE funding_time_ms=?", (NOW - 2 * H - 3 * 8 * H,))
    db.commit()
    db.close()
    x = ch.health(path, ["BTCUSDT"], NOW, True)["BTCUSDT"]["funding"]
    assert x["status"] == gate.DEGRADED and x["missing_30d"] == 1


def write_l2(d, beat_ms, connect_ms, last_event_ms, sessions=()):
    import json
    d.mkdir(parents=True)
    (d / "heartbeat.json").write_text(json.dumps({"pid": 1, "beat_ms": beat_ms, "connect_ms": connect_ms,
                                                  "last_event_ms": last_event_ms, "messages": 9}))
    if sessions:
        (d / "sessions.csv").write_text("connect_ms,snapshot_ms,snapshot_update_id,end_ms,messages,reason\n"
                                        + "".join(f"{a},{a},1,{b},5,x\n" for a, b in sessions))


def test_l2_health_separates_process_connection_data_and_coverage(tmp_path):
    write_l2(tmp_path / "BTCUSDT", NOW - MIN, NOW - 30 * H, NOW - MIN)
    ok = ch.l2_health(tmp_path, "BTCUSDT", NOW, process=True)
    assert ok["status"] == gate.HEALTHY and ok["coverage_complete"]
    assert ch.l2_health(tmp_path, "BTCUSDT", NOW, process=False)["status"] == gate.STALE
    write_l2(tmp_path / "b" / "BTCUSDT", NOW - MIN, NOW - 30 * H, NOW - 20 * MIN)     # connected, no data
    silent = ch.l2_health(tmp_path / "b", "BTCUSDT", NOW, process=True)
    assert silent["connection_alive"] and not silent["data_received"] and silent["status"] == gate.STALE
    write_l2(tmp_path / "c" / "BTCUSDT", NOW - MIN, NOW - 2 * H, NOW - MIN, sessions=[(NOW - 30 * H, NOW - 10 * H)])
    holey = ch.l2_health(tmp_path / "c", "BTCUSDT", NOW, process=True)
    assert holey["status"] == gate.DEGRADED and holey["down_min_24h"] == pytest.approx(8 * 60)
    assert ch.l2_health(tmp_path / "none", "BTCUSDT", NOW, process=True)["status"] == gate.INVALID
