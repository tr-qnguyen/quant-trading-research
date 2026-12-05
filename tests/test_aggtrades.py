import zipfile

import numpy as np
import pandas as pd
import pytest

from lab.data import aggtrades as ag

HEADER = "agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker"


def zip_trades(tmp_path, trades, header=True):
    lines = ([HEADER] if header else []) + [f"{i},{p},{q},{i},{i},{t},{'false' if buy else 'true'}"
                                            for i, (p, q, t, buy) in enumerate(trades)]
    path = tmp_path / "t.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("t.csv", "\n".join(lines) + "\n")
    return path


@pytest.mark.parametrize("header", [True, False])
def test_month_features_footprint_and_bubbles(tmp_path, header):
    step = np.log1p(ag.CFG["row_bps"] / 1e4)
    k0 = int(np.floor(np.log(100) / step))
    price = lambda k: float(np.exp((k0 + k + 0.5) * step))      # middle of footprint row k
    t0 = 1704067200000                                           # 2024-01-01 00:00 UTC
    trades = [(price(k), 1.0, t0 + k, False) for k in range(6)]  # one unit sold on every row
    trades += [(price(k), q, t0 + 100 + k, True) for k, q in zip(range(1, 6), [1, 10, 10, 10, 1])]
    trades += [(price(0), 2.0, t0 + 15 * 60 * 1000, True)]       # next bar
    path = zip_trades(tmp_path, trades, header)
    imb = ag.imbalance_counts(path, 4.0)
    assert imb.imb_buy_rows.tolist() == [3, 0] and imb.imb_sell_rows.tolist() == [0, 0]
    assert ag.imbalance_counts(path, 11.0).imb_buy_rows.tolist() == [0, 0]   # 10:1 is below 1100%
    f, q = ag.month_features(path, threshold=5.0)
    b = f.iloc[0]
    assert f.index[0] == pd.Timestamp("2024-01-01", tz="UTC") and len(f) == 2
    assert b.volume == 38 and b.taker_buy_volume == 32
    assert b.big_buy == 30 and b.big_sell == 0
    # rows 2..4: buy 10 vs 1 sold one row below, above the bar's average row (38 / 6) -> one stack
    assert b.stack_buy_low == pytest.approx(np.exp((k0 + 2) * step))
    assert b.stack_buy_high == pytest.approx(np.exp((k0 + 5) * step))
    assert np.isnan(b.stack_sell_low) and np.isnan(f.iloc[1].stack_buy_low)


def test_periods_stop_before_holdout():
    p = ag.periods()
    assert p[0] == "2021-01" and p[-3] == "2025-11" and p[-1] == "2025-12-02"
