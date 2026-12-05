import numpy as np
import pandas as pd
import pytest

from lab.backtest import daily
from lab.signals import momentum
from lab.validation import evaluate

UTC = "UTC"


def days(n, start="2024-01-01"):
    return pd.date_range(start, periods=n, freq="D", tz=UTC)


def test_tsmom_signal_average_of_signs():
    close = pd.Series([100, 110, 105, 120, 90.0], index=days(5))
    s = momentum.tsmom_signal(close, [1, 3])
    # day 3: +1 over 1 day (105 -> 120), +1 over 3 days (100 -> 120); day 4: −1 and −1 (110 -> 90)
    assert s.iloc[3] == 1 and s.iloc[4] == -1 and np.isnan(s.iloc[2])
    assert momentum.tsmom_signal(pd.Series([100, 110, 105, 99.0], index=days(4)), [1, 3]).iloc[3] == -1


def test_target_weights_use_next_day_forecast_and_cap():
    close = pd.Series(np.linspace(100, 200, 10), index=days(10))
    var = pd.Series(0.02 ** 2, index=close.index)
    var.iloc[5] = 1e-8                                    # tiny forecast for day 5 -> weight on day 4 capped
    w = momentum.target_weights(close, var, dict(momentum.CFG, lookbacks=[2]))
    assert w.iloc[3] == pytest.approx(0.40 / np.sqrt(365) / 0.02)
    assert w.iloc[4] == 2.0 and np.isnan(w.iloc[-1])      # last day: no forecast for tomorrow yet


def test_run_daily_hand_computed():
    idx = days(3)
    d = pd.DataFrame({"open": [100, 100, 110.0], "high": [101, 112, 111.0], "low": [99, 95, 99.0],
                      "close": [100, 110, 99.0]}, index=idx)
    w = pd.Series([1.0, -0.5, 0.0], index=idx)            # decided at each close, held the next day
    fund = pd.DataFrame({"rate": [0.001, 0.002]}, index=pd.DatetimeIndex([idx[1] + pd.Timedelta("8h"),
                                                                       idx[2] + pd.Timedelta("16h")]))
    out = daily.run_daily(d, w, fund, idx[1])
    # day 1: hold 1.0, +10%, cost 1.0 × 0.0006, funding 1.0 × 0.001
    assert out.net.iloc[0] == pytest.approx(0.10 - 0.0006 - 0.001)
    # day 2: hold −0.5, −10% move -> +5%, traded 1.5, funding −0.5 × 0.002 (shorts receive)
    assert out.net.iloc[1] == pytest.approx(-0.5 * (99 / 110 - 1) - 1.5 * 0.0006 + 0.5 * 0.002)
    assert out.worst_intraday.iloc[1] == pytest.approx(-0.5 * (111 / 110 - 1)) and not out.liquidated.any()
    with pytest.raises(ValueError):
        daily.run_daily(d, w, fund, idx[0])               # no weight decided before day 0


def test_summary_and_paired_bootstrap():
    r = pd.Series([0.01, -0.005] * 200, index=days(400))
    s = daily.summary(r)
    assert s["Sharpe"] > 0 and s["max DD"] == pytest.approx(-0.005)
    idx = evaluate.block_indices(400, 20, 50, 0)
    assert idx.shape == (50, 400) and idx.max() < 400
    assert evaluate.sharpe(r.to_numpy()) == pytest.approx(s["Sharpe"])
