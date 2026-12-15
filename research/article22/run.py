"""Article 22 runner (design.md): M0 and M1 path forecasts on the opened year 2025-12-03 -> 2026-11-27.

Run: python -m research.article22.run   -> research/article22/output/checkpoints (resumable), then
     python -m research.article22.evaluate
Reuses the article 21 forecast code unchanged; only the sample, seed and checkpoint folder differ.
"""
import time
from pathlib import Path

import pandas as pd

from lab.backtest import trials
from lab.data.store import PROCESSED, load
from lab.live import state
from research.article21 import run as rn

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
CKPT = OUT / "checkpoints"
SEED = 22
MODELS = ("M0", "M1_L3", "M1_L1", "M1_L5")
TEST_START = pd.Timestamp("2025-12-03", tz="UTC")
LAST_BAR = pd.Timestamp("2026-12-02 23:45", tz="UTC")   # data after this belongs to the new holdout (holdout.md)


def test_bars():
    bars = load("BTCUSDT_last_15m", include_holdout=True)[["open", "high", "low", "close"]]
    bars = bars[bars.index <= LAST_BAR]
    assert bars.index[-1] == LAST_BAR, "test period incomplete"
    return bars


def test_origins(index, last_bar):
    """07:00 / 13:00 UTC origins from TEST_START whose longest (120h) window is fully observed."""
    end_ok = index + rn.MAXN * state.BAR <= last_bar + state.BAR
    return index[index.hour.isin([7, 13]) & end_ok & (index >= TEST_START)]


def stamp():
    return {"design": trials.data_hash([HERE / "design.md"]),
            "data": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet"]), "seed": SEED, "paths": rn.N_PATHS,
            "last_bar": str(LAST_BAR)}


def main():
    t0 = time.time()
    bars, r, tables, p, v, sig = rn.inputs_from_bars(test_bars())
    origins = test_origins(sig.index, bars.index[-1])
    print("origins", len(origins), origins[0], origins[-1], flush=True)
    st = stamp()
    for model in MODELS:
        rn.forecast_paths(model, origins, bars, r, tables, p, v, sig, st, "oos", ckpt=CKPT, seed=SEED)
    print("done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
