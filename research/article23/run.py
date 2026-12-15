"""Article 23 runner (design.md): corrected EVT M3c forecasts on article 21's evaluation origins (primary) and on the
article 22 test year (replication). Reuses the article 21 M3 pipeline; only the quantile function differs.

Run: python -m research.article23.run   -> research/article23/output/checkpoints, then python -m research.article23.evaluate
"""
import time
from functools import partial
from pathlib import Path

from lab.backtest import trials
from lab.data.store import PROCESSED
from research.article21 import run as rn
from research.article22 import run as r22
from research.article23 import evt

HERE = Path(__file__).resolve().parent
OUT = HERE / "output"
CKPT = OUT / "checkpoints"
MODEL = "M3c"
FIT = partial(rn.m3_fit, quantile=evt.evt_quantile_marginal)


def stamp():
    return {"design": trials.data_hash([HERE / "design.md"]),
            "data": trials.data_hash([PROCESSED / "BTCUSDT_last_15m.parquet"]), "model": MODEL}


def main():
    t0, st = time.time(), stamp()
    bars, r, tables, p, v, sig = rn.model_inputs()
    origins = rn.origin_sets(sig.index, bars.index[-1])["eval"]
    rn.forecast_m3(origins, bars, sig, rn.past_outcomes(bars, sig), st, "eval", ckpt=CKPT, fit=FIT, model=MODEL)
    print("primary done", round(time.time() - t0), "s", flush=True)
    bars, r, tables, p, v, sig = rn.inputs_from_bars(r22.test_bars())
    origins = r22.test_origins(sig.index, bars.index[-1])
    rn.forecast_m3(origins, bars, sig, rn.past_outcomes(bars, sig), st, "oos", ckpt=CKPT, fit=FIT, model=MODEL)
    print("replication done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
