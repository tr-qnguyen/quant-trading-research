import json
import threading
import urllib.parse

import pytest

from lab.data import derivs_collector as dc
from lab.data.l2_recorder import OP_CLOSE, OP_PING, OP_PONG, OP_TEXT

P = dc.CONFIG["oi_period_ms"]
NOW = 1_800_000_000_000 - 1_800_000_000_000 % P      # a 5m-aligned "now"


def no_sleep(_):
    pass


class FakeOI:
    """Serves openInterestHist from a 5m grid limited to Binance's 30-day window; `missing` timestamps never exist."""

    def __init__(self, missing=(), fail_first=0, status=503):
        self.calls, self.missing, self.fail_left, self.status = [], set(missing), fail_first, status

    def __call__(self, url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        self.calls.append(q)
        if self.fail_left:
            self.fail_left -= 1
            return self.status, {"Retry-After": "7"}, b"busy"
        start, end, limit = int(q["startTime"]), int(q["endTime"]), int(q["limit"])
        if start < NOW - 30 * 86_400_000:
            return 400, {}, b'{"code":-1130,"msg":"startTime invalid"}'
        first = -(-start // P) * P
        ts = [t for t in range(first, end + 1, P) if t not in self.missing][:limit]
        body = [{"symbol": q["symbol"], "sumOpenInterest": "1.5", "sumOpenInterestValue": "99.0",
                 "timestamp": t} for t in ts]
        return 200, {}, json.dumps(body).encode()


def test_oi_bootstrap_paginates_the_30_day_window(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    fake = FakeOI()
    new, req = dc.sync_oi(db, "BTCUSDT", NOW, fake, no_sleep)
    assert all(int(c["limit"]) == 500 and int(c["endTime"]) - int(c["startTime"]) < 500 * P for c in fake.calls)
    assert req == len(fake.calls) == 18                    # 30 days of 5m bars = 8640 > 17 pages of 500
    first, last, n = db.execute("SELECT MIN(ts_ms), MAX(ts_ms), COUNT(*) FROM oi_5m").fetchone()
    assert last == NOW and n == new == (last - first) // P + 1 and first >= NOW - 30 * 86_400_000
    raw = json.loads(db.execute("SELECT raw FROM oi_5m LIMIT 1").fetchone()[0])
    assert raw["sumOpenInterest"] == "1.5"


def test_oi_incremental_overlaps_and_never_duplicates(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    dc.sync_oi(db, "BTCUSDT", NOW, FakeOI(), no_sleep)
    n0 = db.execute("SELECT COUNT(*) FROM oi_5m").fetchone()[0]
    fake = FakeOI()
    new, _ = dc.sync_oi(db, "BTCUSDT", NOW + 2 * 3_600_000, fake, no_sleep)
    assert int(fake.calls[0]["startTime"]) == NOW - dc.CONFIG["oi_overlap_ms"]
    assert new == 24 and db.execute("SELECT COUNT(*) FROM oi_5m").fetchone()[0] == n0 + 24
    new, _ = dc.sync_oi(db, "BTCUSDT", NOW + 2 * 3_600_000, FakeOI(), no_sleep)   # restart: same run again
    assert new == 0


def test_oi_catch_up_after_long_outage_starts_at_binance_limit_and_gap_is_reported(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    old = NOW - 40 * 86_400_000
    db.execute("INSERT INTO oi_5m VALUES ('BTCUSDT', ?, 1, 1, '{}', 0)", (old,))
    fake = FakeOI()
    dc.sync_oi(db, "BTCUSDT", NOW, fake, no_sleep)
    assert int(fake.calls[0]["startTime"]) >= NOW - 30 * 86_400_000
    text = dc.report(db, now=NOW, symbols=["BTCUSDT"])
    assert "1 holes" in text and "hole from" in text


def test_report_counts_missing_oi_bars_without_filling(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    holes = {NOW - 10 * P, NOW - 9 * P, NOW - 3 * P}
    dc.sync_oi(db, "BTCUSDT", NOW, FakeOI(missing=holes), no_sleep)
    assert not db.execute("SELECT 1 FROM oi_5m WHERE ts_ms IN (?,?,?)", tuple(holes)).fetchall()
    assert dc.missing_runs([0, P, 4 * P, 5 * P, 7 * P], P) == [(2 * P, 2), (6 * P, 1)]
    assert "3 missing bars in 2 holes" in dc.report(db, now=NOW, symbols=["BTCUSDT"])


def test_rate_limit_waits_retry_after_then_recovers(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    waits = []
    dc.sync_oi(db, "BTCUSDT", NOW, FakeOI(fail_first=2, status=429), waits.append)
    assert waits[:2] == [7, 7]
    assert db.execute("SELECT COUNT(*) FROM oi_5m").fetchone()[0] > 8000


def test_server_errors_back_off_then_give_up_and_sync_logs_the_failure(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    waits = []
    with pytest.raises(ConnectionError):
        dc.get_json("/x", {}, FakeOI(fail_first=99), waits.append, retries=3)
    assert waits == [1, 2, 4]

    def down(url):
        raise OSError("network unreachable")

    assert dc.sync(db, ["BTCUSDT"], down, no_sleep, now=NOW) is False
    rows = db.execute("SELECT job, status, error FROM sync_log ORDER BY job").fetchall()
    assert [r[:2] for r in rows] == [("funding", "error"), ("funding_info", "error"), ("oi_5m", "error")]
    assert "network unreachable" in rows[0][2]


def test_ip_ban_stops_all_jobs():
    with pytest.raises(dc.RateLimited):
        dc.get_json("/x", {}, lambda url: (418, {"Retry-After": "120"}, b""), no_sleep)


def test_interrupted_run_keeps_committed_pages_and_resumes(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    fake = FakeOI()
    calls = {"n": 0}

    def flaky(url):
        calls["n"] += 1
        if calls["n"] == 5:
            raise KeyboardInterrupt          # process killed mid-run
        return fake(url)

    with pytest.raises(KeyboardInterrupt):
        dc.sync_oi(db, "BTCUSDT", NOW, flaky, no_sleep)
    assert db.execute("SELECT COUNT(*) FROM oi_5m").fetchone()[0] == 4 * 500
    dc.sync_oi(db, "BTCUSDT", NOW, FakeOI(), no_sleep)
    first, last, n = db.execute("SELECT MIN(ts_ms), MAX(ts_ms), COUNT(*) FROM oi_5m").fetchone()
    assert n == (last - first) // P + 1 and last == NOW


def funding_server(events):
    def get(url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        if url.split("?")[0].endswith("fundingInfo"):
            return 200, {}, json.dumps([{"symbol": "BTCUSDT", "adjustedFundingRateCap": "0.02",
                                         "adjustedFundingRateFloor": "-0.02", "fundingIntervalHours": 4}]).encode()
        sel = [e for e in events if int(q["startTime"]) <= e["fundingTime"] <= int(q["endTime"])]
        return 200, {}, json.dumps(sel[:int(q["limit"])]).encode()
    return get


def test_funding_paginates_keeps_raw_and_empty_mark_price_stays_null(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    h = 3_600_000
    t0 = dc.CONFIG["funding_start_ms"] + 7 * 86_400_000
    events = [{"symbol": "BTCUSDT", "fundingTime": t0 + i * 8 * h, "fundingRate": "0.0001",
               "markPrice": "" if i < 3 else "50000.1"} for i in range(2500)]
    new, req = dc.sync_funding(db, "BTCUSDT", t0 + 2500 * 8 * h, funding_server(events), no_sleep)
    assert (new, req) == (2500, 3)
    assert db.execute("SELECT COUNT(*) FROM funding WHERE mark_price IS NULL").fetchone()[0] == 3
    events.append({"symbol": "BTCUSDT", "fundingTime": t0 + 2500 * 8 * h, "fundingRate": "-0.0002",
                   "markPrice": "1", "rateType": "X"})
    new, _ = dc.sync_funding(db, "BTCUSDT", t0 + 2501 * 8 * h, funding_server(events), no_sleep)
    assert new == 1                                     # overlap re-reads a day, inserts only the new event
    assert db.execute("SELECT rate_type FROM funding ORDER BY funding_time_ms DESC LIMIT 1").fetchone()[0] == "X"


def test_funding_info_one_snapshot_per_day_and_report_lists_interval(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    get = funding_server([])
    assert dc.sync_funding_info(db, NOW, get, no_sleep)[0] == 1
    assert dc.sync_funding_info(db, NOW + 1000, get, no_sleep)[0] == 0
    assert "interval 4 h, cap 0.02" in dc.report(db, now=NOW, symbols=["BTCUSDT"])


LIQ = {"e": "forceOrder", "E": 1_800_000_000_100, "o": {"s": "BTCUSDT", "S": "SELL", "o": "LIMIT", "f": "IOC",
       "q": "0.014", "p": "9910", "ap": "9910", "X": "FILLED", "l": "0.014", "z": "0.014", "T": 1_800_000_000_090}}


class FakeStream:
    """connect(): first attempt fails, then sessions replaying the given frame lists, then stop."""

    def __init__(self, sessions, stop):
        self.sessions, self.stop, self.sent, self.closed, self.attempts = list(sessions), stop, [], 0, 0

    def __call__(self):
        self.attempts += 1
        if self.attempts == 1:
            raise ConnectionError("dns failure")
        if not self.sessions:
            self.stop.set()
            raise ConnectionError("no more")
        frames = iter(self.sessions.pop(0))

        def read_frame_bytes(n):
            raise AssertionError("read_frame is patched")

        self.frames = frames
        return read_frame_bytes, self.sent.append, self.close

    def close(self):
        self.closed += 1


def test_ws_reconnects_persists_answers_pings_and_ignores_duplicates(tmp_path, monkeypatch):
    db = dc.connect_db(tmp_path / "d.sqlite")
    stop = threading.Event()
    msg = json.dumps(LIQ, separators=(",", ":")).encode()
    stream = FakeStream([[(OP_TEXT, msg), (OP_PING, b"p"), (OP_TEXT, msg)],
                         [(OP_TEXT, msg), (OP_TEXT, json.dumps([LIQ, dict(LIQ, E=2)]).encode()), (OP_CLOSE, b"")]],
                        stop)

    def fake_read_frame(_read):
        try:
            return next(stream.frames)
        except StopIteration:
            raise ConnectionError("eof")

    monkeypatch.setattr(dc, "read_frame", fake_read_frame)
    ticks = iter(range(0, 10**9, 30_000))
    waits = []
    dc.run_ws(db, stop, connect=stream, clock=lambda: next(ticks), wait=waits.append)
    rows = db.execute("SELECT symbol, side, price, filled_qty, trade_ms, raw FROM liquidations").fetchall()
    assert len(rows) == 2                                  # the same payload three times is stored once
    assert rows[0][:5] == ("BTCUSDT", "SELL", 9910.0, 0.014, 1_800_000_000_090)
    assert json.loads(rows[0][5]) == LIQ
    assert stream.sent and stream.sent[0][0] == 0x80 | OP_PONG
    s = db.execute("SELECT connected_ms, last_alive_ms, disconnected_ms, reason FROM ws_sessions").fetchall()
    assert len(s) == 2 and all(r[2] is not None and r[1] == r[2] for r in s)
    assert "eof" in s[0][3] and "server closed" in s[1][3]
    assert stream.closed == 2 and waits[0] == 1


def test_coverage_holes_from_sessions():
    s = [(0, 100_000), (90_000, 200_000), (500_000, 600_000)]
    assert dc.coverage_holes(s, 0, 1_000_000) == [(200_000, 500_000), (600_000, 1_000_000)]
    assert dc.coverage_holes(s, 0, 630_000) == [(200_000, 500_000)]


def test_report_never_calls_liquidations_complete(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    db.execute("INSERT INTO ws_sessions (connected_ms, last_alive_ms) VALUES (?, ?)", (NOW - 7_200_000, NOW - 3_600_000))
    text = dc.report(db, now=NOW, symbols=["BTCUSDT"])
    assert "Incomplete by design" in text and "lower bound" in text
    assert "1.0 h (50.0%)" in text


def test_restart_reopens_same_db_without_changing_rows(tmp_path):
    path = tmp_path / "d.sqlite"
    db = dc.connect_db(path)
    dc.sync(db, ["BTCUSDT"], lambda u: funding_server([])(u) if "funding" in u else FakeOI()(u), no_sleep, now=NOW)
    before = db.execute("SELECT * FROM oi_5m ORDER BY ts_ms").fetchall()
    db.close()
    db = dc.connect_db(path)
    assert db.execute("SELECT * FROM oi_5m ORDER BY ts_ms").fetchall() == before


def test_ws_connection_with_only_pings_is_dropped_and_reconnected(tmp_path, monkeypatch):
    db = dc.connect_db(tmp_path / "d.sqlite")
    stop = threading.Event()
    stream = FakeStream([[(OP_PING, b"p")] * 40], stop)
    monkeypatch.setattr(dc, "read_frame", lambda _r: next(stream.frames))
    ticks = iter(range(0, 10**9, 60_000))
    dc.run_ws(db, stop, connect=stream, clock=lambda: next(ticks), wait=lambda s: None)
    reason = db.execute("SELECT reason FROM ws_sessions").fetchone()[0]
    assert "only pings" in reason and stream.attempts == 3
    assert "WARNING: no liquidation received" in dc.report(db, now=10**7, symbols=["BTCUSDT"])


def test_unknown_symbol_answering_200_empty_is_not_ok_and_old_data_is_stale(tmp_path):
    db = dc.connect_db(tmp_path / "d.sqlite")
    h = 3_600_000
    events = [{"symbol": "BTCUSDT", "fundingTime": NOW - 8 * h, "fundingRate": "0.0001", "markPrice": "1"}]

    def get(url):
        if "NOPEUSDT" in url:
            return 200, {}, b"[]"
        return (funding_server(events) if "funding" in url else FakeOI(missing={NOW - P, NOW}))(url)

    assert dc.sync(db, ["BTCUSDT", "NOPEUSDT"], get, no_sleep, now=NOW) is False
    st = {(j, s): v for j, s, v in db.execute("SELECT job, symbol, status FROM sync_log")}
    assert st[("oi_5m", "BTCUSDT")] == "ok" and st[("funding", "BTCUSDT")] == "ok"
    assert st[("oi_5m", "NOPEUSDT")] == "empty" and st[("funding", "NOPEUSDT")] == "empty"
    assert dc.freshness(db, "oi_5m", "BTCUSDT", NOW + 31 * 60_000) == "stale"
    assert dc.freshness(db, "funding", "BTCUSDT", NOW + 17 * h) == "stale"
