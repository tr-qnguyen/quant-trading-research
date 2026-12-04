"""Save/load processed data and lock the holdout (SPEC section 3).

load() is the ONLY reader for later modules — it drops the holdout period by default.
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
HOLDOUT_FILE = ROOT / "research" / "holdout.md"
# QQQUSDT is for comparison only, no strategy is built on it -> not locked (owner decision, recorded in holdout.md).
HOLDOUT_EXEMPT = ("QQQUSDT",)


def save_processed(df, name, processed_dir=PROCESSED):
    Path(processed_dir).mkdir(parents=True, exist_ok=True)
    path = Path(processed_dir) / f"{name}.parquet"
    df.to_parquet(path)
    return path


def holdout_start(path=HOLDOUT_FILE):
    m = re.search(r"^holdout_start:\s*(\S+)", Path(path).read_text(encoding="utf-8"), re.M)
    if not m:
        raise ValueError(f"No 'holdout_start:' line found in {path}")
    return pd.Timestamp(m.group(1)).tz_convert("UTC")


def lock_holdout(now, path=HOLDOUT_FILE):
    """Write holdout cutoff = now − 12 months (floored to 00:00 UTC). Only once: raises if the file exists."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} already exists — the holdout cutoff can only be locked once")
    start = (pd.Timestamp(now).tz_convert("UTC") - pd.DateOffset(months=12)).floor("D")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"""# Holdout — locked data

holdout_start: {start.strftime('%Y-%m-%dT%H:%M:%SZ')}

- Locked on: {pd.Timestamp(now).tz_convert('UTC'):%Y-%m-%d} (first data download). Cutoff = lock date − 12 months.
- All data with timestamp ≥ `holdout_start` is excluded when read via `lab.data.store.load()`.
  Reading it requires an explicit `include_holdout=True`.
- **Rule (SPEC section 3):** no plots, no statistics, no backtests on the holdout until the strategy
  is final. Open it **exactly once**, log it in `research/trials.csv`, never adjust the strategy afterwards.
- **Exempt:** QQQUSDT (listed 2026-04-06, its whole history is inside the holdout). Used only for comparison with
  the QQQ ETF, no strategy is built or traded on it, so it is not locked.

## Holdout opening log
(not opened)
""", encoding="utf-8")
    return start


def load(name, include_holdout=False, processed_dir=PROCESSED, holdout_path=HOLDOUT_FILE):
    """Read data/processed/{name}.parquet. By default drops every row with timestamp ≥ holdout_start."""
    df = pd.read_parquet(Path(processed_dir) / f"{name}.parquet")
    if include_holdout or name.startswith(HOLDOUT_EXEMPT):
        return df
    return df[df.index < holdout_start(holdout_path)]
