"""Paper-trade journal (lab/live/paper.py): fills, exits, funding and costs computed from 1m bars, by hand."""
import pandas as pd
import pytest

from lab.live import paper

T0 = pd.Timestamp("2026-12-14 12:00:30", tz="UTC")
PLAN = {"id": "P0001", "plan_utc": str(T0), "board_utc": str(T0 - pd.Timedelta("5min")), "side": "LONG", "setup": "sweep",
        "entry_type": "taker", "entry": 100.0, "stop": 98.0, "target": 104.0, "hold_hours": 1, "qty": 2.0, "risk_usd": 4.5,
        "rr_net": 1.8, "breakeven_wr": 0.36, "p_stop_first": 0.6, "stop_sigma": 1.0, "atr15": 1.0, "funding_rate": 0.0001,
        "taker": 0.0005, "maker": 0.0002, "slip_entry": 0.0001, "slip_stop_frac": 0.0002, "slip_stop_atr": 0.1,
        "state_4h": "FLAT", "state_24h": "FLAT", "state_72h": "UP", "state_14d": "FLAT", "state_65d": "DOWN", "note": "",
        "close_request_utc": float("nan")}
NO_FUNDING = pd.DataFrame({"rate": [], "mark_price": []}, index=pd.DatetimeIndex([], tz="UTC"))


def minutes(rows, start="2026-12-14 12:01"):
    idx = pd.date_range(start, periods=len(rows), freq="1min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx, dtype=float)


def test_taker_long_stopped_by_mark_with_slippage_and_fees():
    last = minutes([[100, 101, 99.5, 100.5], [100.5, 100.6, 98.5, 98.6], [98.6, 99, 97.5, 98]])
    mark = minutes([[100, 101, 99.5, 100.5], [100.5, 100.6, 98.5, 98.6], [98.6, 99, 97.9, 98]])
    r = paper.settle(PLAN, last, mark, NO_FUNDING, T0 + pd.Timedelta("2h"))
    fill, exit_ = 100 * 1.0001, 98 - max(0.0002 * 98, 0.1 * 1.0)          # mark low 97.9 <= 98 at 12:03
    fees = 2 * (0.0005 * fill + 0.0005 * exit_)
    assert r["status"] == "CLOSED" and r["exit_reason"] == "stop" and r["exit_utc"] == str(last.index[2])
    assert r["net_pnl_usd"] == pytest.approx((exit_ - fill) * 2 - fees)
    assert r["net_r"] == pytest.approx(r["net_pnl_usd"] / 4.5)
    assert r["mae_r"] == pytest.approx((97.5 - fill) * 2 / 4.5) and r["mfe_r"] == pytest.approx((101 - fill) * 2 / 4.5)


def test_stop_and_target_in_the_same_minute_counts_as_stop_and_gap_fills_at_open():
    last = minutes([[100, 100.2, 99.8, 100], [96, 105, 95, 104]])            # gaps below the stop, then spikes to target
    r = paper.settle(PLAN, last, last, NO_FUNDING, T0 + pd.Timedelta("2h"))
    assert r["exit_reason"] == "stop" and r["exit_price"] == pytest.approx(96 - max(0.0002 * 98, 0.1))


def test_limit_entry_needs_price_through_and_target_is_maker():
    p = {**PLAN, "entry_type": "maker", "entry": 99.0}
    touch_only = minutes([[100, 100.5, 99.0, 99.5]] * 3)
    assert paper.settle(p, touch_only, touch_only, NO_FUNDING, T0 + pd.Timedelta("2h"))["status"] == "NOT_FILLED"
    last = minutes([[100, 100.5, 98.9, 99.5], [99.5, 104.5, 99.4, 104]])
    r = paper.settle(p, last, last, NO_FUNDING, T0 + pd.Timedelta("2h"))
    fees = 2 * (0.0002 * 99 + 0.0002 * 104)
    assert r["exit_reason"] == "target" and r["fill_price"] == 99 and r["net_pnl_usd"] == pytest.approx(5 * 2 - fees)


def test_time_exit_with_funding_paid_by_long_and_open_while_window_runs():
    last = minutes([[100, 100.5, 99.5, 100]] * 70)
    f = pd.DataFrame({"rate": [0.0001], "mark_price": [100.0]}, index=pd.DatetimeIndex([pd.Timestamp("2026-12-14 12:30", tz="UTC")]))
    assert paper.settle(PLAN, last.iloc[:20], last.iloc[:20], f, T0 + pd.Timedelta("20min"))["status"] == "OPEN"
    r = paper.settle(PLAN, last, last, f, T0 + pd.Timedelta("2h"))
    assert r["exit_reason"] == "time" and r["exit_utc"] == "2026-12-14 13:01:00+00:00"
    assert r["funding_usd"] == pytest.approx(0.0001 * 100 * 2)
    assert r["exit_price"] == pytest.approx(100 * (1 - 0.0001))


def test_manual_close_and_add_plan_rules():
    last = minutes([[100, 100.5, 99.5, 100]] * 30)
    p = {**PLAN, "close_request_utc": "2026-12-14 12:10:20+00:00"}
    r = paper.settle(p, last, last, NO_FUNDING, T0 + pd.Timedelta("2h"))
    assert r["exit_reason"] == "manual" and r["exit_utc"] == "2026-12-14 12:11:00+00:00"
    j = paper.read(paper.ROOT / "nonexistent.csv")
    plan = {k: v for k, v in PLAN.items() if k in paper.PLAN and k != "id"}
    j = paper.add_plan(j, plan, T0 + pd.Timedelta("1min"))
    assert j.iloc[-1]["id"] == "P0001" and j.iloc[-1]["status"] == "OPEN"
    with pytest.raises(ValueError, match="within"):
        paper.add_plan(j, plan, T0 + pd.Timedelta("1h"))                # logged after the fact
    with pytest.raises(ValueError, match="refresh"):
        paper.add_plan(j, {**plan, "board_utc": str(T0 - pd.Timedelta("3h"))}, T0)


def test_score_reports_ci_and_board_calibration():
    rows = []
    for i, (reason, r) in enumerate([("stop", -1.1), ("target", 1.8), ("stop", -1.05), ("time", 0.3)]):
        rows.append({**PLAN, "id": f"P{i}", "status": "CLOSED", "exit_reason": reason, "net_r": r, "mae_r": -0.5, "mfe_r": 0.8})
    text = paper.score(pd.DataFrame(rows))
    assert "win rate 50%" in text and "stop first in fact 67%" in text and "too wide" in text


def test_account_limits_flag_the_fourth_trade_of_a_day_and_a_minus_6r_week():
    base = {**PLAN, "status": "CLOSED"}
    day = pd.DataFrame([{**base, "id": f"P{i}", "plan_utc": str(T0 + pd.Timedelta(minutes=i)), "net_r": -0.5} for i in range(3)])
    assert paper.limit_breaches(day, T0 + pd.Timedelta("1h")) == ["3 trades today (limit 3)"]
    assert paper.limit_breaches(day, T0 + pd.Timedelta("1D")) == []                      # new UTC day, same week, -1.5R
    week = pd.DataFrame([{**base, "id": f"P{i}", "plan_utc": str(T0 + pd.Timedelta(days=i)), "net_r": -2.0} for i in range(1, 4)])
    assert paper.limit_breaches(week, T0 + pd.Timedelta(days=4)) == ["-6.0 R this week (limit -6 R)"]   # T0 is a Monday
    assert paper.limit_breaches(week, T0 + pd.Timedelta(days=7)) == []                                # next ISO week
    assert paper.limit_breaches(week.iloc[:0], T0) == []
    plan = {k: v for k, v in PLAN.items() if k in paper.PLAN and k != "id"}
    j = paper.add_plan(day, plan, T0 + pd.Timedelta("1min"))
    assert j.iloc[-1]["limit_breach"] == "3 trades today (limit 3)"


def test_calibration_table_buckets_board_probability():
    rows = [{**PLAN, "id": f"P{i}", "status": "CLOSED", "exit_reason": reason, "p_stop_first": p, "net_r": 0.0}
            for i, (reason, p) in enumerate([("stop", 0.6), ("stop", 0.65), ("target", 0.6), ("target", 0.2)])]
    t = paper.calibration_table(pd.DataFrame(rows))
    assert any(l.startswith("| 0%–30% | 1 | 20% | 0%") for l in t)
    assert any(l.startswith("| 55%–70% | 3 | 62% | 67%") for l in t)
