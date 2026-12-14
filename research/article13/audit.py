"""Independent correctness audit of article 13 layer 1 (owner asked 2026-12-07). Re-derives signals and trade exits
with plain loops, separate from lab/ code, and compares them with the logged trials. Prints mismatches only; no
performance numbers are computed here, so this is not a trial.
Run: python -m research.article13.audit
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import load
from lab.signals import momentum
from lab.validation.lookahead import assert_no_lookahead

ROOT = Path(__file__).parents[1]


def naive_direction(close, L, M, S, VS, method, long_filter, window=3):
    c = close.to_numpy()
    out = np.zeros(len(c))
    sgn = lambda t, n: np.sign(c[t] / c[t - n] - 1) if t - n >= 0 else np.nan
    for t in range(len(c)):
        d = sgn(t, M)
        if np.isnan(d) or d == 0:
            continue
        if method == "A":
            ok = sgn(t, S) == d and sgn(t, VS) == d
        else:
            ok = any(sgn(t - k, S) == -d for k in range(window + 1) if t - k >= 0) and sgn(t, VS) == d
        if long_filter:
            ok = ok and sgn(t, L) == d
        out[t] = d if ok else 0
    return out


def check_signals():
    for name in ("BTCUSDT_last_1d", "NDX_1d", "SPX_1d"):
        close = load(name).close
        for method, lf in (("B", True), ("B", False), ("A", True), ("A", False)):
            cfg = dict(momentum.MTF_CFG, method=method, long_filter=lf)
            lib = momentum.mtf_direction(close, cfg).to_numpy()
            ref = naive_direction(close, 130, 65, 14, 2, method, lf)
            bad = int((lib != ref).sum())
            print(f"signal {name} {method}{'+L' if lf else ''}: {int((ref != 0).sum())} signal days, mismatches {bad}")


def check_index_trades(tid, name):
    """Walk every NQ/ES trade bar by bar: no stop / TP event may happen before the logged exit, and the exit bar must
    contain the logged event."""
    bars = load(name)
    tr = pd.read_parquet(ROOT / "trades" / f"{tid}_trades.parquet")
    errors = 0
    for t in tr.itertuples():
        seg = bars[(bars.index >= t.entry_time) & (bars.index <= t.exit_time)]
        d = t.side
        stop_hit = (seg.low <= t.stop) if d == 1 else (seg.high >= t.stop)
        tp_hit = (seg.high >= t.tp + 0.25) if d == 1 else (seg.low <= t.tp - 0.25)
        gap_tp = (d * (seg.open - t.tp) >= 0) & (seg.index > t.entry_time)
        first = (stop_hit | tp_hit | gap_tp)
        if t.exit_reason == "end":
            errors += int(first.any())
            continue
        if not first.any() or first.idxmax() != t.exit_time:
            errors += 1
    print(f"trades {tid} ({name}): {len(tr)} trades, exit mismatches {errors}")


def check_btc_trades(tid):
    """Same check on M15 bars: stop by mark low/high, TP by last high/low."""
    last, mark = load("BTCUSDT_last_15m"), load("BTCUSDT_mark_15m").reindex(load("BTCUSDT_last_15m").index)
    tr = pd.read_parquet(ROOT / "trades" / f"{tid}_trades.parquet")
    errors, entry_err = 0, 0
    for t in tr.itertuples():
        entry_err += int(t.entry_time.tz_convert("America/New_York").strftime("%H:%M") != "09:30")
        sl = slice(t.entry_time, t.exit_time)
        ml, mh = mark.low[sl].fillna(last.low[sl]), mark.high[sl].fillna(last.high[sl])
        stop_hit = (ml <= t.stop) if t.side == 1 else (mh >= t.stop)
        tp_hit = (last.high[sl] >= t.tp) if t.side == 1 else (last.low[sl] <= t.tp)
        first = stop_hit | tp_hit
        if t.exit_reason != "end" and (not first.any() or first.idxmax() != t.exit_time):
            errors += 1
    print(f"trades {tid} (BTC): {len(tr)} trades, exit mismatches {errors}, entries not at 09:30 NY {entry_err}")


def check_lookahead_real_data():
    d1, h4 = load("BTCUSDT_last_1d"), load("BTCUSDT_last_4h")
    fn = lambda b: momentum.mtf_setups(b["d1"], pd.Timedelta("1D"), b["h4"], pd.Timedelta("4h")).assign(
        time=lambda x: x.time - pd.Timedelta("1D"))
    cuts = [d1.index[i] for i in range(200, len(d1), 97)]
    assert_no_lookahead(fn, {"d1": d1, "h4": h4}, cuts, time_col="time")
    print(f"look-ahead on real BTC data: {len(cuts)} cuts, no decision changed")


if __name__ == "__main__":
    check_signals()
    log = pd.read_csv(ROOT / "trials.csv")
    log = log[log.strategy == "mtf_momentum"]
    for tid, p in zip(log.trial_id, log.params):
        m = json.loads(p)["market"]
        check_btc_trades(tid) if m == "BTC" else check_index_trades(tid, {"NQ": "NDX_1d", "ES": "SPX_1d"}[m])
    check_lookahead_real_data()
