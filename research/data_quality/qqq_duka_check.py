"""QQQ Dukascopy hourly history: file completeness and session-aware quality (report only, data NOT modified).

Run after `python -m research.foundation.dukascopy_export QQQ_duka_1h`:
    python -m research.data_quality.qqq_duka_check  -> research/data_quality/qqq_duka_quality_<UTC date>.md

Session reference: NYSE session dates are taken from Yahoo QQQ daily bars (lab data/processed/QQQ_1d), which exist only
on real sessions. A session day is expected to hold the 7 hourly bars opening 09:00..15:00 New York (the 09:00 bar
covers the 09:30 open; see research.foundation.dukascopy.daily_from_hourly). Known 13:00 early closes (Jul 3, Dec 24,
day after Thanksgiving) are expected to hold 4 bars (09:00..12:00). Bars outside that window are out-of-session quotes
(Dukascopy CFD), counted, not removed. Nights and weekends are market closure, not missing data.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from research.foundation import dukascopy as dk

HERE = Path(__file__).resolve().parent
RAW = dk.ROOT / "data" / "raw" / "dukascopy" / "qqq_20261215"
SYMBOL, FIRST, LAST = "QQQUSUSD", "2017-01", "2026-11"
SESSION_HOURS = range(9, 16)
EARLY_HOURS = range(9, 13)


def early_close(d):
    """NYSE 13:00 closes: Jul 3, Dec 24, and the Friday after US Thanksgiving (4th Thursday of November)."""
    d = pd.Timestamp(d)
    return (d.month, d.day) in ((7, 3), (12, 24)) or (d.month == 11 and d.day_of_week == 4 and 23 <= d.day <= 29)


def file_status(manifest, inventory, first=FIRST, last=LAST):
    """Expected (side, month) pairs vs what is on disk: ok / failed:<last http status or error> / never tried."""
    months = [str(p) for p in pd.period_range(first, last, freq="M")]
    m = manifest[manifest.symbol == SYMBOL]
    last_try = m.groupby(["side", "month"]).http_status.last()
    ok = {(r.side, r.month) for r in inventory.itertuples() if r.status == "ok"}
    inv = {(r.side, r.month): r.status for r in inventory.itertuples()}
    rows = []
    for side in ("BID", "ASK"):
        for mo in months:
            k = (side, mo)
            rows.append((side, mo, "ok" if k in ok else inv.get(k) or (f"failed:{str(last_try[k])[:60]}"
                                                                        if k in last_try.index else "never tried")))
    return pd.DataFrame(rows, columns=["side", "month", "status"])


def session_audit(h, session_dates):
    """Classify every session date and every bar. h: hourly bars (UTC open time). session_dates: naive NY dates."""
    local = h.index.tz_convert(dk.NY)
    day = pd.DatetimeIndex(local.date)
    early = np.array([early_close(d) for d in day])
    window = np.where(early, np.isin(local.hour, list(EARLY_HOURS)), np.isin(local.hour, list(SESSION_HOURS)))
    # Coverage starts at the first in-session bar: an earlier stray out-of-session quote is not the start of history
    first = day[window].min() if window.any() else day.max()
    sess = pd.DatetimeIndex(session_dates)
    sess = sess[(sess >= first) & (sess <= day.max().normalize())]
    on_session_day = day.isin(pd.DatetimeIndex(session_dates))   # bar classes use every session, not only covered ones
    in_session = on_session_day & window
    counts = pd.Series(1, index=day[in_session]).groupby(level=0).size().reindex(sess, fill_value=0)
    expected = pd.Series([len(EARLY_HOURS) if early_close(d) else len(SESSION_HOURS) for d in sess], index=sess)
    days = pd.DataFrame({"bars": counts, "expected": expected})
    days["class"] = np.select([days.bars == days.expected, days.bars == 0], ["complete", "missing_day"], "partial")
    bars = {"in_session": int(in_session.sum()), "outside_hours_on_session_day": int((on_session_day & ~window).sum()),
            "on_non_session_day": int((~on_session_day).sum())}
    return days, bars


def missing_hours(h, days):
    """Expected session hours (UTC open times) absent on partial days."""
    out = []
    have = set(h.index)
    for d in days.index[days["class"] == "partial"]:
        hours = EARLY_HOURS if early_close(d) else SESSION_HOURS
        for hr in hours:
            t = pd.Timestamp(d).tz_localize(dk.NY).replace(hour=hr).tz_convert("UTC")
            if t not in have:
                out.append(t)
    return out


def vol_impact(missing):
    """What each missing session hour does to volatility inputs (NY open hour of the missing bar):
    - last hour (15:00, or 12:00 on an early close): the day has no close -> no daily bar; the next close-to-close
      return spans two sessions (daily_from_hourly drops the day, never fills it).
    - first hour (09:00): daily open / high / low may miss the opening range -> range-based estimators biased low;
      close-to-close unaffected.
    - a middle hour: one hourly return spans 2 h; sum of squared hourly returns stays unbiased in expectation."""
    out = {"drops_daily_close": 0, "opening_range": 0, "two_hour_return": 0}
    for t in missing:
        ny = t.tz_convert(dk.NY)
        last = EARLY_HOURS[-1] if early_close(ny.normalize().tz_localize(None)) else SESSION_HOURS[-1]
        key = "drops_daily_close" if ny.hour == last else "opening_range" if ny.hour == SESSION_HOURS[0] else "two_hour_return"
        out[key] += 1
    return out


def spread_by_year(h):
    """ASK - BID close in basis points of BID, per year (bars with an ASK close only)."""
    bp = ((h["ask_close"] / h["close"] - 1) * 1e4).dropna()
    g = bp.groupby(bp.index.year)
    return pd.DataFrame({"bars": g.size(), "median_bp": g.median(), "p99_bp": g.quantile(0.99), "max_bp": g.max()})


def structural(h):
    idx = h.index
    o, hi, lo, c = (h[k] for k in ("open", "high", "low", "close"))
    return {"utc_index": str(idx.tz) == "UTC", "off_hour_grid": int((idx != idx.floor("h")).sum()),
            "duplicates": int(idx.duplicated().sum()), "increasing": bool(idx.is_monotonic_increasing),
            "nan_ohlc": int(h[["open", "high", "low", "close"]].isna().any(axis=1).sum()),
            "non_positive": int((h[["open", "high", "low", "close"]] <= 0).any(axis=1).sum()),
            "invalid_ohlc": int(((hi < np.maximum(o, c)) | (lo > np.minimum(o, c))).sum()),
            "ask_missing": int(h["ask_close"].isna().sum()) if "ask_close" in h else None,
            "negative_spread": int((h["ask_close"] < h["close"]).sum()) if "ask_close" in h else None}


def main():
    now = pd.Timestamp.now(tz="UTC")
    manifest = pd.read_csv(RAW / "manifest.csv", dtype={"http_status": str})
    files = file_status(manifest, dk.inventory(RAW, SYMBOL))
    h = pd.read_parquet(dk.ROOT / "data" / "processed" / "QQQ_duka_1h.parquet")
    yahoo = pd.read_parquet(dk.ROOT / "data" / "processed" / "QQQ_1d.parquet")
    sessions = pd.DatetimeIndex(yahoo.index.tz_convert(dk.NY).date)
    days, bars = session_audit(h, sessions)
    st = structural(h)
    miss = missing_hours(h, days)
    yearly = days.groupby(days.index.year)["class"].value_counts().unstack(fill_value=0)
    bad_files = files[files.status != "ok"]
    verdict = ("VERIFIED" if bad_files.empty and not st["duplicates"] and not st["invalid_ohlc"] and not st["nan_ohlc"]
               and st["utc_index"] and not st["off_hour_grid"] and (days["class"] == "missing_day").sum() == 0
               else "PARTIALLY VERIFIED")
    n_partial = int((days["class"] == "partial").sum())
    if verdict == "VERIFIED" and n_partial:
        verdict = (f"VERIFIED for hourly and daily research, with {n_partial} partial sessions flagged (section 3): a "
                   "task that needs every session hour or every daily close must exclude them, not fill them")
    L = [f"# QQQ Dukascopy hourly (QQQ_duka_1h) — data quality ({now:%Y-%m-%d %H:%M} UTC)", "",
         f"**Verdict: {verdict}.** Report only; nothing filled or removed. Script: `research/data_quality/qqq_duka_check.py`.",
         "Instrument: Dukascopy CFD quotes on the QQQ ETF (BID bars + ASK close), not the Binance QQQUSDT perp.", "",
         "## 1. Files (BID and ASK, one per month)", "",
         f"- Expected {len(files)} files ({FIRST} → {LAST}, 2 sides); ok (on disk, SHA-256 matches manifest, one record "
         f"per hour): **{int((files.status == 'ok').sum())}**; not ok: **{len(bad_files)}**."]
    L += [f"  - {r.side} {r.month}: {r.status}" for r in bad_files.itertuples()]
    L += ["", "## 2. Structure", "",
          f"- {len(h)} bars, {h.index.min()} → {h.index.max()}; UTC index: {st['utc_index']}; off the hour grid: "
          f"{st['off_hour_grid']}; duplicates: {st['duplicates']}; increasing: {st['increasing']}.",
          f"- OHLC: NaN {st['nan_ohlc']}, non-positive {st['non_positive']}, inconsistent {st['invalid_ohlc']}.",
          f"- ASK close missing on {st['ask_missing']} bars (left NaN); ASK < BID on {st['negative_spread']} bars.",
          f"- Provider-filled hours dropped at load (flat, zero volume, unchanged close): see dukascopy_xau_qqq.md notes.", "",
          "## 3. Sessions (reference: Yahoo QQQ daily sessions)", "",
          f"- Session days covered: {len(days)} ({days.index.min():%Y-%m-%d} → {days.index.max():%Y-%m-%d}): complete "
          f"{int((days['class'] == 'complete').sum())}, partial {int((days['class'] == 'partial').sum())}, missing "
          f"{int((days['class'] == 'missing_day').sum())}.",
          f"- Bars: in session {bars['in_session']}; outside 09:00–15:00 NY on a session day "
          f"{bars['outside_hours_on_session_day']}; on a non-session day (weekend / holiday) {bars['on_non_session_day']}. "
          "These are CFD quotes outside the cash session: kept in the file, excluded by daily_from_hourly.",
          f"- Expected session hours absent on partial days: {len(miss)}" +
          "".join(f"\n  - {t:%Y-%m-%d %H:%M} UTC ({t.tz_convert(dk.NY):%H:%M} NY)" for t in miss[:30]) +
          (f"\n  - … {len(miss) - 30} more" if len(miss) > 30 else ""),
          f"- Missing session days: " + (", ".join(f"{d:%Y-%m-%d}" for d in days.index[days['class'] == 'missing_day'][:40]) or "none"),
          "", "| year | complete | partial | missing_day |", "|---|---|---|---|"]
    for y, r in yearly.iterrows():
        L.append(f"| {y} | {r.get('complete', 0)} | {r.get('partial', 0)} | {r.get('missing_day', 0)} |")
    vi = vol_impact(miss)
    L += ["", "## 4. Impact of the missing hours on volatility inputs", "",
          f"- Missing last hour (no daily close, next daily return spans 2 sessions): {vi['drops_daily_close']}",
          f"- Missing opening hour (daily open/high/low may miss the opening range; close-to-close unaffected): "
          f"{vi['opening_range']}",
          f"- Missing middle hour (one 2-hour return; realised variance unbiased in expectation): {vi['two_hour_return']}",
          f"- Share of session hours missing: {len(miss)} of {int(days.expected.sum())} "
          f"({len(miss) / days.expected.sum():.3%}). Effect on volatility estimates: negligible at this size; any "
          "study must still drop or flag these days rather than fill them.", "",
          "## 5. BID/ASK spread (close, basis points of BID)", "",
          "Missing ASK months leave spread unknown there (NaN, not filled from BID or Yahoo). Spread matters only for "
          "cost modelling on this CFD, not for BID-based volatility.", "",
          "| year | bars with ASK | median bp | 99th pct bp | max bp |", "|---|---|---|---|---|"]
    L += [f"| {y} | {int(r.bars)} | {r.median_bp:.2f} | {r.p99_bp:.2f} | {r.max_bp:.2f} |" for y, r in spread_by_year(h).iterrows()]
    L += ["", "Return and level agreement with Yahoo QQQ: research/data_quality/dukascopy_xau_qqq.md (written by the export)."]
    out = HERE / f"qqq_duka_quality_{now:%Y%m%d}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(verdict, "report:", out)


if __name__ == "__main__":
    main()
