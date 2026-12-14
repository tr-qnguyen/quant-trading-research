import lzma
import struct

import numpy as np
import pandas as pd
import pytest

from research.foundation import dukascopy as dk


def _bi5(records):
    raw = b"".join(struct.pack(">5if", *r) for r in records)
    return lzma.compress(raw, format=lzma.FORMAT_ALONE)


def test_decode_candles_synthetic_blob():
    month = pd.Timestamp("2024-03-01", tz="UTC")
    blob = _bi5([(0, 18_000_123, 18_010_000, 17_990_500, 18_020_000, 1.5),
                 (3600, 18_010_000, 18_005_000, 18_000_000, 18_012_250, 2.0)])
    df = dk.decode_candles(blob, month, point=1000)
    assert list(df.index) == [month, month + pd.Timedelta(hours=1)]
    assert df.iloc[0][["open", "close", "low", "high"]].tolist() == pytest.approx([18000.123, 18010.0, 17990.5, 18020.0])
    assert df.iloc[1]["volume"] == pytest.approx(2.0)
    assert dk.decode_candles(b"", month).empty


def test_decode_rejects_truncated_blob():
    with pytest.raises(ValueError):
        dk.decode_candles(lzma.compress(b"\x00" * 23, format=lzma.FORMAT_ALONE), pd.Timestamp("2024-03-01", tz="UTC"))


def test_drop_unclosed_bars():
    idx = pd.date_range("2026-11-30 20:00", periods=3, freq="h", tz="UTC", name="open_time")
    df = pd.DataFrame({"close": [1.0, 2.0, 3.0]}, index=idx)
    out = dk.closed_at(df, pd.Timestamp("2026-11-30 22:30", tz="UTC"))
    assert list(out["close"]) == [1.0, 2.0]  # the 22:00 bar closes at 23:00, after the fetch


def _hourly(start, end, value=lambda t: 100.0):
    idx = pd.date_range(start, end, freq="h", tz="UTC", name="open_time")
    v = np.array([value(t) for t in idx])
    return pd.DataFrame({"open": v, "high": v + 1, "low": v - 1, "close": v, "volume": 1.0}, index=idx)


def test_daily_close_is_last_bar_before_1600_new_york_across_dst():
    # 2024-03-08 (EST, UTC-5) and 2024-03-11 (EDT, UTC-4): 16:00 NY = 21:00 and 20:00 UTC
    h = _hourly("2024-03-08 00:00", "2024-03-11 23:00", value=lambda t: t.hour + 100 * t.day)
    d = dk.daily_from_hourly(h)
    winter = d.loc[pd.Timestamp("2024-03-08 21:00", tz="UTC")]
    summer = d.loc[pd.Timestamp("2024-03-11 20:00", tz="UTC")]
    assert winter["close"] == 820  # close of the bar 20:00-21:00 UTC = 15:00-16:00 EST
    assert summer["close"] == 1119  # close of the bar 19:00-20:00 UTC = 15:00-16:00 EDT
    assert winter["open"] == 814  # open of the 09:00 NY bar (14:00 UTC)


def test_daily_has_no_look_ahead_and_no_fill():
    h = _hourly("2024-03-11 00:00", "2024-03-12 23:00")
    base = dk.daily_from_hourly(h)
    changed = h.copy()
    after_close = changed.index >= pd.Timestamp("2024-03-11 20:00", tz="UTC")  # bars after 16:00 NY
    changed.loc[after_close & (changed.index.date == pd.Timestamp("2024-03-11").date()), ["high", "close"]] = 999.0
    out = dk.daily_from_hourly(changed)
    t = pd.Timestamp("2024-03-11 20:00", tz="UTC")
    pd.testing.assert_series_equal(base.loc[t], out.loc[t])
    # missing 15:00 NY bar -> no row for that day (never filled from another bar)
    gap = h.drop(pd.Timestamp("2024-03-12 19:00", tz="UTC"))
    assert pd.Timestamp("2024-03-12 20:00", tz="UTC") not in dk.daily_from_hourly(gap).index


def test_load_hourly_drops_only_provider_fill(tmp_path):
    month = pd.Timestamp("2016-06-01", tz="UTC")
    rel = dk.month_path("USATECHIDXUSD", "BID", month)
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_bytes(_bi5([(0, 100_000, 100_000, 100_000, 100_000, 0.0),      # first bar: kept
                                       (3600, 100_000, 100_000, 100_000, 100_000, 0.0),   # fill: dropped
                                       (7200, 101_000, 101_000, 101_000, 101_000, 0.0),   # new price, volume 0: kept
                                       (10800, 101_000, 102_000, 100_500, 102_500, 3.0),
                                       (14400, 102_000, 102_000, 102_000, 102_000, 0.0)]))  # open at fetch: dropped
    pd.DataFrame([{"fetch_start_utc": "2016-06-01T04:30:00+00:00", "symbol": "USATECHIDXUSD", "side": "BID",
                   "month": "2016-06", "file": rel, "http_status": 200, "bytes": 1}]).to_csv(
        tmp_path / "manifest.csv", index=False)
    h = dk.load_hourly("USATECHIDXUSD", "BID", raw=tmp_path)
    assert [t.hour for t in h.index] == [0, 2, 3]
    assert h.attrs["provider_filled_hours_dropped"] == 1


def test_download_survives_read_timeout(tmp_path):
    from research.foundation import dukascopy as dk
    calls = []

    def flaky(url):
        calls.append(url)
        if len(calls) == 1:
            raise TimeoutError("The read operation timed out")
        return b""

    dk.download(symbols=("XAUUSD",), sides=("BID",), first="2020-01", last="2020-01", raw=tmp_path, delay=0, fetch=flaky)
    assert len(calls) == 2  # retried after the timeout
    assert "200" in (tmp_path / "manifest.csv").read_text()


def test_gold_audit_contiguous_run():
    from research.gold.xauusd_audit import contiguous_start
    assert contiguous_start({"2024-01", "2025-10", "2025-11"}, "2025-11") == "2025-10"
    assert contiguous_start({"2025-10"}, "2025-11") is None


def _full_month(month):
    hours = int((month + pd.offsets.MonthBegin(1) - month) / pd.Timedelta(hours=1))
    return _bi5([(3600 * i, 100_000, 100_000, 100_000, 100_000, 1.0) for i in range(hours)])


def test_verify_blob_requires_one_record_per_hour():
    month = pd.Timestamp("2021-02-01", tz="UTC")
    assert dk.verify_blob(_full_month(month), month) is None
    assert dk.verify_blob(_bi5([(0, 1, 1, 1, 1, 1.0)]), month).startswith("records=1")
    assert dk.verify_blob(b"garbage", month).startswith("undecodable")


def test_download_logs_valid_orphan_and_never_refetches_it(tmp_path):
    month = pd.Timestamp("2021-02-01", tz="UTC")
    rel = dk.month_path("XAUUSD", "BID", month)
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_bytes(_full_month(month))  # crash happened after rename, before the manifest row
    calls = []
    dk.download(symbols=("XAUUSD",), sides=("BID",), first="2021-02", last="2021-02", raw=tmp_path, delay=0,
                fetch=lambda u: calls.append(u) or b"")
    assert calls == []
    inv = dk.inventory(tmp_path, "XAUUSD")
    assert inv["status"].tolist() == ["ok"]
    dk.download(symbols=("XAUUSD",), sides=("BID",), first="2021-02", last="2021-02", raw=tmp_path, delay=0,
                fetch=lambda u: calls.append(u) or b"")
    assert len(pd.read_csv(tmp_path / "manifest.csv")) == 1  # logged once only


def test_download_does_not_log_corrupt_orphan_as_valid(tmp_path):
    month = pd.Timestamp("2021-02-01", tz="UTC")
    rel = dk.month_path("XAUUSD", "BID", month)
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_bytes(b"")  # renamed but never flushed before a power cut
    dk.download(symbols=("XAUUSD",), sides=("BID",), first="2021-02", last="2021-02", raw=tmp_path, delay=0,
                fetch=lambda u: b"")
    m = pd.read_csv(tmp_path / "manifest.csv", dtype=str)
    assert m["http_status"].iloc[0].startswith("orphan:")
    assert (tmp_path / rel).read_bytes() == b""  # never overwritten
    assert dk.inventory(tmp_path, "XAUUSD")["status"].tolist() == ["orphan"]
    dk.download(symbols=("XAUUSD",), sides=("BID",), first="2021-02", last="2021-02", raw=tmp_path, delay=0,
                fetch=lambda u: b"")
    assert len(pd.read_csv(tmp_path / "manifest.csv")) == 1  # a bad orphan is logged once, not on every run


def test_inventory_flags_changed_file(tmp_path):
    month = pd.Timestamp("2021-02-01", tz="UTC")
    dk.download(symbols=("XAUUSD",), sides=("BID",), first="2021-02", last="2021-02", raw=tmp_path, delay=0,
                fetch=lambda u: _full_month(month))
    rel = dk.month_path("XAUUSD", "BID", month)
    assert dk.inventory(tmp_path, "XAUUSD")["status"].tolist() == ["ok"]
    (tmp_path / rel).write_bytes(_bi5([(0, 1, 1, 1, 1, 1.0)]))
    assert dk.inventory(tmp_path, "XAUUSD")["status"].tolist() == ["sha_mismatch"]


def test_second_download_on_same_folder_is_refused(tmp_path):
    import msvcrt
    with (tmp_path / "download.lock").open("a+b") as held:
        held.seek(0)
        msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        with pytest.raises(RuntimeError, match="already running"):
            dk.download(symbols=("XAUUSD",), sides=("BID",), first="2021-02", last="2021-02", raw=tmp_path,
                        delay=0, fetch=lambda u: b"")
        held.seek(0)
        msvcrt.locking(held.fileno(), msvcrt.LK_UNLCK, 1)


def test_empty_manifest_left_by_a_killed_run_is_recovered(tmp_path):
    (tmp_path / "manifest.csv").write_bytes(b"")  # killed before the header reached disk
    month = pd.Timestamp("2021-02-01", tz="UTC")
    dk.download(symbols=("XAUUSD",), sides=("BID",), first="2021-02", last="2021-02", raw=tmp_path, delay=0,
                fetch=lambda u: _full_month(month))
    assert dk.inventory(tmp_path, "XAUUSD")["status"].tolist() == ["ok"]
