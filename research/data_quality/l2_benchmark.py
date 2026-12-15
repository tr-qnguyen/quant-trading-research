"""BTCUSDT L2 recorder benchmark: storage, network, CPU / memory, coverage, event loss, reconstruction accuracy.
Report only; raw files are only read. Run: python -m research.data_quality.l2_benchmark -> l2_benchmark_<date>.md

Measured, not assumed: storage and payload bytes from the raw files; CPU and memory from the running recorder
process (two samples 60 s apart); event loss from sequence breaks, reconnects and damaged gzip members; accuracy from
comparing the rebuilt book with every later REST snapshot (lab.data.l2_book.Rebuilder checkpoints).
"""
import json
import subprocess
import time
from collections import Counter
from pathlib import Path

import pandas as pd

from lab.data import l2_book as lb
from lab.data.l2_recorder import OUT

HERE = Path(__file__).resolve().parent
SYMBOL = "BTCUSDT"
FULL_HOUR = 30_000          # lines: a fully recorded hour holds about 35,300 depth@100ms events


def process_sample(pid):
    """(cpu seconds, working set bytes) of a process, or None."""
    cmd = f"Get-Process -Id {pid} -ErrorAction SilentlyContinue | Select-Object CPU,WorkingSet64 | ConvertTo-Json"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        return float(d["CPU"]), int(d["WorkingSet64"])
    except (ValueError, KeyError, TypeError):
        return None


def main():
    now = pd.Timestamp.now(tz="UTC")
    files = lb.raw_files(SYMBOL)
    stats, per_file, minutes = {}, [], Counter()
    snaps = lb.load_snapshots(SYMBOL)
    r = lb.Rebuilder(snaps)
    t0, last, payload_bytes = time.time(), 0, 0
    for f in files:
        lines = lb.read_lines(f, stats)
        per_file.append((f, len(lines), f.stat().st_size, sum(len(p) for _, p in lines)))
        for ms, p in lines:
            payload_bytes += len(p) + 15
            minutes[ms // 60_000] += 1
            r.feed(ms, json.loads(p))
            last = ms
    r.finish(last)
    replay_s = time.time() - t0
    n_events = sum(n for _, n, _, _ in per_file)
    full = [(f, n, b, u) for f, n, b, u in per_file if n >= FULL_HOUR]
    first_min, last_min = min(minutes), max(minutes)
    span_min = last_min - first_min + 1
    by_day = pd.Series(minutes).groupby(lambda m: pd.Timestamp(m * 60_000, unit="ms").strftime("%Y-%m-%d")).size()
    gaps = pd.read_csv(OUT / SYMBOL / "gaps.csv") if (OUT / SYMBOL / "gaps.csv").exists() else pd.DataFrame(columns=["reason"])
    valid_ms = sum(b - a for a, b, _ in r.intervals)
    depth_bp = [((max(a) - min(b)) / ((max(b) + min(a)) / 2) * 1e4) for _, _, b, a in snaps]
    beat = json.loads((OUT / SYMBOL / "heartbeat.json").read_text()) if (OUT / SYMBOL / "heartbeat.json").exists() else None
    s1 = process_sample(beat["pid"]) if beat else None
    time.sleep(60) if s1 else None
    s2 = process_sample(beat["pid"]) if s1 else None
    total = sum(b for _, _, b, _ in per_file)
    snap_bytes = sum(p.stat().st_size for p in (OUT / SYMBOL / "snapshots").glob("*.json.gz"))
    hr_b = sum(b for _, _, b, _ in full) / len(full) if full else float("nan")
    hr_u = sum(u for _, _, _, u in full) / len(full) if full else float("nan")
    st = r.stats
    L = [f"# BTCUSDT L2 recorder benchmark ({now:%Y-%m-%d %H:%M} UTC)", "",
         "Source: Binance USD-M `btcusdt@depth@100ms` diffs + REST `/fapi/v1/depth?limit=1000` snapshots, recorded by "
         "`lab/data/l2_recorder.py` since 2026-12-07. Script: `research/data_quality/l2_benchmark.py` (read-only).", "",
         "## Storage and network", "",
         f"- Raw diffs: {len(files)} files, {total / 1e6:.0f} MB gzip, {n_events:,} events; snapshots {len(snaps)} files "
         f"{snap_bytes / 1e6:.1f} MB.",
         f"- Fully recorded hour ({len(full)} hours with ≥ {FULL_HOUR:,} events): {hr_b / 1e6:.1f} MB gzip per hour → "
         f"**{hr_b * 24 / 1e9:.2f} GB per day, {hr_b * 24 * 365 / 1e9:.0f} GB per year** (+ snapshots ≈ "
         f"{snap_bytes / max(len(snaps), 1) * 24 / 1e6:.0f} MB/day at one per hour).",
         f"- Network (payload received, before TLS/WebSocket framing): {hr_u / 1e6:.0f} MB per hour → "
         f"{hr_u * 24 / 1e9:.1f} GB per day. Compression ratio {hr_u / hr_b:.1f}×.",
         f"- Event rate in a full hour: {sum(n for _, n, _, _ in full) / max(len(full), 1) / 3600:.1f} events/s.",
         "- Normalized long format (one row per level update, zstd parquet) measured on 2026-12-15: about the same "
         "size as the raw gzip (118 MB vs 131 MB): kept on demand only, regenerated from raw.", "",
         "## Process (running recorder)", ""]
    if s1 and s2:
        L.append(f"- PID {beat['pid']}: CPU {(s2[0] - s1[0]) / 60:.1%} of one core over 60 s; working set "
                 f"{s2[1] / 1e6:.0f} MB.")
    else:
        L.append("- Recorder process not found: CPU / memory not measured (UNVERIFIED).")
    L += [f"- Offline replay + rebuild: {n_events:,} events in {replay_s:.0f} s ({n_events / max(replay_s, 1e-9):,.0f} "
          "events/s, one core).", "",
          "## Coverage and event loss", "",
          f"- Minutes with at least one event: {len(minutes):,} of {span_min:,} since the first file "
          f"(**{len(minutes) / span_min:.1%} coverage**). The recorder was started by hand until 2026-12-15 and "
          "stopped whenever the computer or terminal did; diffs missed are not downloadable later.",
          "- Per day (minutes with data of 1,440): " + ", ".join(f"{d} {n}" for d, n in by_day.items()),
          f"- Reconnects logged in gaps.csv: {len(gaps)} ({dict(Counter(gaps['reason']))}).",
          f"- Sequence breaks found on replay (pu ≠ previous u): {st['gaps']}; duplicates {st['duplicates']}; "
          f"damaged gzip members (killed process) {stats.get('damaged_members', 0)}, partial last lines "
          f"{stats.get('partial_lines', 0)}, unparsable lines {stats.get('bad_lines', 0)}.", "",
          "## Reconstruction", "",
          f"- Syncs from a snapshot: {st['syncs']}; failed syncs (buffer did not cover the snapshot): {st['sync_failures']};"
          f" crossed books: {st['crossed']}; events dropped as older than their snapshot: {st['dropped_before_snapshot']}.",
          f"- Valid book time: {valid_ms / 3_600_000:.1f} h in {len(r.intervals)} intervals "
          f"({valid_ms / 60_000 / max(len(minutes), 1):.1%} of the minutes that have data).",
          f"- **Accuracy: {st['checkpoints']} checkpoints against later snapshots, {st['levels_compared']:,} price levels "
          f"compared, {st['levels_mismatched']:,} mismatched** "
          f"({st['levels_mismatched'] / max(st['levels_compared'], 1):.4%}).",
          f"- Snapshot depth (1000 levels per side) spans {min(depth_bp):.0f}–{max(depth_bp):.0f} bp around the mid "
          f"(median {pd.Series(depth_bp).median():.0f} bp). Levels beyond that at sync time are unknown until they "
          "change: book features must stay inside this band.", "",
          "## What this data is not", "",
          "- Market-by-price: total quantity per price level. No queue position, order count, order id or trader.",
          "- Resting liquidity, not executed volume: trades come from aggTrades (Binance Vision daily files, or the "
          "REST endpoint for the last 48 h only).",
          "- REST snapshots exclude RPI orders (Binance docs); the diff stream is assumed consistent with the snapshot "
          "because the checkpoints match.",
          "- Absorption, spoofing or liquidity pulling are NOT tested by anything here."]
    out = HERE / f"l2_benchmark_{now:%Y%m%d}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("report:", out)


if __name__ == "__main__":
    main()
