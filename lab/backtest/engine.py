"""Backtest engine for setups on BTCUSDT perpetual M15 bars (SPEC section 4).

A setup row (signal_time, side, stop, tp) is decided at the close of bar `signal_time` and filled at the open of
the next bar. Each trade ends only at take-profit, stop, liquidation or the end of data (rulebook section 7).

Execution model:
- Entry: market at next open + slippage, taker fee.
- Size from risk: qty = risk_frac × equity / |fill − stop|. Margin = margin_per_risk × risk amount (owner's example:
  10$ margin for 2$ risk), so leverage = notional / margin is an output, capped by max_leverage.
- Isolated liquidation (tier 1): long when margin + qty·(P − fill) = mmr·qty·P -> P = (fill − margin/qty)/(1 − mmr);
  short P = (fill + margin/qty)/(1 + mmr). Triggered by the mark price. A trade whose liquidation price is not at
  least liq_buffer_atr × ATR beyond the stop is rejected.
- Stop: triggered by `stop_trigger` price (mark by default), filled on last price at the stop, or at the open if
  the bar opens beyond it, minus slippage max(slip_stop_frac × price, slip_stop_atr × ATR). Taker fee.
- Take-profit: limit at tp (or at a better open), maker fee, no slippage.
- Same-bar ambiguity: worst case stop/liquidation before take-profit, and the trade is flagged `ambiguous`.
  Liquidation vs stop is not ambiguous: the liquidation price lies beyond the stop, so a continuous mark path
  meets the stop first. Liquidation is taken only when the bar's mark opens beyond it (gap) or the stop did not
  trigger (stop_trigger = last while the mark spikes).
- Funding: at every real funding_time with entry_time + exec_delay <= funding_time < close of the exit bar,
  cash -= side × rate × qty × mark price. exec_delay (default 1 min): the entry order is sent only after the signal
  bar has closed, so a funding stamped at the entry bar's open (00/08/16 UTC + a few ms) is settled before the fill.
  An exit inside the exit bar (or at its gapped open) is treated as after that bar's funding (stated convention). Missing funding mark price -> open of the mark M15 bar containing it.
- A bar with no mark data triggers stops and liquidation on last price; counted in `mark_missing_bars`.
"""
import numpy as np
import pandas as pd

from lab.signals.structure import atr

BAR = pd.Timedelta("15min")
ENGINE_VERSION = "0.3.0"  # 0.2.0: liquidation only on a mark gap or untriggered stop; 0.3.0: tp = NaN -> tp from fill
BASE_CFG = {
    "initial_equity": 1000.0,
    "risk_frac": 0.02,           # rulebook 8: 2% and 3%
    "max_open": 1,               # rulebook 8: 1 and 3
    "margin_per_risk": 5.0,
    "max_leverage": 125.0,
    "mmr": 0.004,                # BTCUSDT tier-1 maintenance margin rate, UNVERIFIED (SPEC section 9)
    "liq_buffer_atr": 1.0,
    "fee_taker": 0.0005,         # standard tier, owner 2026-12-04
    "fee_maker": 0.0002,
    "slip_entry": 0.0001,
    "slip_stop_frac": 0.0002,
    "slip_stop_atr": 0.1,
    "atr_n": 14,
    "stop_trigger": "mark",      # mark | last
    "tp_rr": 2.0,                # used only when a setup has tp = NaN (article 13)
}
TRADE_COLUMNS = ["signal_time", "side", "entry_time", "entry_ref", "entry_fill", "stop", "tp", "qty", "risk_amount",
                 "margin", "leverage", "liq_price", "exit_time", "exit_reason", "exit_ref", "exit_fill", "fees",
                 "funding", "gross_pnl", "net_pnl", "gross_r", "net_r", "ambiguous", "mark_missing_bars",
                 "equity_before"]


def _first_event(d, k, stop, tp, liq, trig_low, trig_high, liq_low, liq_high, high, low, chunk=4096):
    """First bar j >= k where liquidation, stop or take-profit is touched. Returns (j, liq_hit, stop_hit, tp_hit)
    or (None, ...) if nothing happens before the data ends."""
    n = len(high)
    for a in range(k, n, chunk):
        b = min(a + chunk, n)
        if d == 1:
            liq_hit, stop_hit, tp_hit = liq_low[a:b] <= liq, trig_low[a:b] <= stop, high[a:b] >= tp
        else:
            liq_hit, stop_hit, tp_hit = liq_high[a:b] >= liq, trig_high[a:b] >= stop, low[a:b] <= tp
        hit = liq_hit | stop_hit | tp_hit
        if hit.any():
            i = int(np.argmax(hit))
            return a + i, bool(liq_hit[i]), bool(stop_hit[i]), bool(tp_hit[i])
    return None, False, False, False


def _funding_rates(funding, mark):
    """Funding rows as (int64 ns times, rate, mark price); missing mark price -> open of the mark bar containing it."""
    if funding is None or funding.empty:
        return np.array([], np.int64), np.array([]), np.array([])
    t = funding.index.as_unit("ns").asi8
    mp = funding["mark_price"].to_numpy(float).copy()
    missing = np.isnan(mp)
    if missing.any():
        pos = mark.index.as_unit("ns").asi8.searchsorted(t[missing], side="right") - 1
        mp[missing] = np.where(pos >= 0, mark.open.to_numpy()[np.clip(pos, 0, None)], np.nan)
    return t, funding["rate"].to_numpy(float), mp


def run_backtest(setups, last, mark, funding, cfg):
    """setups: DataFrame with signal_time, side, stop, tp. last / mark: M15 OHLC (UTC open time), mark is reindexed
    onto last. funding: index funding_time, columns rate, mark_price.
    Returns (trades, skipped): skipped lists every setup not traded, with the reason.
    """
    idx = last.index
    n = len(idx)
    o, h, l, c = (last[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    mk = mark.reindex(idx)
    m_open, m_high, m_low = (mk[k].to_numpy(float) for k in ("open", "high", "low"))
    no_mark = np.isnan(m_low) | np.isnan(m_high)
    liq_low, liq_high = np.where(no_mark, l, m_low), np.where(no_mark, h, m_high)
    liq_open = np.where(np.isnan(m_open), o, m_open)
    trig_low, trig_high = (liq_low, liq_high) if cfg["stop_trigger"] == "mark" else (l, h)
    a = atr(last, cfg["atr_n"]).to_numpy()
    f_time, f_rate, f_mark = _funding_rates(funding, mark)
    idx_ns = idx.as_unit("ns").asi8
    delay = pd.Timedelta(cfg.get("exec_delay", "1min"))
    if not pd.Timedelta(0) <= delay < BAR:
        raise ValueError(f"exec_delay {delay} must be in [0, {BAR})")

    trades, skipped = [], []
    open_until, open_margin = [], []          # exit bar and margin of trades already taken
    closed = []                                # (exit bar, net pnl)
    for s in setups.sort_values("signal_time").itertuples():
        d, stop, tp = int(s.side), float(s.stop), float(s.tp)
        t = idx.get_indexer([pd.Timestamp(s.signal_time)])[0]

        def skip(reason):
            skipped.append((s.signal_time, d, reason))

        if t < 0:
            skip("signal_time_not_a_bar")
            continue
        k = t + 1
        if k >= n:
            skip("no_next_bar")
            continue
        busy = [i for i, e in enumerate(open_until) if e >= k]
        if len(busy) >= cfg["max_open"]:
            skip("max_open")
            continue
        equity = cfg["initial_equity"] + sum(p for e, p in closed if e < k)
        entry_ref = o[k]
        fill = entry_ref * (1 + d * cfg["slip_entry"])
        if np.isnan(tp):
            # tp from the fill: net R:R = (reward - cost) / (risk + cost) = tp_rr, cost = estimated round trip
            cost = (2 * cfg["fee_taker"] + cfg["slip_entry"] + cfg["slip_stop_frac"]) * fill
            tp = fill + d * (cfg["tp_rr"] * (abs(fill - stop) + cost) + cost)
        if d * (fill - stop) <= 0 or d * (tp - fill) <= 0:
            skip("stop_or_tp_beyond_fill")
            continue
        if np.isnan(a[t]):
            skip("atr_warmup")
            continue
        risk = cfg["risk_frac"] * equity
        qty = risk / abs(fill - stop)
        margin = cfg["margin_per_risk"] * risk
        leverage = qty * fill / margin
        liq = (fill - margin / qty) / (1 - cfg["mmr"]) if d == 1 else (fill + margin / qty) / (1 + cfg["mmr"])
        if d * (stop - liq) < cfg["liq_buffer_atr"] * a[t]:
            skip("liq_buffer")
            continue
        if leverage > cfg["max_leverage"]:
            skip("max_leverage")
            continue
        if sum(open_margin[i] for i in busy) + margin > equity:
            skip("insufficient_margin")
            continue

        j, liq_hit, stop_hit, tp_hit = _first_event(d, k, stop, tp, liq, trig_low, trig_high, liq_low, liq_high, h, l)
        fee_in = cfg["fee_taker"] * qty * fill
        if j is None:
            j, reason, exit_ref = n - 1, "end", c[n - 1]
            exit_fill, fee_rate = exit_ref * (1 - d * cfg["slip_entry"]), cfg["fee_taker"]
        elif liq_hit and (not stop_hit or d * (liq - liq_open[j]) >= 0):
            reason, exit_ref, exit_fill, fee_rate = "liquidation", liq, liq, 0.0
        elif stop_hit:
            exit_ref = o[j] if d * (o[j] - stop) <= 0 else stop
            slip = max(cfg["slip_stop_frac"] * exit_ref, cfg["slip_stop_atr"] * np.nan_to_num(a[j - 1]))
            reason, exit_fill, fee_rate = "stop", exit_ref - d * slip, cfg["fee_taker"]
        else:
            exit_ref = o[j] if d * (o[j] - tp) >= 0 else tp
            reason, exit_fill, fee_rate = "tp", exit_ref, cfg["fee_maker"]

        held = (f_time >= idx_ns[k] + delay.value) & (f_time < idx_ns[j] + BAR.value)
        funding_pnl = -d * float(np.sum(f_rate[held] * qty * f_mark[held]))
        fees = fee_in + fee_rate * qty * exit_fill
        gross = d * qty * (exit_ref - entry_ref)
        if reason == "liquidation":
            net = -margin - fee_in + funding_pnl     # isolated: the whole position margin is lost
        else:
            net = d * qty * (exit_fill - fill) - fees + funding_pnl
        trades.append((s.signal_time, d, idx[k], entry_ref, fill, stop, tp, qty, risk, margin, leverage, liq,
                       idx[j], reason, exit_ref, exit_fill, fees, funding_pnl, gross, net, gross / risk, net / risk,
                       tp_hit and (stop_hit or liq_hit), int(no_mark[k:j + 1].sum()), equity))
        open_until.append(j)
        open_margin.append(margin)
        closed.append((j, net))

    return (pd.DataFrame(trades, columns=TRADE_COLUMNS),
            pd.DataFrame(skipped, columns=["signal_time", "side", "reason"]))
