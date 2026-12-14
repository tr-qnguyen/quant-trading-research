import numpy as np
import pandas as pd
import pytest

from lab.data import yahoo_collect as yc

T0 = 1_796_000_400  # 2026-11-30 01:00 UTC, on the hour


def _raw(stamps, closes, symbol="NQ=F"):
    closes = list(closes)
    return {"chart": {"result": [{"meta": {"symbol": symbol}, "timestamp": stamps, "indicators": {"quote": [{
        "open": closes, "high": [None if c is None else c + 1 for c in closes],
        "low": [None if c is None else c - 1 for c in closes], "close": closes,
        "volume": [10] * len(closes)}]}}]}}


def test_parse_drops_empty_rows_and_indexes_by_utc_open_time():
    df = yc.parse_intraday(_raw([T0, T0 + 3600, T0 + 7200], [100.0, None, 102.0]))
    assert list(df.index) == [pd.Timestamp(T0, unit="s", tz="UTC"), pd.Timestamp(T0 + 7200, unit="s", tz="UTC")]
    assert df.index.name == "open_time" and str(df.index.tz) == "UTC"
    assert df.loc[df.index[1], "high"] == 103.0


def test_closed_only_drops_running_bar():
    # last stamp is Yahoo's running bar: stamped at the last trade time, not on the hour
    df = yc.parse_intraday(_raw([T0, T0 + 3600, T0 + 7200 + 1234], [1.0, 2.0, 3.0]))
    fetched = pd.Timestamp(T0 + 7200 + 1900, unit="s", tz="UTC")   # > CLOSED_MARGIN after the 2nd bar closed
    out = yc.closed_only(df, "1h", fetched)
    assert len(out) == 2
    # Yahoo futures data lag about 10 min: a bar is final only CLOSED_MARGIN after its close (counter-review 2026-12-09)
    just_closed = pd.Timestamp(T0 + 7200, unit="s", tz="UTC")
    assert len(yc.closed_only(df.iloc[:2], "1h", just_closed)) == 1
    assert len(yc.closed_only(df.iloc[:2], "1h", just_closed + yc.CLOSED_MARGIN)) == 2


def _bars(stamps, closes):
    return yc.parse_intraday(_raw(stamps, closes))


def test_merge_keeps_first_seen_and_logs_revisions():
    f1 = pd.Timestamp("2026-12-01", tz="UTC")
    f2 = pd.Timestamp("2026-12-08", tz="UTC")
    store, rev = yc.merge(None, _bars([T0, T0 + 3600], [100.0, 101.0]), f1, "a.json")
    assert rev.empty and len(store) == 2
    new = _bars([T0 + 3600, T0 + 7200], [101.5, 102.0])  # bar T0+3600 revised, T0+7200 new
    store2, rev2 = yc.merge(store, new, f2, "b.json")
    assert len(store2) == 3
    assert store2.loc[pd.Timestamp(T0 + 3600, unit="s", tz="UTC"), "close"] == 101.0  # first seen kept
    assert store2.loc[pd.Timestamp(T0 + 7200, unit="s", tz="UTC"), "first_seen_utc"] == f2
    assert len(rev2) == 1
    r = rev2.iloc[0]
    assert r["old_close"] == 101.0 and r["new_close"] == 101.5 and r["source_file"] == "b.json"
    assert store.shape[0] == 2  # input not modified


def test_merge_treats_equal_nan_as_unchanged():
    a = _bars([T0], [100.0])
    a.loc[:, "high"] = np.nan
    store, _ = yc.merge(None, a, pd.Timestamp("2026-12-01", tz="UTC"), "a")
    _, rev = yc.merge(store, a.copy(), pd.Timestamp("2026-12-02", tz="UTC"), "b")
    assert rev.empty


def test_contracts_roll_to_next_after_last_trade():
    before = yc.contracts(pd.Timestamp("2026-12-18 14:29", tz="UTC"))  # 09:29 New York on Z26 last trade day
    after = yc.contracts(pd.Timestamp("2026-12-18 14:31", tz="UTC"))
    assert before == ["NQZ26.CME", "NQH27.CME", "ESZ26.CME", "ESH27.CME", "MNQZ26.CME", "MNQH27.CME",
                      "MESZ26.CME", "MESH27.CME"]
    assert after[:2] == ["NQH27.CME", "NQM27.CME"]


def test_plan_has_unique_targets_and_1m_windows_inside_30_days():
    now = pd.Timestamp("2026-12-09 06:00", tz="UTC")
    plan = yc.plan(now)
    names = [p["file"] for p in plan]
    assert len(names) == len(set(names))
    one_min = [p for p in plan if p["interval"] == "1m" and p["symbol"] == "NQ=F"]
    assert len(one_min) == 4
    for p in one_min:
        assert p["period2"] - p["period1"] <= 8 * 86400
        assert p["period1"] >= (now - pd.Timedelta(days=30)).timestamp()


def test_pull_refuses_existing_target(tmp_path):
    now = pd.Timestamp("2026-12-09 06:00", tz="UTC")
    day = tmp_path / "20261209"
    day.mkdir()
    (day / yc.plan(now)[0]["file"]).write_text("{}")
    with pytest.raises(FileExistsError):
        yc.pull(tmp_path, now, fetch=lambda url: pytest.fail("must not download"))


def test_pull_then_merge_end_to_end(tmp_path):
    now = pd.Timestamp(T0 + 3 * 3600 + 60, unit="s", tz="UTC")
    body = _raw([T0, T0 + 3600, T0 + 3 * 3600 + 10], [1.0, 2.0, 3.0])
    import json
    yc.pull(tmp_path / "raw", now, fetch=lambda url: json.dumps(body).encode(), delay=0, clock=lambda: now,
            plan_rows=[p for p in yc.plan(now) if p["symbol"] == "NQ=F" and p["interval"] == "1h"])
    summary = yc.merge_all(tmp_path / "raw", tmp_path / "proc")
    store = pd.read_parquet(tmp_path / "proc" / "NQ=F_1h.parquet")
    assert len(store) == 2  # running bar dropped
    assert summary["NQ=F_1h"]["new_bars"] == 2
    again = yc.merge_all(tmp_path / "raw", tmp_path / "proc")  # already merged files are skipped
    assert again == {}
