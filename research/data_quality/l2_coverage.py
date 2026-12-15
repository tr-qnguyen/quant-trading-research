"""Daily coverage of the BTCUSDT L2 order book recording: python -m research.data_quality.l2_coverage

Per UTC day, three different times are kept apart:
  expected  = minutes from the first recorded event (2026-12-07) to the end of the day (or now),
  recorded  = minutes with at least one depth event received,
  valid     = book time that is synced from a snapshot with an unbroken update-id chain (lab.data.l2_book).
Coverage is valid / expected. Accuracy (checkpoint mismatches) is measured only inside valid time and says nothing about
coverage. Each day is replayed with a 2-hour warm-up (lab.data.l2_book.replay_window).

Cache: research/data_quality/l2_coverage_daily.csv keeps one row per day with a signature of the raw files it read;
a finished day whose files are unchanged is not replayed again (a day takes about 4 minutes). Read-only on raw data.
"""
import hashlib
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import l2_book as lb

SYMBOL = "BTCUSDT"
DAY_MS = 86_400_000
HERE = Path(__file__).resolve().parent
CSV = HERE / "l2_coverage_daily.csv"
REPORT = HERE / "l2_coverage.md"


def holes(minutes, start_min, end_min):
    """[(first missing minute, minutes missing)] runs inside [start_min, end_min) with no event."""
    have = np.zeros(max(end_min - start_min, 0), bool)
    for m in minutes:
        if start_min <= m < end_min:
            have[m - start_min] = True
    out, i = [], 0
    while i < len(have):
        if not have[i]:
            j = i
            while j < len(have) and not have[j]:
                j += 1
            out.append((start_min + i, j - i))
            i = j
        else:
            i += 1
    return out


def ny_window(day_ms):
    """09:00-12:00 America/New_York on the UTC date of day_ms, as UTC ms (the SRL2 / article 14 sweep-bar window)."""
    d = pd.Timestamp(day_ms, unit="ms").strftime("%Y-%m-%d")
    a = pd.Timestamp(f"{d} 09:00", tz="America/New_York").tz_convert("UTC")
    return a.value // 10**6, (a + pd.Timedelta("3h")).value // 10**6


def hhmm(minute):
    return time.strftime("%H:%M", time.gmtime(minute * 60))


VERSION = 2               # bump when a column's definition changes: cached days are then replayed again


def signature(files):
    return hashlib.sha256(f"v{VERSION}|".encode() + "|".join(f"{f.parent.name}/{f.name}:{f.stat().st_size}" for f in files).encode()).hexdigest()[:16]


def day_row(day_ms, first_min, now_ms, out=lb.OUT, snapshots=None):
    end_ms = min(day_ms + DAY_MS, now_ms)
    w = lb.replay_window(SYMBOL, day_ms, end_ms, out=out, snapshots=snapshots)
    r, st = w["rebuilder"], w["stats"]
    start_min, end_min = max(day_ms // 60_000, first_min), end_ms // 60_000
    expected = max(end_min - start_min, 0)
    gone = holes(w["minutes"], start_min, end_min)
    lag = np.array(w["lag_ms"]) if w["lag_ms"] else np.array([np.nan])
    d = Path(out) / SYMBOL
    sess = pd.read_csv(d / "sessions.csv") if (d / "sessions.csv").exists() else None
    gaps = pd.read_csv(d / "gaps.csv") if (d / "gaps.csv").exists() else pd.DataFrame(columns=["local_ms"])
    files = [f for f in lb.raw_files(SYMBOL, out) if day_ms <= lb.file_hour_ms(f) < day_ms + DAY_MS]
    snap_bytes = sum(f.stat().st_size for f in (d / "snapshots").glob("*.json.gz")
                     if day_ms <= int(f.name.split(".")[0]) < day_ms + DAY_MS)
    return {"day": time.strftime("%Y-%m-%d", time.gmtime(day_ms / 1000)),
            "expected_min": expected, "recorded_min": len([m for m in w["minutes"] if start_min <= m < end_min]),
            "valid_min": round(lb.valid_ms_in(r.intervals, day_ms, end_ms) / 60_000, 1),
            "valid_min_ny_0912": round(lb.valid_ms_in(r.intervals, *ny_window(day_ms)) / 60_000, 1),
            "missing_runs": len(gone), "missing_min": sum(n for _, n in gone),
            "longest_missing_min": max((n for _, n in gone), default=0),
            "missing_intervals": ";".join(f"{hhmm(a)}+{n}m" for a, n in gone if n >= 5),
            "connections": (int(sess.connect_ms.between(day_ms, day_ms + DAY_MS - 1).sum()) if sess is not None else ""),
            "reconnect_log_rows": int(gaps.local_ms.between(day_ms, day_ms + DAY_MS - 1).sum()),
            "sequence_gaps": st["gaps"], "duplicates": st["duplicates"], "syncs": st["syncs"],
            "sync_failures": st["sync_failures"], "crossed": st["crossed"], "checkpoints": st["checkpoints"],
            "levels_compared": st["levels_compared"], "levels_mismatched": st["levels_mismatched"],
            "damaged_members": w["read"].get("damaged_members", 0), "partial_lines": w["read"].get("partial_lines", 0),
            "events": sum(w["minutes"].values()),
            "lag_ms_p50": float(np.nanmedian(lag)), "lag_ms_p99": float(np.nanpercentile(lag, 99)),
            "lag_ms_min": float(np.nanmin(lag)),
            "raw_bytes": sum(f.stat().st_size for f in files), "snapshot_bytes": snap_bytes,
            "complete": end_ms == day_ms + DAY_MS,
            "signature": signature([f for f in lb.raw_files(SYMBOL, out)
                                    if day_ms - 3 * lb.HOUR_MS <= lb.file_hour_ms(f) < day_ms + DAY_MS])}


def build(out=lb.OUT, now_ms=None, cache=CSV):
    """One row per UTC day since the first raw file; reuses cached complete days with an unchanged signature."""
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    files = lb.raw_files(SYMBOL, out)
    if not files:
        return pd.DataFrame()
    first_ms = next(ms for f in files for ms, _ in lb.read_lines(f))
    old = pd.read_csv(cache, dtype={"missing_intervals": str}).set_index("day") if Path(cache).exists() else None
    snaps = lb.load_snapshots(SYMBOL, out)
    rows = []
    for day_ms in range(first_ms // DAY_MS * DAY_MS, now_ms, DAY_MS):
        day = time.strftime("%Y-%m-%d", time.gmtime(day_ms / 1000))
        sig = signature([f for f in files if day_ms - 3 * lb.HOUR_MS <= lb.file_hour_ms(f) < day_ms + DAY_MS])
        if old is not None and day in old.index and bool(old.loc[day, "complete"]) and old.loc[day, "signature"] == sig:
            rows.append({"day": day, **old.loc[day].to_dict()})
            continue
        rows.append(day_row(day_ms, first_ms // 60_000, now_ms, out, snaps))
    return pd.DataFrame(rows)


def to_markdown(df, now_ms):
    t = df.sum(numeric_only=True)
    exp, rec, val = t.expected_min, t.recorded_min, t.valid_min
    err = t.levels_mismatched / t.levels_compared if t.levels_compared else float("nan")
    L = [f"# BTCUSDT L2 recording coverage ({time.strftime('%Y-%m-%d %H:%M', time.gmtime(now_ms / 1000))} UTC)", "",
         "Script: `research/data_quality/l2_coverage.py` (read-only replay of `data/raw/binance_l2`). "
         "Daily rows: `l2_coverage_daily.csv`.", "",
         "Three different measures, never to be read as one another:", "",
         f"- **Coverage = valid book time / expected time = {val / exp:.1%}** ({val / 60:,.1f} h valid of "
         f"{exp / 60:,.1f} h since the first recorded event).",
         f"- Recording uptime = minutes with events / expected = {rec / exp:.1%} ({rec / 60:,.1f} h).",
         f"- Valid share of recorded time = {val / rec:.1%} (time lost to waiting for a snapshot after a break).",
         f"- Reconstruction error rate (inside valid time only) = {t.levels_mismatched:,.0f} of "
         f"{t.levels_compared:,.0f} levels at {t.checkpoints:,.0f} checkpoints = {err:.4%}. Says nothing about coverage.",
         f"- Sequence gaps {t.sequence_gaps:,.0f}, duplicates {t.duplicates:,.0f}, failed syncs {t.sync_failures:,.0f}, "
         f"crossed books {t.crossed:,.0f}, damaged gzip members {t.damaged_members:,.0f}.",
         f"- Storage: {(t.raw_bytes + t.snapshot_bytes) / 1e9:.2f} GB raw + snapshots for {rec / 60:,.1f} recorded hours "
         f"({(t.raw_bytes + t.snapshot_bytes) / max(rec, 1) * 1440 / 1e9:.2f} GB per fully recorded day).", "",
         f"- Valid book time inside 09:00-12:00 New York (the SRL2 sweep window): {t.valid_min_ny_0912 / 60:,.1f} h of "
         f"{3 * len(df[df.complete]):,} h on complete days; days with the whole window valid: "
         f"{int((df.valid_min_ny_0912 >= 179.5).sum())}.",
         f"- Days with the local clock more than 1 s off Binance (median lag): "
         f"{', '.join(df.day[df.lag_ms_p50.abs() > 1000]) or 'none'}. Local times of those days are shifted by that lag; "
         "exchange times (E in every event) are not.", "",
         "| day (UTC) | expected h | recorded h | valid h | coverage | valid h 09-12 NY | missing runs | longest gap min | "
         "seq gaps | connections | checkpoints (mismatch) | lag p50 / p99 / min ms | GB |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in df.iterrows():
        cov = r.valid_min / r.expected_min if r.expected_min else float("nan")
        L.append(f"| {r.day}{'' if r.complete else ' (so far)'} | {r.expected_min / 60:.1f} | {r.recorded_min / 60:.1f} | "
                 f"{r.valid_min / 60:.1f} | {cov:.1%} | {r.valid_min_ny_0912 / 60:.1f} | {r.missing_runs} | {r.longest_missing_min} | {r.sequence_gaps} | "
                 f"{r.connections if r.connections != '' and pd.notna(r.connections) else '–'} | "
                 f"{r.checkpoints} ({r.levels_mismatched}) | {r.lag_ms_p50:.0f} / {r.lag_ms_p99:.0f} / {r.lag_ms_min:.0f} | "
                 f"{(r.raw_bytes + r.snapshot_bytes) / 1e9:.2f} |")
    L += ["", "Missing intervals of 5 minutes or more (UTC start + length) per day:", ""]
    L += [f"- {r.day}: {r.missing_intervals}" for _, r in df.iterrows()
          if isinstance(r.missing_intervals, str) and r.missing_intervals]
    L += ["", "Lag = local receive time − Binance event time E. It includes network latency and any local clock offset; a "
          "negative minimum means the local clock was behind Binance. Features join trades (exchange time) to the book "
          "(local time) through this lag (`lab/signals/orderflow_l2.py`). Connections are counted from `sessions.csv`, "
          "which exists from 2026-12-15 (– before)."]
    return "\n".join(L) + "\n"


def main():
    now = int(time.time() * 1000)
    df = build(now_ms=now)
    df.to_csv(CSV, index=False)
    REPORT.write_text(to_markdown(df, now), encoding="utf-8")
    print(REPORT)


if __name__ == "__main__":
    main()
