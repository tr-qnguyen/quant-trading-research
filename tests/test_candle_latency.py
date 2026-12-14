from research.article15.candle_latency import closed_candles, observe


def payload(timestamps, data_time):
    n = len(timestamps)
    return {"chart": {"result": [{"meta": {"regularMarketTime": data_time}, "timestamp": timestamps,
                                  "indicators": {"quote": [{"open": [1.0] * n, "high": [2.0] * n, "low": [0.5] * n,
                                                            "close": [1.5] * n, "volume": [10] * n}]}}]}}


def test_closed_candle_needs_provider_time_past_its_close_not_local_clock():
    # bar 900 closes at 1800; provider data time 1790 -> still open even if the local clock is far later
    _, _, c = closed_candles(payload([0, 900, 1790], 1790))
    assert [x["open_s"] for x in c] == [0]                       # the off-grid live row 1790 is never a candle


def test_delay_bounds_come_from_poll_times_not_now_minus_timestamp():
    p = payload([0, 900, 1800], 1810)
    poll, ev = observe("X", prev_poll=2300, last_seen=0, payload=p, status=200, err=None, sent=2395, recv=2400,
                       interval=60)
    assert poll["data_age_s"] == 2400 - 1810
    assert len(ev) == 1 and ev[0]["candle_open_s"] == 900
    assert ev[0]["delay_upper_s"] == 2400 - 1800 and ev[0]["delay_lower_s"] == 2300 - 1800


def test_no_lower_bound_after_a_gap_or_on_first_poll():
    p = payload([0, 900, 1800], 1810)
    _, ev = observe("X", prev_poll=None, last_seen=None, payload=p, status=200, err=None, sent=0, recv=2400, interval=60)
    assert all(e["delay_lower_s"] is None and e["first_poll_after_gap"] for e in ev)
    _, ev = observe("X", prev_poll=100, last_seen=0, payload=p, status=200, err=None, sent=0, recv=2400, interval=60)
    assert ev[0]["delay_lower_s"] is None


def test_failed_request_is_recorded_without_events():
    poll, ev = observe("X", 1, 0, None, 429, "HTTPError 429", 5, 6, 60)
    assert poll["http_status"] == 429 and poll["error"] and ev == []


# ---------------------------------------------------------------- Binance USD-M (added 2026-12-08)
import pytest                                                           # noqa: E402

from research.article15 import candle_latency as cl                     # noqa: E402
from research.article15.candle_latency_report import revisions          # noqa: E402


def kline(open_s, close=1.0, vol="2.0"):
    """One /fapi/v1/klines row as Binance sends it: ms times, prices and volume as strings."""
    o = open_s * 1000
    return [o, "1.0", "2.0", "0.5", str(close), vol, o + 899_999, "0", 10, "0", "0", "0"]


def test_binance_timestamp_semantics_open_time_and_close_time():
    rows = cl.binance_rows([kline(900)])
    assert rows[0]["open_s"] == 900 and rows[0]["close_s"] == 1800 and rows[0]["c"] == 1.0
    bad = kline(900)
    bad[6] = 900_000 + 60_000                                           # close time not open + 15 min - 1 ms
    with pytest.raises(ValueError):
        cl.binance_rows([bad])


def test_binance_candle_is_closed_only_when_the_next_candle_is_served():
    rows = cl.binance_rows([kline(0), kline(900)])
    # local and server clock far past 1800: candle 900 is still the running one, the provider has not rolled over
    poll, ev = cl.binance_observe("BTCUSDT", prev_poll_srv=1700, last_seen=None, rows=rows, status=200, err=None,
                                  sent=5000, recv=5000.2, offset=0.0, rtt=0.2)
    assert [c["open_s"] for c in poll["closed_rows"]] == [0] and [e["candle_open_s"] for e in ev] == [0]


def test_binance_delay_bounds_are_in_server_time():
    rows = cl.binance_rows([kline(0), kline(900)])
    # local clock 2 s behind the server: recv 899.8 local = 901.8 server
    poll, ev = cl.binance_observe("BTCUSDT", prev_poll_srv=899.0, last_seen=None, rows=rows, status=200, err=None,
                                  sent=899.6, recv=899.8, offset=2.0, rtt=0.2)
    e = ev[0]
    assert e["candle_open_s"] == 0 and e["expected_close_s"] == 900
    assert e["delay_upper_s"] == pytest.approx(1.8) and e["delay_lower_s"] == 0.0     # prev poll before the close
    assert e["clock_uncertainty_s"] == pytest.approx(0.1)


def test_binance_missing_candles_are_reported_not_invented():
    rows = cl.binance_rows([kline(3600), kline(4500)])                 # last seen 900: 1800 and 2700 never observed
    _, ev = cl.binance_observe("BTCUSDT", prev_poll_srv=1000, last_seen=900, rows=rows, status=200, err=None,
                               sent=4600, recv=4600.1, offset=0.0, rtt=0.1)
    missed = [e for e in ev if e["kind"] == "candles_not_observed"]
    assert missed and missed[0]["candle_opens_s"] == [1800, 2700]
    first = [e for e in ev if e["kind"] == "candle_first_closed"]
    assert [e["candle_open_s"] for e in first] == [3600] and first[0]["delay_lower_s"] is None    # gap: no lower bound


def test_binance_failed_request_has_no_events():
    poll, ev = cl.binance_observe("BTCUSDT", 1, 0, None, 418, "HTTPError 418", 5, 6, 0.0, 0.1)
    assert poll["http_status"] == 418 and poll["error"] and ev == []


def test_revision_of_a_closed_binance_candle_is_detected():
    recs = []
    for t, close in ((1000, 1.0), (1001, 1.0), (1002, 1.25)):
        rows = cl.binance_rows([kline(0, close), kline(900)])
        poll, _ = cl.binance_observe("BTCUSDT", t - 1, None, rows, 200, None, t, t, 0.0, 0.1)
        recs.append(poll)
    r = revisions(recs)["BINANCE:BTCUSDT"]
    assert r["candles seen twice+"] == 1 and r["with >1 version"] == 1 and r["max close diff"] == 0.25


def test_binance_burst_is_scheduled_on_server_time_not_the_local_clock():
    # local clock 3.7 s behind the server: the poll meant for server close + 0.5 s must be sent at local close - 3.2 s
    local_now, offset = 1000.0, 3.7
    close_srv, local_times = cl.burst_schedule(local_now, offset)
    assert close_srv == 1800
    assert local_times[cl.BURST.index(0.5)] == pytest.approx(1800 + 0.5 - 3.7)
    _, no_offset = cl.burst_schedule(local_now, None)                    # clock check failed: local clock, stated
    assert no_offset[cl.BURST.index(0.5)] == pytest.approx(1800.5)
