"""E4 forward collection (research/article16/forward.py) with a fake exchange: no network, no orders."""
import json
import os
import time

import numpy as np
import pandas as pd
import pytest

from research.article16 import forward as fw

DAY_MS = 86_400_000


class FakeAPI:
    """Binance-shaped responses for days from fw.START; price path is deterministic per bar."""

    def __init__(self):
        self.fail = None                  # (path, call number) -> HTTP 500
        self.drop_15m = set()             # days (ms) with one 15m bar missing
        self.funding_override = {}        # day ms -> list of (offset ms, rate)
        self.bump = 0.0                   # added to every price (revision test)
        self.calls = 0

    def price(self, t_ms):
        return 100.0 + (t_ms // 900_000) % 7 + self.bump

    def m15(self, s):
        rows = []
        for i in range(96):
            o = s + i * 900_000
            if s in self.drop_15m and i == 40:
                continue
            p0, p1 = self.price(o - 900_000), self.price(o)
            rows.append([o, str(p0), str(max(p0, p1)), str(min(p0, p1)), str(p1), "1", o + 899_999])
        return rows

    def __call__(self, path, params):
        self.calls += 1
        if self.fail and self.fail[0] == path and self.calls >= self.fail[1]:
            return 500, b"server error", "HTTPError 500"
        s = params["startTime"]
        if path == "/fapi/v1/klines" and params["interval"] == "15m":
            return 200, json.dumps(self.m15(s)).encode(), None
        if path == "/fapi/v1/klines":
            rows = self.m15(s)
            if s in self.drop_15m:                                          # the exchange's own 1d bar is fine
                self.drop_15m.discard(s)
                rows_full = self.m15(s)
                self.drop_15m.add(s)
            else:
                rows_full = rows
            o, c = float(rows_full[0][1]), float(rows_full[-1][4])
            hi, lo = max(float(r[2]) for r in rows_full), min(float(r[3]) for r in rows_full)
            return 200, json.dumps([[s, str(o), str(hi), str(lo), str(c), "96", s + DAY_MS - 1]]).encode(), None
        ev = self.funding_override.get(s, [(3, "0.0001"), (8 * 3_600_000 + 5, "0.0001"), (16 * 3_600_000, "-0.00005")])
        return 200, json.dumps([{"symbol": "BTCUSDT", "fundingTime": s + t, "fundingRate": r} for t, r in ev]).encode(), None


def day_ms(i):
    return int(fw.START.timestamp() * 1000) + i * DAY_MS


NOW = fw.START + pd.Timedelta("4D") + pd.Timedelta("10h")   # days 0..3 are closed, day 4 is still running


def test_collects_closed_utc_days_only_and_is_idempotent(tmp_path):
    api = FakeAPI()
    s1 = fw.collect(api, tmp_path, NOW)
    assert s1["added"] == [(fw.START + pd.Timedelta(f"{i}D")).date().isoformat() for i in range(4)]
    n_lines = len(fw.read_jsonl(tmp_path / "days.jsonl"))
    s2 = fw.collect(api, tmp_path, NOW)                     # same moment again: nothing new, no duplicate day
    assert s2["added"] == [] and s2["revisions"] == []
    days = [r for r in fw.read_jsonl(tmp_path / "days.jsonl") if r["kind"] == "day"]
    assert len(days) == n_lines == 4 and len({r["day"] for r in days}) == 4


def test_utc_boundary_day_ends_at_midnight_utc(tmp_path):
    just_before = fw.START + pd.Timedelta("1D") - pd.Timedelta("1s")   # day 0 not closed yet
    assert fw.collect(FakeAPI(), tmp_path, just_before)["added"] == []
    assert fw.collect(FakeAPI(), tmp_path, fw.START + pd.Timedelta("1D"))["added"] == [fw.START.date().isoformat()]


def test_missing_15m_bar_is_incomplete_not_filled_and_retried(tmp_path):
    api = FakeAPI()
    api.drop_15m.add(day_ms(1))
    s = fw.collect(api, tmp_path, NOW)
    assert s["incomplete"] == [(fw.START + pd.Timedelta("1D")).date().isoformat()]
    rec = [r for r in fw.read_jsonl(tmp_path / "days.jsonl") if r["status"] == "INCOMPLETE"][0]
    assert "15m bars 95" in rec["reasons"][0] and "close" not in rec
    api.drop_15m.clear()                                     # the provider fills it later: the next run records it
    s2 = fw.collect(api, tmp_path, NOW)
    assert s2["added"] == [(fw.START + pd.Timedelta("1D")).date().isoformat()]


def test_funding_events_must_match_the_8h_schedule(tmp_path):
    api = FakeAPI()
    api.funding_override[day_ms(0)] = [(3, "0.0001"), (8 * 3_600_000, "0.0001")]           # one event missing
    api.funding_override[day_ms(1)] = [(3, "0.0001"), (8 * 3_600_000, "nan"), (16 * 3_600_000, "0.0001")]
    s = fw.collect(api, tmp_path, NOW)
    assert s["incomplete"][:2] == [(fw.START + pd.Timedelta(f"{i}D")).date().isoformat() for i in (0, 1)]
    recs = {r["day"]: r for r in fw.read_jsonl(tmp_path / "days.jsonl")}
    assert "funding events" in recs[fw.START.date().isoformat()]["reasons"][0]
    assert "non-finite" in recs[(fw.START + pd.Timedelta("1D")).date().isoformat()]["reasons"][0]


def test_api_failure_records_the_error_and_resumes_after_restart(tmp_path):
    api = FakeAPI()
    api.fail = ("/fapi/v1/fundingRate", 6)                   # fails during day 1
    s = fw.collect(api, tmp_path, NOW)
    assert s["error"] and s["added"] == [fw.START.date().isoformat()]
    bad = [r for r in fw.read_jsonl(tmp_path / "responses.jsonl") if r["status"] != 200]
    assert bad and bad[0]["error"] == "HTTPError 500"
    assert not (tmp_path / "run.lock").exists()             # lock released after the failure
    api.fail = None
    s2 = fw.collect(api, tmp_path, NOW)                      # "restart": continues from the files alone
    assert s2["added"] == [(fw.START + pd.Timedelta(f"{i}D")).date().isoformat() for i in (1, 2, 3)]


def test_a_running_lock_blocks_and_a_stale_lock_is_cleared(tmp_path):
    (tmp_path / "run.lock").write_text("123")
    with pytest.raises(FileExistsError):
        fw.collect(FakeAPI(), tmp_path, NOW)
    old = time.time() - fw.LOCK_STALE_S - 10
    os.utime(tmp_path / "run.lock", (old, old))
    assert len(fw.collect(FakeAPI(), tmp_path, NOW)["added"]) == 4


def test_revision_is_appended_and_the_original_kept(tmp_path):
    api = FakeAPI()
    fw.collect(api, tmp_path, NOW)
    api.bump = 0.5
    s = fw.collect(api, tmp_path, NOW)
    assert len(s["revisions"]) == fw.REVISION_DAYS
    days = fw.complete_days(tmp_path)
    assert days[fw.START.date().isoformat()]["close"] == float(FakeAPI().m15(day_ms(0))[-1][4])   # original kept
    revs = [r for r in fw.read_jsonl(tmp_path / "days.jsonl") if r["kind"] == "revision"]
    assert revs and "close" in revs[0]["fields"]


def test_a_truncated_last_line_is_ignored(tmp_path):
    fw.collect(FakeAPI(), tmp_path, NOW)
    with (tmp_path / "days.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"kind": "day", "day": "20')                 # crash in the middle of a write
    assert len(fw.complete_days(tmp_path)) == 4


def test_paper_ledger_uses_complete_days_and_halts_at_a_gap(tmp_path):
    api = FakeAPI()
    api.drop_15m.add(day_ms(2))
    fw.collect(api, tmp_path, NOW)
    days = fw.complete_days(tmp_path)
    hist = pd.Series(100 * np.exp(np.cumsum(np.resize([0.03, -0.03], 120))),
                     index=pd.date_range(fw.START - pd.Timedelta("120D"), periods=120, freq="D", tz="UTC"))
    led, halted = fw.paper_ledger(days, hist)
    assert len(led) == 2 and halted == (fw.START + pd.Timedelta("2D")).date().isoformat()
    assert (led.label == "SIMULATED PAPER - NOT A TRADE").all()
    assert (led["benchmark_0.79:weight"] == 0.79).all() and (led["h1r:weight"] <= 1.0).all()
    assert led["h1r:funding_events"].tolist() == [3, 3]


def test_a_record_after_a_truncated_line_is_not_lost(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text('{"a": 1}\n{"kind": "da', encoding="utf-8")
    fw._append(p, {"b": 2})
    assert fw.read_jsonl(p) == [{"a": 1}, {"b": 2}]


def test_funding_interval_is_read_from_the_events_not_hard_coded(tmp_path):
    api = FakeAPI()
    four_h = [(h * 3_600_000 + 2, "0.00002") for h in range(0, 24, 4)]
    api.funding_override[day_ms(0)] = four_h                                       # exchange moved to 4 h
    api.funding_override[day_ms(1)] = four_h[:3] + four_h[4:]                      # 4 h with one event missing
    api.funding_override[day_ms(2)] = [(3, "0.0001"), (16 * 3_600_000, "0.0001")]  # 8 h with 08:00 missing
    s = fw.collect(api, tmp_path, NOW)
    d = [(fw.START + pd.Timedelta(f"{i}D")).date().isoformat() for i in range(4)]
    assert s["added"] == [d[0], d[3]] and s["incomplete"] == [d[1], d[2]]
    recs = {r["day"]: r for r in fw.read_jsonl(tmp_path / "days.jsonl")}
    assert recs[d[0]]["funding_interval_h"] == 4 and recs[d[3]]["funding_interval_h"] == 8
