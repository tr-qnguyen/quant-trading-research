"""XAUUSD (Dukascopy spot BID) for phase 3: 17:00 New York sessions, the data gate G1-G7
(research/gold/XAUUSD_TRIAL_DESIGN.md section 2, mechanics in research/phase3/design_xau_gate.md) and the phase-3 input.

Run the gate (data checks only, no trial): python -m research.phase3.xau
"""
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import holdout_start
from lab.signals import volatility as vol
from research.foundation import dukascopy, series
from research.gold.xauusd_audit import PLACEHOLDER_BELOW, RAW, contiguous_start, integrity

NY = "America/New_York"
OUT = Path(__file__).parent / "output" / "XAU"
FIRST, LAST = "2004-01", "2025-11"
VAL = ("2013-01-01", "2025-12-02")
BIG = 0.05


def session_dates(index_utc):
    """Session date of each hourly bar (open time): bars opening at or after 17:00 New York belong to the next day."""
    local = index_utc.tz_convert(NY)
    return pd.DatetimeIndex((local + pd.Timedelta(hours=7)).date)


def sessions(h):
    """17:00 New York session bars from hourly bars: close = last bar's close, close_time = 17:00 New York (UTC).
    Columns: close, n_bars, last_hour_ny (open hour of the last bar), rv (sum of squared hourly log returns inside the
    session; the first bar's return spans the session break), date (naive session date index)."""
    d = session_dates(h.index)
    r = hourly_returns(h)
    g = pd.DataFrame({"close": h["close"].to_numpy(), "r2": (r ** 2).to_numpy(),
                      "hour": h.index.tz_convert(NY).hour}, index=d).groupby(level=0)
    out = pd.DataFrame({"close": g["close"].last(), "n_bars": g.size(), "last_hour_ny": g["hour"].last(),
                        "rv": g["r2"].sum(min_count=1)})
    out = out[out.index.day_of_week < 5]
    out.index.name = "date"
    out["close_time"] = pd.DatetimeIndex([pd.Timestamp(x).tz_localize(NY) + pd.Timedelta(hours=17) for x in out.index]).tz_convert("UTC")
    return out


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return date(y, month, (h + l - 7 * m + 114) % 31 + 1)


def holiday(d):
    d = pd.Timestamp(d).date()
    return ((d.month == 12 and d.day in (24, 25, 26, 31)) or (d.month == 1 and d.day in (1, 2))
            or d == easter(d.year) - timedelta(days=2))


MAX_GAP = pd.Timedelta(days=4)   # longer than any weekend + holiday: a return across it spans missing data


def hourly_returns(h):
    r = np.log(h["close"]).diff()
    return r.where(h.index.to_series().diff().to_numpy() <= MAX_GAP)


def g4_moves(h, s, gc):
    """Classify every hourly |log r| > 5 % (design_xau_gate.md G4). Returns (table, session dates to blank)."""
    r = hourly_returns(h)
    sd = session_dates(h.index)
    last_of_session = pd.Series(sd).shift(-1).ne(pd.Series(sd)).to_numpy()
    rows, blank = [], set()
    for i in np.flatnonzero((r.abs() > BIG).to_numpy()):
        nxt = r.iloc[i + 1] if i + 1 < len(r) else np.nan
        day = sd[i]
        kind = "unexplained"
        if np.isfinite(nxt) and np.sign(nxt) == -np.sign(r.iloc[i]) and abs(nxt) > 0.9 * abs(r.iloc[i]):
            kind = "spike_reversal"
            if last_of_session[i]:
                blank |= {day, _next_session(s, day)}
        else:
            g = gc.get(day, np.nan)
            if np.isfinite(g) and np.sign(g) == np.sign(r.iloc[i]) and abs(g) >= 0.5 * abs(r.iloc[i]):
                kind = "cross_source_explained"
            else:
                blank |= {day, _next_session(s, day)}
        rows.append({"time_utc": str(h.index[i]), "session": str(day.date()), "ret": float(r.iloc[i]),
                     "next_ret": float(nxt) if np.isfinite(nxt) else None, "gc_ret": float(gc.get(day, np.nan)),
                     "kind": kind, "last_bar_of_session": bool(last_of_session[i])})
    return rows, {b for b in blank if b is not None}


def _next_session(s, day):
    later = s.index[s.index > day]
    return later[0] if len(later) else None


def gc_session_returns():
    gc = series.futures_daily("GC=F", cut=False)
    return pd.Series(gc["ret"].to_numpy(), index=pd.DatetimeIndex(gc.index.tz_convert(NY).date))


def gate():
    """G1-G7 on the BID history (data checks only). Returns (result dict, session frame with G4 blanks applied)."""
    inv = dukascopy.inventory(RAW, "XAUUSD")
    bid_inv = inv[(inv.side == "BID") & (inv.month >= FIRST) & (inv.month <= LAST)] if len(inv) else inv
    months = pd.period_range(FIRST, LAST, freq="M").astype(str)
    ok_months = set(bid_inv.loc[bid_inv.status == "ok", "month"])
    res = {"G1": {"months_required": len(months), "months_ok": len(ok_months & set(months)),
                  "status_counts": inv.status.value_counts().to_dict() if len(inv) else {},
                  "missing": sorted(set(months) - ok_months)[:40]}}
    res["G1"]["pass"] = res["G1"]["months_ok"] == len(months) and set(inv.status) <= {"ok"}
    start = contiguous_start(ok_months, LAST)
    res["G2"] = {"contiguous_start": start, "pass": start == FIRST}
    bid = dukascopy.load_hourly("XAUUSD", "BID", RAW)
    ask = dukascopy.load_hourly("XAUUSD", "ASK", RAW)
    bid, ask = bid[bid.close >= PLACEHOLDER_BELOW], ask[ask.close >= PLACEHOLDER_BELOW]
    cut = holdout_start()
    bid = bid[(bid.index >= pd.Timestamp(FIRST + "-01", tz="UTC")) & (bid.index < cut)]
    j = bid[["close"]].join(ask[["close"]], lsuffix="_bid", rsuffix="_ask", how="inner")
    integ = integrity(bid)
    res["G3"] = {"bid": {k: integ[k] for k in ("high_lt_low", "close_outside_range")},
                 "ask": {k: integrity(ask)[k] for k in ("high_lt_low", "close_outside_range")} if len(ask) else None,
                 "common_hours": len(j), "negative_spread": int((j.close_ask < j.close_bid).sum()),
                 "spread_median_bp": float(((j.close_ask - j.close_bid) / j.close_bid).median() * 1e4) if len(j) else None}
    res["G3"]["pass"] = (res["G3"]["bid"]["high_lt_low"] == 0 and res["G3"]["bid"]["close_outside_range"] == 0
                         and res["G3"]["negative_spread"] == 0)
    s = sessions(bid)
    gc = gc_session_returns()
    moves, blank = g4_moves(bid, s, gc)
    flagged = [m for m in moves if m["kind"] == "unexplained"]
    in_val = [m for m in flagged if VAL[0] <= m["session"] <= VAL[1]]
    res["G4"] = {"moves": moves, "flagged": len(flagged), "flagged_in_validation": len(in_val),
                 "sessions_blanked": sorted(str(b.date()) for b in blank),
                 "pass": len(flagged) == 0 or (len(flagged) <= 3 and not in_val)}
    s["ret"] = np.log(s.close).diff().where(pd.Series(s.index, index=s.index).diff() <= MAX_GAP)
    s.loc[s.index.isin(list(blank)), "ret"] = np.nan
    wk = s[~s.index.map(holiday)]
    short = (wk.n_bars < 18) | (wk.last_hour_ny != 16)   # design_xau_gate.md: missing 16:00 bar counts as short
    t = bid.index.to_series()
    dt = t.diff()
    same_session = pd.Series(session_dates(bid.index)).eq(pd.Series(session_dates(bid.index)).shift()).to_numpy()
    midweek_gap = (dt > pd.Timedelta(hours=2)).to_numpy() & same_session
    gap_sessions = set(session_dates(bid.index)[midweek_gap])
    gap_share = float(np.mean([d in gap_sessions for d in wk.index]))
    res["G5"] = {"sessions": len(wk), "short_lt18": int(short.sum()), "short_share": float(short.mean()),
                 "midweek_gap_gt2h_sessions": len(gap_sessions & set(wk.index)), "gap_share": gap_share,
                 "last_bar_not_16ny": int((wk.last_hour_ny != 16).sum()),
                 "worst_short": [str(d.date()) for d in wk.index[short][:10]]}
    res["G5"]["pass"] = res["G5"]["short_share"] <= 0.01 and gap_share <= 0.005
    both = pd.concat([s.ret.rename("xau"), gc.rename("gc")], axis=1, join="inner").dropna()
    both = both[both.index < pd.Timestamp(cut.date())]
    res["G6"] = {"common_sessions": len(both), "corr": float(both.corr().iloc[0, 1]) if len(both) > 2 else None}
    res["G6"]["pass"] = bool(res["G6"]["corr"] is not None and res["G6"]["corr"] >= 0.95)
    pre = s[s.index < pd.Timestamp(cut.date())]
    scored = int(pre.ret.notna().sum())
    first_val = int((pre.index >= pd.Timestamp(VAL[0])).sum())
    res["G7"] = {"sessions_pre_cutoff": len(pre), "valid_returns": scored,
                 "sessions_before_validation": int((pre.index < pd.Timestamp(VAL[0])).sum()),
                 "validation_sessions": first_val, "years": round(len(pre) / 252, 1)}
    res["G7"]["pass"] = scored >= 750 + 500 and res["G7"]["sessions_before_validation"] >= 750 and len(pre) >= 5 * 252
    if not res["G2"]["pass"]:   # G4-G7 are defined on the contiguous history only
        for g in ("G4", "G5", "G6", "G7"):
            res[g]["pass"] = False
            res[g]["note"] = "not evaluated: history not contiguous (G2 failed); numbers above are on fragments"
    res["all_pass"] = all(res[g]["pass"] for g in ("G1", "G2", "G3", "G4", "G5", "G6", "G7"))
    return res, s


def phase3_data():
    res, s = gate()
    if not res["all_pass"]:
        failed = [g for g in ("G1", "G2", "G3", "G4", "G5", "G6", "G7") if not res[g]["pass"]]
        raise RuntimeError(f"XAUUSD BLOCKED: data gate failed {failed}")
    cut = holdout_start()
    s = s[s.index < pd.Timestamp(cut.date())]
    df = s[["close", "ret"]].copy()
    r = df.ret.dropna()
    fc = pd.DataFrame({"RW30": vol.rw_forecast(r), "EWMA94": vol.ewma_forecast(r, 0.94), "r": r})
    gjr, params = vol.garch_family_forecast(r, asym=True, dist="normal", min_days=750)
    fc["GJR-N"] = gjr
    fc["HAR-RV"] = vol.har_forecast(s.rv.reindex(r.index), min_days=750)
    m = pd.read_csv(RAW / "manifest.csv")
    sources = [RAW / f for f in m.loc[(m.http_status.astype(str) == "200") & (m.side == "BID"), "file"]]
    return {"asset": "XAU", "instrument": "Dukascopy XAUUSD spot BID (OTC), 17:00 New York sessions; NOT XAUUSDT, NOT an XM CFD",
            "df": df, "fc": fc, "gjr_params": params, "rv_alt": s.rv.rename("RV1h"), "P": 252, "pct_window": 252,
            "oos": VAL, "sources": sources, "class": "reference evidence for gold (GC=F/GLD tested before, corr ~0.99)",
            "max_label": "PARTIAL (reference only)", "gate": {g: res[g]["pass"] for g in res if g.startswith("G")}}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    res, s = gate()
    (OUT / "gate.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "moves"})
                      for k, v in res.items()}, indent=1, default=str)[:5000])


if __name__ == "__main__":
    main()
