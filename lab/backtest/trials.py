"""Append-only trial log research/trials.csv (CLAUDE.md research traceability, SPEC Tier B multiple testing).
Every backtest run is one row, failed runs included. Rows are never edited or deleted.
"""
import csv
import hashlib
import json
from pathlib import Path

import pandas as pd

TRIALS = Path(__file__).resolve().parents[2] / "research" / "trials.csv"
FIELDS = ["trial_id", "utc_time", "strategy", "strategy_version", "status", "timeframe", "data_start", "data_end",
          "data_hash", "params", "costs", "gross", "net", "other", "error"]


def data_hash(paths):
    """SHA-256 over the bytes of the data files, in the given order (identifies the exact data version)."""
    h = hashlib.sha256()
    for p in paths:
        h.update(Path(p).read_bytes())
    return h.hexdigest()


def log_trial(record, path=TRIALS):
    """Append one row; trial_id = next number. Dict values are stored as JSON. Returns the trial_id."""
    path = Path(path)
    unknown = set(record) - set(FIELDS)
    if unknown:
        raise ValueError(f"Unknown trial fields: {sorted(unknown)}")
    rows = 0
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            rows = sum(1 for _ in csv.DictReader(f))
    trial_id = f"T{rows + 1:05d}"
    row = {k: "" for k in FIELDS}
    row.update({k: json.dumps(v, default=str, sort_keys=True) if isinstance(v, (dict, list)) else v
                for k, v in record.items()})
    row.update(trial_id=trial_id, utc_time=pd.Timestamp.now(tz="UTC").isoformat())
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return trial_id
