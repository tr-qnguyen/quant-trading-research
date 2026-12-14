import numpy as np
import pandas as pd
import pytest

from lab.data.store import PROCESSED, load
from lab.live import daily
from lab.signals import momentum, volatility


@pytest.mark.skipif(not (PROCESSED / "SPX_1d.parquet").exists(), reason="no data")
def test_live_decision_matches_backtest_inputs():
    """The live signal and stop size on a past day equal the backtest's (article 12) for that day."""
    full = load("SPX_1d")
    cut = full.index.get_loc(full.index[full.index < pd.Timestamp("2024-06-03", tz="UTC")][-1])
    b = full.iloc[:cut + 1][["open", "high", "low", "close"]]
    row, *_ = daily.decide(b, "S&P 500", 1000, 0.02)
    var, _ = volatility.garch_forecast(volatility.daily_returns(full))
    sigma_bt = np.sqrt(var.reindex(full.index).shift(-1)).iloc[cut]
    sig_bt = np.sign(momentum.tsmom_signal(full.close, [20, 60, 120])).iloc[cut]
    assert row["sigma_day"] == pytest.approx(sigma_bt)
    assert row["signal"] == {1: "LONG", -1: "SHORT", 0: "FLAT"}[int(sig_bt)]


def test_retired_daily_signals_do_not_run():
    import subprocess, sys
    out = subprocess.run([sys.executable, "-m", "lab.live.daily"], capture_output=True, text=True, timeout=120)
    assert out.returncode != 0 and "RETIRED" in out.stderr
