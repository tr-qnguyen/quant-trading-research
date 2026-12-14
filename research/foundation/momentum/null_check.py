"""EXPLORATORY, added after the main run (not in design.md): IC expected under no predictability.

Within a finite sample, z_n,t contains the returns that are earlier outcomes y_s (s < t), so the in-sample means of z
and y co-move and the sample IC is biased negative when n is large relative to the sample (overlap / Stambaugh-type
bias). Null: shuffle the valid returns (NaN positions kept), recompute z and y, take the validation IC. 200 draws per
cell, seed fixed. Shuffling also removes volatility clustering, so this null is approximate.
python -m research.foundation.momentum.null_check
"""

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from research.foundation import series
from research.foundation.momentum import run

DRAWS, SEED = 200, 20261210
SERIES = ("BTC", "NQ_FUT", "ES_FUT", "NQ_CASH", "ES_CASH", "GOLD_FUT", "GOLD_ETF")


def null_ics(df, n, h, rng, draws=DRAWS):
    val = df.index >= df.index[int(len(df) * run.SPLIT)]
    r = df["ret"].to_numpy(float)
    ok = np.flatnonzero(np.isfinite(r))
    out = []
    for _ in range(draws):
        s = r.copy()
        s[ok] = rng.permutation(r[ok])
        d = pd.DataFrame({"ret": s}, index=df.index)
        out.append(run.spearman(run.features(d, n).z[val], run.outcome(d["ret"], h)[val]))
    return np.array(out)


def main():
    cells = pd.read_csv(run.OUT / "cells.csv").set_index(["series", "n", "h"])
    rows = []
    for k, name in enumerate(SERIES):
        df = series.LOADERS[name](cut=True)
        for n in run.NS:
            for h in run.HS:
                ics = null_ics(df, n, h, np.random.default_rng(SEED + k * 1000 + n * 10 + h))
                obs = cells.loc[(name, n, h), "val_ic"]
                rows.append({"series": name, "n": n, "h": h, "val_ic": obs, "null_mean": ics.mean(), "null_sd": ics.std(),
                             "ic_minus_null_mean": obs - ics.mean(),
                             "p_two_sided_perm": float(np.mean(np.abs(ics - ics.mean()) >= abs(obs - ics.mean())))})
    out = pd.DataFrame(rows)
    out.to_csv(run.OUT / "null_check_exploratory.csv", index=False)
    log_trial({"strategy": "foundation_momentum_null", "strategy_version": "1.0", "status": "ok", "timeframe": "1d",
               "data_start": "1999-01-04", "data_end": "2025-12-03",
               "data_hash": data_hash([p for s in SERIES for p in run.SOURCES[s]]),
               "params": {"stage": "EXPLORATORY", "draws": DRAWS, "seed": SEED, "series": SERIES, "n": run.NS, "h": run.HS,
                          "null": "shuffled valid returns, NaN positions kept"},
               "costs": {"note": "no trading, no costs"},
               "other": {"output": "research/foundation/momentum/output/null_check_exploratory.csv",
                         "null_mean": {f"{r.series} n{r.n} h{r.h}": round(r.null_mean, 4) for r in out.itertuples()}}})
    print(out.round(3).to_string())


if __name__ == "__main__":
    main()
