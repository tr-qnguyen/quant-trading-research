"""Findings of the volatility review 2026-12-09 (research/notes/volatility_summary_20261209.md), reported to the lead.
The GOLD finding is fixed; the HAR floor is not (lab/signals/volatility.py is pinned by the article 16 freeze)."""
import numpy as np
import pandas as pd
import pytest

from lab.live import presession as p


# Fixed 2026-12-09 in presession.sigma_path (failing output: research/logs/gold_sigma_weekend_before_fix_20261209.txt)
def test_gold_sigma_on_a_weekend_is_the_forecast_for_the_coming_monday_session():
    # Article 15 E.3 (method C) scores complete sessions only: Monday = Sat + Sun + Mon. Read on Sunday (closed UTC
    # days up to Saturday) or on Monday before its close (up to Sunday), the next observation is still that Monday
    # session, whose forecast is known at Friday's close.
    idx = pd.date_range("2025-01-06", "2026-11-29", freq="D", tz="UTC")            # ends on a Sunday
    close = pd.Series(100 * np.exp(np.cumsum(np.random.default_rng(7).normal(0, 0.01, len(idx)))), index=idx)
    friday = p.sigma_path(close.loc[:"2026-11-27"], "GOLD")
    sunday = p.sigma_path(close, "GOLD")
    assert friday.index[-1] == pd.Timestamp("2026-11-30", tz="UTC")                   # Monday session (works today)
    assert sunday.index[-1] == pd.Timestamp("2026-11-30", tz="UTC")                   # fails: Tuesday 12-01
    assert np.isclose(sunday.iloc[-1], friday.iloc[-1])


# Fixed 2026-12-14: the floor uses RV before the refit day only (xfail marker removed on purpose).
def test_har_forecast_floor_uses_no_future_data():
    from lab.signals import volatility
    idx = pd.date_range("2022-01-01", periods=1000, freq="D")
    rng = np.random.default_rng(3)
    rv = pd.Series(np.r_[1e-6 * (1 + 0.1 * rng.random(500)), 1e-3 * (1 + 0.1 * rng.random(500))], index=idx)
    short, full = volatility.har_forecast(rv.iloc[:500]), volatility.har_forecast(rv)
    assert np.allclose(short.dropna(), full.reindex(short.dropna().index))
