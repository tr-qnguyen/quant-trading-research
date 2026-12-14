import numpy as np
import pandas as pd

from lab.live import checks, presession as p

UTC = "UTC"


def bars(start, n, freq="15min", seed=0):
    idx = pd.date_range(start, periods=n, freq=freq, tz=UTC)
    c = pd.Series(100 + np.cumsum(np.random.default_rng(seed).normal(0, 0.5, n)), index=idx)
    return pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 10.0})


def test_closed_bars_use_provider_time_not_local_clock():
    m = bars("2026-12-07 17:00", 3)                                  # opens 17:00, 17:15, 17:30
    data_time = pd.Timestamp("2026-12-07 17:41:09", tz=UTC)           # Yahoo lags 10 min behind 17:51
    closed, dropped = checks.closed_bars(m, "15min", data_time)
    assert list(closed.index.strftime("%H:%M")) == ["17:00", "17:15"] and len(dropped) == 1


def test_live_row_removed_but_other_off_grid_row_is_reported():
    m = bars("2026-12-07 17:00", 3)
    live = pd.Timestamp("2026-12-07 17:41:09", tz=UTC)
    m.loc[live] = m.iloc[-1]
    out, n = checks.drop_live_row(m, live, "15min")
    assert n == 1 and live not in out.index
    shifted = out.copy()
    shifted.index = shifted.index + pd.Timedelta("7min")              # whole series off grid: time-zone shift
    fatal, _ = checks.frame_problems(shifted, "15min")
    assert any(f.startswith("off_grid") for f in fatal)


def test_duplicates_nan_and_bad_ohlc_are_fatal():
    m = bars("2026-12-07", 4)
    dup = pd.concat([m, m.iloc[[1]]]).sort_index()
    assert any(f.startswith("duplicate") for f in checks.frame_problems(dup, "15min")[0])
    bad = m.copy()
    bad.iloc[2, bad.columns.get_loc("high")] = bad.close.iloc[2] - 5
    assert any(f.startswith("invalid_ohlc") for f in checks.frame_problems(bad, "15min")[0])
    nan = m.copy()
    nan.iloc[1, 0] = np.nan
    assert any(f.startswith("missing_value") for f in checks.frame_problems(nan, "15min")[0])


def test_cme_schedule_and_missing_bars():
    ny = "America/New_York"
    assert not checks.cme_open(pd.Timestamp("2026-12-05 12:00", tz=ny))[0]          # Saturday
    assert not checks.cme_open(pd.Timestamp("2026-12-07 17:30", tz=ny))[0]          # daily halt
    assert checks.cme_open(pd.Timestamp("2026-12-06 18:00", tz=ny))[0]              # Sunday open
    start, end = pd.Timestamp("2026-12-07 16:00", tz=ny), pd.Timestamp("2026-12-07 19:00", tz=ny)
    assert len(checks.expected_opens(start, end, "15min", "cme")) == 8              # 16:00-17:00 and 18:00-19:00
    idx = checks.expected_opens(start, end, "15min", "cme").delete(2)
    assert len(checks.missing_bars(idx, start, end, "15min", "cme")) == 1


def test_freshness_states():
    now = pd.Timestamp("2026-12-07 17:51", tz=UTC)
    assert checks.freshness(now, now - pd.Timedelta("10min"), now - pd.Timedelta("20min"), True, 45)[0] == checks.VALID
    assert checks.freshness(now, now - pd.Timedelta("20min"), now - pd.Timedelta("30min"), True, 45)[0] == checks.WARNING
    assert checks.freshness(now, now - pd.Timedelta("90min"), now - pd.Timedelta("95min"), True, 45)[0] == checks.STALE
    assert checks.freshness(now, now - pd.Timedelta("1D"), now - pd.Timedelta("25h"), False, 45)[0] == checks.CLOSED


def test_daily_gap_and_staleness_fail_closed():
    idx = pd.date_range("2026-06-01", "2026-12-04", freq="B", tz="America/New_York") + pd.Timedelta(hours=9.5)
    idx = idx[~pd.Index(idx.date).isin(list(checks.NYSE_HOLIDAYS))]
    c = np.linspace(100, 120, len(idx))
    d = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c}, index=idx.tz_convert(UTC))
    now = pd.Timestamp("2026-12-07 15:00", tz=UTC)                    # Monday 10:00 New York
    assert p._daily_block(d, now, "NQ", 100)[0] == checks.VALID
    holed = d.drop(d.index[-10])
    st, why = p._daily_block(holed, now, "NQ", 100)
    assert st == checks.INSUFFICIENT and "missing" in why
    st, _ = p._daily_block(d.iloc[:-1], now, "NQ", 100)               # Friday bar absent -> not up to date
    assert st == checks.STALE
    assert p._daily_block(d, now, "NQ", 500)[0] == checks.INSUFFICIENT


def test_quarterly_contracts_and_expiry_day():
    assert p.third_friday(2026, 12) == pd.Timestamp("2026-12-18") and p.third_friday(2027, 3) == pd.Timestamp("2027-03-19")
    c = p.quarterly_contracts(pd.Timestamp("2026-12-07"), "MNQ")
    assert [x["code"] for x in c] == ["MNQZ26", "MNQH27"] and c[0]["ticker"] == "MNQZ26.CME"
    assert [x["code"] for x in p.quarterly_contracts(pd.Timestamp("2026-12-18"), "MNQ")] == ["MNQH27", "MNQM27"]


def test_roll_uses_first_closed_crossover_and_no_future_session():
    front, nxt = p.quarterly_contracts(pd.Timestamp("2026-12-07"), "MNQ")
    days = pd.bdate_range("2026-12-01", "2026-12-11")
    vf = pd.Series([100, 100, 90, 40, 30, 80, 80, 80, 80], index=days)
    vn = pd.Series([1, 2, 50, 60, 70, 20, 20, 20, 20], index=days)         # crosses on 12-04, falls back later
    r = p.choose_contract(front, nxt, vf, vn, pd.Timestamp("2026-12-07"))
    assert r["contract"] is nxt and r["roll_session"] == pd.Timestamp("2026-12-04")
    r = p.choose_contract(front, nxt, vf, vn, pd.Timestamp("2026-12-04"))  # the 12-04 session is not closed yet
    assert r["contract"] is front
    r = p.choose_contract(front, nxt, vf[:2], vn[:2], pd.Timestamp("2026-12-10"))
    assert r["contract"] is None and r["status"] == checks.INSUFFICIENT


def test_session_volumes_only_closed_sessions():
    ny = "America/New_York"
    m = bars(pd.Timestamp("2026-12-03 18:00", tz=ny).tz_convert(UTC), 4 * 24 * 2)   # Thu 18:00 -> Sat 18:00
    m = m[checks.cme_open(m.index)]
    v = p.session_volumes(m, pd.Timestamp("2026-12-04 17:30", tz=ny).tz_convert(UTC))
    assert list(v.index) == [pd.Timestamp("2026-12-04")] and v.iloc[0] == 10.0 * 92   # 23 h x 4 bars


def test_incomplete_session_level_is_insufficient_not_older_session():
    m = bars("2026-12-05 00:00", 4 * 24 * 2 + 40)                  # to 2026-12-07 09:45 UTC
    m = m.drop(pd.Timestamp("2026-12-07 08:00", tz=UTC))          # one bar missing inside London 07:00-10:00 UTC
    now = pd.Timestamp("2026-12-07 10:30", tz=UTC)
    d1 = bars("2026-11-23", 14, "1D")
    lv, _ = p.levels(d1, m, now, 1.0, "BTC")
    london = lv[lv.level.str.startswith("London")]
    assert (london.status == checks.INSUFFICIENT).all() and london.price.isna().all()
    assert (lv[lv.level.str.startswith("Asia")].status == checks.VALID).all()


def test_stale_daily_bar_hides_pdh():
    d1 = bars("2026-11-23", 13, "1D")                              # ends 12-05; on 12-07 the 12-06 bar is missing
    lv, _ = p.levels(d1, bars("2026-12-05", 200), pd.Timestamp("2026-12-07 12:00", tz=UTC), 1.0, "BTC")
    assert (lv[lv.level.isin(["PDH", "PDL"])].status == checks.INSUFFICIENT).all()


def test_gold_session_variance_keeps_weekend_and_sums():
    idx = pd.date_range("2026-11-02", periods=15, freq="D", tz=UTC)        # Mon 2 Nov .. Mon 16 Nov
    r = np.random.default_rng(3).normal(0, 0.01, 14)
    close = pd.Series(100 * np.exp(np.r_[0, np.cumsum(r)]), index=idx)
    v, session = p.gold_sessions(close)
    rr = np.log(close).diff().dropna()
    assert np.isclose(v.sum(), (rr ** 2).sum())
    mon = pd.Timestamp("2026-11-09", tz=UTC)
    assert np.isclose(v[mon], (rr.loc["2026-11-07":"2026-11-09"] ** 2).sum())
    assert all(t.day_of_week < 5 for t in v.index)


def test_gold_sigma_is_per_session_and_btc_unchanged():
    idx = pd.date_range("2024-01-01", periods=400, freq="D", tz=UTC)
    close = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(4).normal(0, 0.01, 400))), index=idx)
    g, b = p.sigma_path(close, "GOLD"), p.sigma_path(close, "BTC")
    assert all(t.day_of_week < 5 for t in g.index) and len(b) == 400 - 1 - 30 + 1
    rr = np.log(close).diff().dropna()
    from lab.signals import volatility
    assert np.isclose(b.iloc[-1] ** 2, volatility.ewma_forecast(pd.concat([rr, pd.Series([np.nan], index=[idx[-1] + pd.Timedelta('1D')])])).iloc[-1])


def test_gjr_path_is_the_article15_estimator_and_ignores_future():
    # spec changed 2026-12-08: the dashboard runs the research estimator (monthly expanding refit), not one fit per run
    from lab.signals import volatility
    idx = pd.date_range("2020-01-01", periods=1000, freq="B", tz=UTC)
    close = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(5).normal(0, 0.01, 1000))), index=idx)
    s = p.sigma_path(close, "NQ")
    r = np.log(close).diff().dropna()
    nxt = r.index[-1] + p.NYSE_DAY
    full, _ = volatility.garch_family_forecast(pd.concat([r, pd.Series([0.0], index=[nxt])]), asym=True, min_days=750)
    assert s.index[-1] == nxt and np.allclose(s ** 2, full.reindex(s.index))
    early = p.gjr_path(r.iloc[:900], r.index[900])                 # forecast for day 900 from returns before it
    later = p.gjr_path(r, nxt)
    assert np.allclose(early, later.reindex(early.index))          # later data changes no earlier forecast
    fits = later.attrs["fits"]
    assert all(pd.Timestamp(f["train_end"]) < pd.Timestamp(f["refit_day"]) and f["n_obs"] > 750 for f in fits)


def test_old_outlier_is_not_a_warning_but_recent_one_is():
    m = bars("2026-12-01", 300)
    m.iloc[50, m.columns.get_loc("close")] *= 1.2
    m.iloc[50, m.columns.get_loc("high")] = m.close.iloc[50] + 1
    assert checks.frame_problems(m, "15min")[1] and not checks.frame_problems(m, "15min", warn_since=m.index[-10])[1]
    assert checks.frame_problems(m, "15min", warn_since=m.index[40])[1]


def test_basis_check_flags_jump():
    d = pd.bdate_range("2026-10-01", periods=25)
    cash = pd.Series(100.0, index=d)
    fut = pd.Series(101.0, index=d)
    assert checks.basis_check(fut, cash)[0] == checks.VALID
    fut.iloc[-1] = 102.0                                  # ~1% jump in basis
    assert checks.basis_check(fut, cash)[0] == checks.WARNING
    assert checks.basis_check(fut[:5], cash[:5])[0] == checks.WARNING
