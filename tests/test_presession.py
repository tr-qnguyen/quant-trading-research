import numpy as np
import pandas as pd

from lab.live import journal, presession
from lab.signals import entry, liquidity, momentum


def test_sigma_path_last_value_is_next_session_forecast():
    idx = pd.date_range("2024-01-01", periods=80, freq="D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.02, 80))), index=idx)
    sig = presession.sigma_path(close)
    r2 = np.log(close).diff().dropna() ** 2
    prev = sig.iloc[-2] ** 2                                   # forecast for the last day, known the day before
    assert np.isclose(sig.iloc[-1] ** 2, 0.94 * prev + 0.06 * r2.iloc[-1])
    assert sig.index[-1] == idx[-1] + pd.Timedelta("1D")


def test_momentum_panel_bias_matches_research_rule():
    idx = pd.date_range("2023-01-01", periods=300, freq="D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0.001, 0.02, 300))), index=idx)
    panel = presession.momentum_panel(close)
    want = {1: "LONG", -1: "SHORT", 0: "NONE"}[int(momentum.mtf_direction(close).iloc[-1])]   # default = B + long filter
    assert panel["bias"]["B"] == want
    assert np.isclose(panel["rows"]["mid"]["roc"], close.iloc[-1] / close.iloc[-66] - 1)


def test_closed_daily_drops_bar_still_trading():
    ny = "America/New_York"
    idx = pd.DatetimeIndex([pd.Timestamp("2026-12-03", tz=ny), pd.Timestamp("2026-12-04", tz=ny)]).tz_convert("UTC")
    d1 = pd.DataFrame({"close": [1.0, 2.0]}, index=idx)
    assert len(presession.closed_daily(d1, pd.Timestamp("2026-12-04 10:00", tz=ny), "NQ")) == 1   # Friday session open
    assert len(presession.closed_daily(d1, pd.Timestamp("2026-12-04 19:00", tz=ny), "NQ")) == 2   # next session started
    btc = pd.DataFrame({"close": [1.0, 2.0]}, index=pd.date_range("2026-12-03", periods=2, tz="UTC"))
    assert len(presession.closed_daily(btc, pd.Timestamp("2026-12-04 23:00", tz="UTC"), "BTC")) == 1


def test_journal_net_r_skips_untaken_and_open_trades():
    j = pd.DataFrame({"taken": ["Y", "Y", "N", "Y"], "net_pnl_usd": [4.0, -2.2, 9.0, np.nan],
                      "risk_usd": [2.0, 2.0, 2.0, 2.0], "followed_plan": ["Y", "N", "Y", "Y"],
                      "market": "BTC", "setup": "LB"})
    assert np.allclose(journal.net_r(j).net_r.to_list(), [2.0, -1.1])
    out, _ = journal.score(j)
    assert out["closed"] == 2 and out["taken"] == 3 and out["setups logged"] == 4


def test_ensure_template_upgrades_empty_file_but_never_one_with_rows(tmp_path):
    f = tmp_path / "j.csv"
    f.write_text("old_a,old_b\n", encoding="utf-8-sig")
    journal.ensure_template(f)
    assert f.read_text(encoding="utf-8-sig").splitlines()[0].split(",") == journal.COLUMNS
    f.write_text("old_a,old_b\n1,2\n", encoding="utf-8-sig")
    journal.ensure_template(f)
    assert f.read_text(encoding="utf-8-sig").startswith("old_a")


def test_render_puts_btc_gold_first_has_checklist_and_no_news_or_heatmap():
    now = pd.Timestamp("2026-12-07 12:00", tz="UTC")
    html = presession.render([{"market": m, "error": "x"} for m in presession.MARKETS], now)
    assert html.index(">GOLD<") < html.index(">NQ<", html.index("<div class='grid'>"))
    assert html.count("type=checkbox") == sum(len(v) for v in presession.CHECK_ITEMS.values())
    assert "localStorage" not in html and "heatmap" not in html.lower() and "<h2>News" not in html


def test_rejected_article13_bias_is_never_rendered_as_long_or_short():
    idx = pd.date_range("2023-01-01", periods=300, freq="D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(np.full(300, 0.003))), index=idx)        # clean uptrend: bias would be LONG
    m = presession.momentum_panel(close)
    assert m["bias"]["A"] == "LONG"                                                    # still computed for research
    blocks = {k: (presession.VALID, "") for k in ("price", "momentum", "volatility", "atr", "levels")}
    r = {"market": "BTC", "blocks": blocks, "momentum": m, "vol": None, "levels": None, "price": float(close.iloc[-1]),
         "sources": {}, "atr_d1": 1.0}
    panel = presession._market(r)
    assert presession.BIAS_DISABLED in panel and "LONG" not in panel and "SHORT" not in panel
    html = presession.render([r], pd.Timestamp("2026-12-14 12:00", tz="UTC"))
    overview = html.split("<h2>Overview</h2>")[1].split("</table>")[0]
    assert presession.BIAS_DISABLED in overview and "LONG" not in overview and "SHORT" not in overview


def _daily(start, n, tz="UTC"):
    idx = pd.date_range(start, periods=n, freq="D", tz=tz).tz_convert("UTC")
    high = pd.Series(np.arange(n, dtype=float) + 100, index=idx)       # strictly rising: max = last bar of the week
    return pd.DataFrame({"open": high - 1, "high": high, "low": high - 2, "close": high - 1})


def _m15(start, n, seed=0):
    idx = pd.date_range(start, periods=n, freq="15min", tz="UTC")
    c = pd.Series(100 + np.cumsum(np.random.default_rng(seed).normal(0, 1, n)), index=idx)
    return pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c})


def _level(lv, name):
    return lv.set_index("level").price.get(name)


def test_previous_week_on_monday_is_the_week_just_finished():
    d1 = _daily("2026-11-23", 14)                            # Mon 23 Nov .. Sun 6 Dec, all closed on Monday 7 Dec
    m15 = _m15("2026-12-05", 200)
    for now in (pd.Timestamp("2026-12-07 12:00", tz="UTC"), pd.Timestamp("2026-12-08 12:00", tz="UTC")):
        lv, _ = presession.levels(presession.closed_daily(d1, now, "BTC"), m15, now, 1.0, "BTC")
        week = d1.loc["2026-11-30":"2026-12-06"]
        assert _level(lv, "PWH") == week.high.max() and _level(lv, "PWL") == week.low.min()
    # same answer as the research definition (lab.signals.entry, article 14)
    wk = entry._weekly_levels(d1)
    wk = wk[wk.known_from <= pd.Timestamp("2026-12-07 12:00", tz="UTC")]
    assert wk[wk.side == 1].level.iloc[-1] == d1.loc["2026-11-30":"2026-12-06"].high.max()


def test_previous_week_futures_sunday_evening():
    ny = "America/New_York"
    d1 = _daily("2026-11-23", 12, tz=ny)                     # bars dated 00:00 New York, Mon 23 Nov .. Fri 4 Dec
    d1 = d1[d1.index.tz_convert(ny).day_of_week < 5]
    now = pd.Timestamp("2026-12-06 19:00", tz=ny).tz_convert("UTC")    # Monday session already open
    lv, _ = presession.levels(presession.closed_daily(d1, now, "NQ"), _m15("2026-12-03", 200), now, 1.0, "NQ")
    week = d1[d1.index.tz_convert(ny).normalize() >= pd.Timestamp("2026-11-30", tz=ny)]
    assert _level(lv, "PWH") == week.high.max() and _level(lv, "PWL") == week.low.min()


def test_running_session_is_not_shown_as_completed():
    m15 = _m15("2026-12-05 00:00", 4 * 24 * 2 + 32)          # up to 2026-12-07 08:00 UTC = 03:00 New York
    now = m15.index[-1] + pd.Timedelta("15min")
    lv, _ = presession.levels(_daily("2026-11-23", 14), m15, now, 1.0, "BTC")
    done = m15.loc["2026-12-06 07:00":"2026-12-06 09:45"]   # London 02:00-05:00 New York on 6 Dec
    assert _level(lv, "London H") == done.high.max() and _level(lv, "London L") == done.low.min()
    asia = m15.loc["2026-12-07 01:00":"2026-12-07 04:45"]   # Asia 20:00-00:00 New York, finished at 05:00 UTC
    assert _level(lv, "Asia H") == asia.high.max()


def _futures_daily(stamps_ny):
    """Yahoo-style futures daily bars: closed sessions stamped 00:00 New York, some 09:30 (e.g. 2026-11-27)."""
    idx = pd.DatetimeIndex([pd.Timestamp(s, tz="America/New_York") for s in stamps_ny]).tz_convert("UTC")
    high = pd.Series(np.arange(len(idx), dtype=float) + 100, index=idx)
    return pd.DataFrame({"open": high - 1, "high": high, "low": high - 2, "close": high - 1})


def _status(lv, name):
    return lv.set_index("level").status.get(name)


def test_previous_week_with_holiday_is_complete_with_four_sessions():
    # Thanksgiving week 2026 as Yahoo served it for MNQZ26: no Thursday bar, Friday stamped 09:30 New York
    d1 = _futures_daily(["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27 09:30"])
    now = pd.Timestamp("2026-11-30 08:00", tz="America/New_York").tz_convert("UTC")
    lv, _ = presession.levels(d1, _m15("2026-11-27", 300), now, 1.0, "NQ")
    assert _status(lv, "PWH") == "VALID" and _level(lv, "PWH") == d1.high.max() and _level(lv, "PWL") == d1.low.min()


def test_previous_week_missing_session_is_not_hidden_by_a_holiday_bar():
    # a bar on the holiday (no NYSE session) must not stand in for the missing Friday session
    d1 = _futures_daily(["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26"])
    now = pd.Timestamp("2026-11-30 08:00", tz="America/New_York").tz_convert("UTC")
    lv, _ = presession.levels(d1, _m15("2026-11-27", 300), now, 1.0, "NQ")
    assert _status(lv, "PWH") == "INSUFFICIENT DATA" and np.isnan(_level(lv, "PWH"))


def test_levels_on_us_dst_start_day():
    # 2027-03-14: 02:00 New York does not exist; the London session (02:00-05:00 New York) starts at 03:00 EDT
    windows = presession._session_windows("london", (2, 5), pd.Timestamp("2027-03-14 12:00", tz="UTC"))
    assert windows[0] == (pd.Timestamp("2027-03-14 07:00", tz="UTC"), pd.Timestamp("2027-03-14 09:00", tz="UTC"))
    m15 = _m15("2027-03-13 00:00", 4 * 24 * 2)
    now = pd.Timestamp("2027-03-14 12:00", tz="UTC")
    lv, _ = presession.levels(_daily("2027-02-28", 14), m15, now, 1.0, "BTC")
    done = m15.loc["2027-03-14 07:00":"2027-03-14 08:45"]
    assert _level(lv, "London H") == done.high.max() and _level(lv, "London L") == done.low.min()
    # same bars as the research definition (lab.signals.liquidity.session_levels, article 14)
    research = liquidity.session_levels(m15, "15min", {"london": (2, 5)})
    research = research[research.known_from == pd.Timestamp("2027-03-14 09:00", tz="UTC")]
    assert research[research.side == 1].level.iloc[0] == done.high.max()


def test_previous_week_futures_across_dst_start():
    # week of 2027-03-08 (EST) read on Monday 2027-03-15 (EDT), Monday session open since Sunday 18:00 EDT
    d1 = _futures_daily([f"2027-03-{d:02d}" for d in range(8, 13)])
    now = pd.Timestamp("2027-03-15 08:00", tz="America/New_York").tz_convert("UTC")
    lv, _ = presession.levels(presession.closed_daily(d1, now, "ES"), _m15("2027-03-11", 400), now, 1.0, "ES")
    assert _status(lv, "PWH") == "VALID" and _level(lv, "PWH") == d1.high.max()
    assert _status(lv, "PDH") == "VALID" and _level(lv, "PDH") == d1.high.iloc[-1]


def test_previous_week_daily_vs_15m_disagreement_is_flagged():
    # Yahoo's daily futures bar and its 15m bars disagree on some sessions (2026-11-30 MNQZ26: daily low 26768.25,
    # 15m low 26780.00). PWH / PWL come from the daily bars, so they get the same cross-check as PDH / PDL.
    ny = "America/New_York"
    m15 = _m15(pd.Timestamp("2026-11-29 18:00", tz=ny).tz_convert("UTC"), 4 * 24 * 8)
    m15["volume"] = 1.0
    now = pd.Timestamp("2026-12-07 10:00", tz=ny).tz_convert("UTC")
    m15 = m15[m15.index + pd.Timedelta("15min") <= now]
    key = (m15.index.tz_convert(ny) + pd.Timedelta(hours=6)).tz_localize(None).normalize()
    d1 = m15.groupby(key).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"))
    d1 = d1[(d1.index.day_of_week < 5) & (d1.index < "2026-12-07")]
    d1.index = d1.index.tz_localize(ny).tz_convert("UTC")
    lv, _ = presession.levels(d1, m15, now, 1.0, "NQ")
    agree = presession.daily_intraday_check(lv, d1, m15, now, "NQ")
    assert _status(agree, "PWL") == "VALID" and _status(agree, "PWH") == "VALID"
    bad = d1.copy()
    bad.iloc[1, bad.columns.get_loc("low")] = d1.low.min() - 10           # Tue 1 Dec daily low below every 15m low
    lv, _ = presession.levels(bad, m15, now, 1.0, "NQ")
    out = presession.daily_intraday_check(lv, bad, m15, now, "NQ")
    assert _status(out, "PWL") == "WARNING" and _level(out, "PWL") == bad.low.min()     # shown, never replaced
    assert _status(out, "PWH") == "VALID" and _status(out, "PDL") == "VALID"


def test_momentum_is_labelled_descriptive_not_validated():
    now = pd.Timestamp("2026-12-09 01:00", tz="UTC")
    html = presession.render([{"market": m, "error": "x"} for m in presession.MARKETS], now)
    assert "Descriptive, not validated" in html                      # overview header
    head = presession.momentum_heading({"direction": "LONG"}, "VALID")
    assert "Descriptive, not validated" in head and ">UP<" in head and "LONG" not in head   # past move, not an order side
    assert "Descriptive, not validated" in presession.momentum_heading(None, "STALE DATA")


def test_dashboard_scope_is_btc_qqq_gold_with_nq_es_archived():
    assert presession.DISPLAYED == ("BTC", "QQQ", "GOLD")
    assert {"NQ", "ES"} <= set(presession.MARKETS)  # archived, not deleted

