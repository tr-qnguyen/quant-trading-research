"""Daily stop / take-profit backtest for CME index futures sized in contracts (research/article13/design.md §5).

A setup (signal_time = close of D1 bar t, side, stop) is entered at the open of bar t+1. Results are in points
per contract and in R, R = |entry fill - stop| (the planned risk), so they do not depend on account size.

Execution model (costs are ESTIMATES, no broker specification):
- Entry: market at the open + slip_ticks ticks against us; commission per side.
- Stop rounded outward to the tick. Trigger: low <= stop (long) / high >= stop (short). Fill at the stop, or at the
  open when the bar opens beyond it, minus 1 tick + slip_stop_atr x ATR(14) of the previous bar.
- Take-profit (limit): tp = fill + d * (tp_rr * (risk + cost) + cost), cost = estimated round trip in points,
  rounded outward to the tick. Filled only when price trades tp_through_ticks beyond it (a touch is not a fill),
  or at a better open.
- Stop and take-profit possible in the same bar: stop first (worst case), flagged `ambiguous`.
- One position at a time: a setup whose entry bar is not after the exit bar of the open trade is skipped.
- Data still open at the last bar: exit at its close, reason `end`.
"""
import numpy as np
import pandas as pd

from lab.signals.structure import atr

CFG = {"tick": 0.25, "point_value": 2.0, "commission": 0.62, "slip_ticks": 1, "slip_stop_atr": 0.1,
       "tp_rr": 2.0, "tp_through_ticks": 1, "cost_mult": 1.0}
COLUMNS = ["signal_time", "side", "entry_time", "entry_ref", "entry_fill", "stop", "tp", "exit_time", "exit_reason",
           "exit_ref", "exit_fill", "cost_pts", "gross_pts", "net_pts", "gross_r", "net_r", "ambiguous"]


def _round_out(price, tick, d_away):
    """Round to the tick, away from the entry in direction d_away (+1 up, -1 down)."""
    return (np.ceil(price / tick - 1e-9) if d_away > 0 else np.floor(price / tick + 1e-9)) * tick


def run_futures_d1(setups, bars, cfg=CFG):
    """setups: signal_time (a bar index value), side, stop. bars: D1 OHLC. Returns (trades, skipped)."""
    tick, m = cfg["tick"], cfg["cost_mult"]
    comm_pts = m * cfg["commission"] / cfg["point_value"]
    slip = m * cfg["slip_ticks"] * tick
    o, h, l, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = atr(bars).to_numpy()
    idx, n = bars.index, len(bars)
    trades, skipped, busy_until = [], [], -1
    for s in setups.sort_values("signal_time").itertuples():
        d = int(s.side)
        t = idx.get_indexer([pd.Timestamp(s.signal_time)])[0]
        k = t + 1
        reason = ("signal_time_not_a_bar" if t < 0 else "no_next_bar" if k >= n else
                  "position_open" if k <= busy_until else None)
        if reason is None:
            fill = o[k] + d * slip
            stop = _round_out(float(s.stop), tick, -d)
            if d * (fill - stop) <= 0:
                reason = "stop_beyond_fill"
        if reason:
            skipped.append((s.signal_time, d, reason))
            continue
        risk = abs(fill - stop)
        cost_est = 2 * comm_pts + slip + m * tick          # commissions + entry and stop slippage
        tp = _round_out(fill + d * (cfg["tp_rr"] * (risk + cost_est) + cost_est), tick, d)
        through = cfg["tp_through_ticks"] * tick
        ambiguous = False
        for j in range(k, n):
            if j > k and d * (o[j] - stop) <= 0:
                exit_reason, exit_ref = "stop", o[j]
            elif j > k and d * (o[j] - tp) >= 0:
                exit_reason, exit_ref = "tp", o[j]
            else:
                stop_hit = (l[j] <= stop) if d == 1 else (h[j] >= stop)
                tp_hit = (h[j] >= tp + through) if d == 1 else (l[j] <= tp - through)
                if not (stop_hit or tp_hit):
                    continue
                ambiguous = stop_hit and tp_hit
                exit_reason, exit_ref = ("stop", stop) if stop_hit else ("tp", tp)
            break
        else:
            j, exit_reason, exit_ref = n - 1, "end", c[n - 1]
        if exit_reason == "stop":
            exit_fill = exit_ref - d * (m * tick + m * cfg["slip_stop_atr"] * np.nan_to_num(a[j - 1]))
        elif exit_reason == "end":
            exit_fill = exit_ref - d * slip
        else:
            exit_fill = exit_ref
        gross = d * (exit_ref - o[k])
        net = d * (exit_fill - fill) - 2 * comm_pts
        trades.append((s.signal_time, d, idx[k], o[k], fill, stop, tp, idx[j], exit_reason, exit_ref, exit_fill,
                       gross - net, gross, net, gross / risk, net / risk, ambiguous))
        busy_until = j
    return pd.DataFrame(trades, columns=COLUMNS), pd.DataFrame(skipped, columns=["signal_time", "side", "reason"])
