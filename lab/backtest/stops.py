"""Daily backtest of a direction signal traded with a fixed-risk stop (research/article12/design.md).

Decisions at the close of day t are executed at the open of day t+1. A trade's size is set once, at entry:
notional = risk × equity / stop distance (capped at max_lev × equity), where stop distance = stop_sigma × the
volatility forecast for the entry day. Units then stay fixed until exit. Financing / funding for a night is charged
on the position held into the next open, valued at the previous close.

Perpetual funding (BTC) has events during the day as well (08:00 / 16:00 UTC): `split_funding` separates the events
settled before the open's execution (paid by the overnight position, carry_long / carry_short) from those after it
(carry_long_intraday / carry_short_intraday, paid by the position held after the open's entries and exits, valued
at the open). A position stopped out intraday is charged that day's intraday events: daily bars do not show whether
the stop came before or after 08:00 / 16:00 (stated convention, research/h1r/h1r_funding_engine_audit.md).
"""
import numpy as np
import pandas as pd

CFG = {"risk": 0.02, "stop_sigma": 3.0, "max_lev": 3.0}
# SPEC section 4: a stop fills at trigger (or gapped open) + adverse slippage max(frac x price, range x bar range),
# the daily-bar analogue of engine.py max(0.02 %, 0.1 x ATR). NO_SLIP = the convention of trials T00098-T00100 and
# T00298 (fill exactly at the stop): pass it only to reproduce those trials.
STOP_SLIP = {"frac": 0.0002, "range": 0.1}
NO_SLIP = {"frac": 0.0, "range": 0.0}


def split_funding(funding, index, exec_delay="1min"):
    """Per-day sums of funding rates (index = daily bars): (settled before open + exec_delay, settled after it)."""
    if str(funding.index.tz) != "UTC" or funding.index.has_duplicates or funding.rate.isna().any():
        raise ValueError("funding must have a UTC index without duplicates and no missing rate")
    if not pd.Timedelta(0) <= pd.Timedelta(exec_delay) < pd.Timedelta("1h"):
        raise ValueError(f"exec_delay {exec_delay} must be in [0, 1h)")
    day = funding.index.floor("D")
    early = funding.index < day + pd.Timedelta(exec_delay)
    sums = [funding.rate[m].groupby(day[m]).sum().reindex(index).fillna(0.0) for m in (early, ~early)]
    return sums[0], sums[1]


def run_risk_stops(bars, direction, sigma_next, cost_rate, carry_long, carry_short, trigger=None, cfg=CFG,
                   carry_long_intraday=0.0, carry_short_intraday=0.0, stop_slip=STOP_SLIP):
    """bars: daily OHLC. direction[t] in {-1, 0, 1} and sigma_next[t] (daily σ forecast for day t+1) are known at the
    close of t. carry_long / carry_short[t]: cost per unit notional for holding into day t's open (positive = pay).
    trigger: OHLC used for the intraday stop check (e.g. mark price); defaults to bars.
    Returns (daily results, trades)."""
    trig = bars if trigger is None else trigger.reindex(bars.index)
    o, h, l, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    th, tl = trig.high.to_numpy(float), trig.low.to_numpy(float)
    d_sig = direction.reindex(bars.index).to_numpy(float)
    sig = sigma_next.reindex(bars.index).to_numpy(float)
    cl, cs, cli, csi = (np.asarray(pd.Series(x, index=bars.index) if np.isscalar(x) else x.reindex(bars.index), float)
                        for x in (carry_long, carry_short, carry_long_intraday, carry_short_intraday))
    n = len(bars)
    eq, q, stop = 1.0, 0.0, np.nan
    pending = None                      # (side, sigma) to open at the next open; side 0 = only close
    rows, trades, tr = [], [], None

    def stop_slip_at(price, i):
        return max(stop_slip["frac"] * price, stop_slip["range"] * (h[i] - l[i]))

    def close_trade(price, i, reason, slip=0.0):
        """price = reference (stop or open); the fill is slip worse. Returns fee + slippage cost."""
        nonlocal q, tr
        fill = price - np.sign(q) * slip
        fee, slip_cost = abs(q) * fill * cost_rate, abs(q) * slip
        tr.update(exit=bars.index[i], exit_price=fill, reason=reason)
        tr["pnl"] += q * (fill - tr["mark"]) - fee
        tr["R"] = tr["pnl"] / tr["risk_amount"]
        trades.append(tr)
        q, tr = 0.0, None
        return fee + slip_cost

    for i in range(n):
        start = eq
        gross = cost = carry = 0.0
        if i > 0 and q != 0:
            carry = abs(q) * c[i - 1] * (cl[i] if q > 0 else cs[i])
            gross += q * (o[i] - c[i - 1])
            tr["pnl"] += q * (o[i] - c[i - 1]) - carry
            tr["mark"] = o[i]
        # open: a gap through the stop, then the decided exit / entry
        if q != 0 and ((q > 0 and o[i] <= stop) or (q < 0 and o[i] >= stop)):
            cost += close_trade(o[i], i, "stop", stop_slip_at(o[i], i))
            pending = None if pending is None or pending[0] == 0 else pending
        if pending is not None:
            side, s = pending
            if q != 0:
                cost += close_trade(o[i], i, "signal")
            if side != 0:
                dist = cfg["stop_sigma"] * s
                notional = min(cfg["risk"] * eq / dist, cfg["max_lev"] * eq)
                q = side * notional / o[i]
                stop = o[i] * (1 - side * dist)
                fee = notional * cost_rate
                cost += fee
                tr = {"side": side, "entry": bars.index[i], "entry_price": o[i], "stop": stop, "notional_x": notional / eq,
                      "risk_amount": cfg["risk"] * eq, "pnl": -fee, "mark": o[i]}
            pending = None
        if q != 0:                                  # funding settled after the open: position held after the open
            day_carry = abs(q) * o[i] * (cli[i] if q > 0 else csi[i])
            carry += day_carry
            tr["pnl"] -= day_carry
        # intraday stop, then the close
        if q != 0 and ((q > 0 and tl[i] <= stop) or (q < 0 and th[i] >= stop)):
            gross += q * (stop - o[i])
            tr["mark"] = o[i]
            cost += close_trade(stop, i, "stop", stop_slip_at(stop, i))
        elif q != 0:
            gross += q * (c[i] - o[i])
            tr["pnl"] += q * (c[i] - o[i])
            tr["mark"] = c[i]
        eq = start + gross - cost - carry
        rows.append((bars.index[i], eq, gross / start, cost / start, carry / start, abs(q) * c[i] / eq if q else 0.0))
        # decision at the close (no same-day re-entry after a stop: the earliest new entry is tomorrow's open)
        want = 0 if np.isnan(d_sig[i]) else int(np.sign(d_sig[i]))
        side_now = int(np.sign(q))
        if np.isnan(sig[i]):
            want = 0
        if side_now != 0 and want != side_now:
            pending = (want, sig[i])
        elif side_now == 0 and want != 0:
            pending = (want, sig[i])
    if tr is not None:
        tr.update(exit=pd.NaT, reason="open", R=tr["pnl"] / tr["risk_amount"])
        trades.append(tr)
    res = pd.DataFrame(rows, columns=["time", "equity", "gross", "cost", "carry", "leverage"]).set_index("time")
    res["net"] = res.equity.pct_change().fillna(res.equity.iloc[0] - 1)
    return res, pd.DataFrame(trades).drop(columns=["mark"], errors="ignore")
