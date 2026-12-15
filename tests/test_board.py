"""Market State Board page (lab/live/board.py)."""
import re
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from lab.live import board

LIVE = {"clock_offset_ms": 200, "funding_rate": 0.0001, "funding_interval_h": 8.0, "step": 0.001, "min_qty": 0.001,
        "min_notional": 50.0}


@pytest.fixture(scope="module")
def bars():
    idx = pd.date_range("2022-01-01", periods=600 * 96, freq="15min", tz="UTC")
    r = np.random.default_rng(5).normal(0, 0.002, len(idx))
    c = 30000 * np.exp(np.cumsum(r))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.001, "low": np.minimum(o, c) * 0.999, "close": c}, index=idx)


@pytest.fixture(scope="module")
def result(bars):
    now = bars.index[-200] + pd.Timedelta("20min")
    return now, board.compute(bars, now, LIVE, n_paths=500, check_paths=100)


def test_board_uses_only_bars_closed_before_now(bars, result):
    now, d = result
    assert d["data_ok"] and d["last_bar"] == bars.index[-200]
    future = bars.copy()
    future.loc[future.index > d["last_bar"], ["open", "high", "low", "close"]] *= 3
    d2 = board.compute(future, now, LIVE, n_paths=500, check_paths=100)
    assert d2["vol"] == d["vol"] and d2["momentum"] == d["momentum"] and d2["fan"] == d["fan"]


def test_fan_quantiles_are_ordered_and_start_at_the_close(result):
    _, d = result
    q = np.array(d["fan"]["q"])
    assert np.allclose(q[0], d["close"]) and (np.diff(q[1:], axis=1) >= 0).all()
    assert all(0 <= x["up"] <= 1 for t in d["touch"].values() for x in t.values())


def test_bad_data_shows_no_number(bars):
    now = bars.index[-1] + pd.Timedelta("20min")
    d = board.compute(bars.drop(bars.index[-500]), now, LIVE)
    page = board.render(d)
    assert not d["data_ok"] and "NO NUMBERS SHOWN" in page and "missing" in page and "<script>" not in page


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_page_script_is_valid_javascript(result, tmp_path):
    _, d = result
    page = board.render(d)
    assert "Model checks" in page and "LONG</option>" in page and "Expected move by horizon" in page
    js = tmp_path / "page.js"
    js.write_text(re.search(r"<script>(.*)</script>", page, re.S).group(1), encoding="utf-8")
    assert subprocess.run(["node", "--check", str(js)], capture_output=True).returncode == 0


def test_upcoming_events_convert_new_york_time_with_daylight_saving():
    now = pd.Timestamp("2027-01-10", tz="UTC")
    ev = board.upcoming_events(now, days=7)
    cpi = [e for e in ev if e["event"] == "CPI"][0]
    assert cpi["utc"] == pd.Timestamp("2027-01-13 13:30", tz="UTC")             # 08:30 New York in winter (UTC-5)
    summer = board.upcoming_events(pd.Timestamp("2027-06-08", tz="UTC"), days=3)
    assert {(e["event"], e["utc"].hour, e["utc"].minute) for e in summer} == {("FOMC", 18, 0), ("CPI", 12, 30)}


def test_cross_asset_correlation_and_beta_on_known_data():
    idx = pd.date_range("2026-01-01", periods=120 * 96, freq="15min", tz="UTC")
    rng = np.random.default_rng(2)
    q = rng.normal(0, 0.01, 120)
    btc = 2 * q + rng.normal(0, 0.001, 120)
    g = rng.normal(0, 0.01, 120)
    daily = pd.date_range("2026-01-01", periods=120, freq="D", tz="UTC")
    to15 = lambda r: pd.Series(np.exp(np.cumsum(r)), index=daily).reindex(idx, method="ffill")
    out = board.cross_asset({"BTC": to15(btc), "QQQ": to15(q), "GOLD": to15(g)}, idx[-1] + pd.Timedelta("1D"))
    assert out[90]["beta_btc_on_qqq"] == pytest.approx(2.0, abs=0.05)
    assert out[90]["corr"]["BTC-QQQ"] > 0.99 and abs(out[90]["corr"]["BTC-GOLD"]) < 0.3


def test_short_history_profile_starts_after_min_history():
    from lab.live import state
    idx = pd.date_range("2026-01-10", periods=150 * 96, freq="15min", tz="UTC")
    r = pd.Series(np.random.default_rng(1).normal(0, 0.002, len(idx)), index=idx)
    assert min(state.monthly_tables(r, min_history="90D")) == pd.Timestamp("2026-05-01", tz="UTC")
    assert state.monthly_tables(r) == {}                                       # BTC default: a full 365 days


def test_btc_sigma_uses_har_dvol_when_fresh_and_falls_back_when_stale():
    idx = pd.date_range("2022-01-01", periods=800 * 96, freq="15min", tz="UTC")
    rng = np.random.default_rng(6)
    c = 30000 * np.exp(np.cumsum(rng.normal(0, 0.002, len(idx))))
    o = np.r_[c[0], c[:-1]]
    bars = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.001, "low": np.minimum(o, c) * 0.999, "close": c}, index=idx)
    now = idx[-1] + pd.Timedelta("20min")
    h = pd.date_range(idx[0], now - pd.Timedelta("1h"), freq="h", tz="UTC")
    dvol = pd.DataFrame({"close": 50 + rng.normal(0, 2, len(h))}, index=h)
    d = board.compute(bars, now, LIVE, n_paths=200, check_paths=20, dvol=dvol)
    assert d["data_ok"] and d["sigma_model"] == "HAR + DVOL"
    assert all(np.isfinite(x["sigma"]) and x["sigma"] > 0 for x in d["vol"].values())
    assert d["vol"]["24h"]["sigma"] == pytest.approx(0.002 * np.sqrt(96), rel=0.25)
    old = board.compute(bars, now, LIVE, n_paths=200, check_paths=20, dvol=dvol[dvol.index < now - pd.Timedelta("1D")])
    assert old["sigma_model"] == "seasonal EWMA" and old["notes"] and old["vol"]["24h"]["sigma"] != d["vol"]["24h"]["sigma"]


def test_example_paths_start_at_the_close_and_follow_their_quantile_order(result):
    _, d = result
    paths = d["fan"]["paths"]
    assert len(paths) == 5 and all(len(p) == board.FAN_HOURS + 1 and p[0] == d["close"] for p in paths)
    ends = [np.mean(p[-24:]) for p in paths]
    assert ends == sorted(ends)


def _derivs_db(path, liq_ms, sync_ms, status="ok"):
    from lab.data import derivs_collector as dc
    db = dc.connect_db(path)
    if liq_ms is not None:
        db.execute("INSERT INTO liquidations (recv_ms, raw) VALUES (?, 'x')", (liq_ms,))
    db.execute("INSERT INTO sync_log VALUES (?,?,?,?,?,?,?,?)", (sync_ms, sync_ms, "oi_5m", "XAUUSDT", status, 0, 1, ""))
    db.commit()
    db.close()


def test_collector_status_line_flags_silent_stream_failed_sync_and_missing_db(tmp_path):
    now = pd.Timestamp("2026-12-15 10:00", tz="UTC")
    ms = int(now.timestamp() * 1000)
    _derivs_db(tmp_path / "a.sqlite", ms - 2 * 60_000, ms - 3_600_000)
    text, ok = board.collector_status(now, tmp_path / "a.sqlite")
    assert ok and "last event 2 min ago" in text and "not the full feed" in text and "all ok" in text
    _derivs_db(tmp_path / "b.sqlite", ms - 40 * 60_000, ms - 3_600_000)
    text, ok = board.collector_status(now, tmp_path / "b.sqlite")
    assert not ok and "stream not running" in text
    _derivs_db(tmp_path / "c.sqlite", ms, ms - 3_600_000, status="empty")
    text, ok = board.collector_status(now, tmp_path / "c.sqlite")
    assert not ok and "oi_5m XAUUSDT empty" in text
    _derivs_db(tmp_path / "d.sqlite", ms, ms - 30 * 3_600_000)
    assert board.collector_status(now, tmp_path / "d.sqlite")[1] is False
    assert board.collector_status(now, tmp_path / "none.sqlite")[1] is False


def test_page_carries_build_time_for_the_browser_stale_check_and_no_status_tag(result):
    _, d = result
    page = board.render(d, ctx=None)
    assert f"data-built='{int(d['now'].timestamp() * 1000)}'" in page and "classList.add('stale')" in page
    assert "class='status" not in page


def test_each_asset_shows_data_and_collector_status_times_model_and_tail_warning(result):
    _, d = result
    h = {"status": "DEGRADED", "oi_5m": {"status": "HEALTHY", "why": "fresh", "last_success_ms": 0, "last_data_ms": 0},
         "funding": {"status": "HEALTHY", "why": "fresh", "last_success_ms": 0, "last_data_ms": 0},
         "liquidations": {"status": "DEGRADED", "why": "stream down 60 min", "heartbeat_ms": 0}}
    btc = board.render(d, ctx={"now": d["now"], "events": [], "health": {"BTCUSDT": h}}, key="BTC")
    for text in ("Data quality", "Actual data time", "Collector", "open interest <b class=''>HEALTHY</b>",
                 "liquidations <b class='g-amber'>DEGRADED</b>", board.MODEL_VERSION, "horizons 1h–120h",
                 "3σ drop within 3–5 days"):
        assert text in btc
    qqq = board.render(d, asset=board.ASSETS["QQQ"], key="QQQ", ctx={"now": d["now"], "events": [], "health": {"QQQUSDT": {"status": "INVALID", "why": "collector database not found"}}})
    assert "not tested for this asset" in qqq and "collector database not found" in qqq


def test_no_reference_price_degrades_with_a_note_but_numbers_stay(result):
    _, d = result
    assert d["gate"]["status"] == "DEGRADED"                  # LIVE has no mark_price
    page = board.render(d)
    assert d["data_ok"] and "Data quality DEGRADED" in page and "not checked" in page and "<script>" in page


def test_gate_blocks_numbers_for_stale_or_unsupported_data(bars):
    stale = board.compute(bars, bars.index[-1] + pd.Timedelta("3h"), LIVE)
    page = board.render(stale)
    assert not stale["data_ok"] and stale["gate"]["status"] == "STALE" and "<b class='g-red'>STALE</b>" in page
    other = {**board.ASSETS["BTC"], "symbol": "ETHUSDT"}
    d = board.compute(bars, bars.index[-1] + pd.Timedelta("20min"), LIVE, asset=other)
    assert not d["data_ok"] and any("instrument_support" in p for p in d["problems"])


def test_pages_open_in_an_edge_app_window_or_fall_back_to_the_default_browser(tmp_path):
    from lab.live import window
    page, edge = tmp_path / "latest_BTC.html", tmp_path / "msedge.exe"
    page.write_text("x")
    calls = []
    assert window.open_page(page, edges=[tmp_path / "none.exe"], popen=calls.append, startfile=calls.append) == "default"
    assert calls == [page]
    edge.write_text("")
    assert window.open_page(page, edges=[edge], popen=calls.append, startfile=calls.append) == "edge-app"
    assert calls[-1] == [str(edge), f"--app={page.resolve().as_uri()}", "--window-size=1400,900"]


def test_update_price_button_shows_the_live_binance_price(result, tmp_path):
    _, d = result
    page = board.render(d)
    assert "id='refresh'" in page and '"symbol": "BTCUSDT"' in page
    script = re.search(r"<script>(.*?)</script>", page, re.S).group(1)          # the board script, not the age check
    harness = """
const els = {};
const node = id => (els[id] = els[id] || { textContent: "", innerHTML: "", addEventListener() {} });
globalThis.document = { getElementById: id => (id === "refresh" || id === "livepx") ? node(id) : null,
                        querySelectorAll: () => [], addEventListener() {},
                        body: { dataset: { built: String(Date.now()) }, classList: { add() {} } } };
globalThis.setInterval = () => 0;                                   // the page-age timer would keep node running
globalThis.fetch = url => Promise.resolve({ json: () => Promise.resolve(url.includes("ticker/price")
  ? { price: String(B.close * 1.01), time: 0 } : { markPrice: String(B.close) }) });
""" + script + """
setTimeout(() => { console.log(els.livepx.innerHTML); }, 50);
"""
    js = tmp_path / "live.js"
    js.write_text(harness, encoding="utf-8")
    out = subprocess.run(["node", str(js)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "live <b>" in out.stdout and "1.00%" in out.stdout and "from the last build" in out.stdout


def test_board_icon_is_drawn_in_every_size_and_used_as_the_page_favicon(tmp_path):
    from PIL import Image
    from lab.live import icon
    ico = icon.main(tmp_path)
    assert set(Image.open(ico).info["sizes"]) == set(icon.SIZES)
    assert "rel='icon'" in board._page("<p>x</p>", "")
