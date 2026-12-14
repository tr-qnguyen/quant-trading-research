"""XAUUSD (Dukascopy spot BID, 17:00 New York sessions) under the frozen v1.1 momentum and volatility rules
(research/gold/XAUUSD_TRIAL_DESIGN.md). Reuses the v1.0/v1.1 code unchanged; only the instrument is new.

Refuses to run unless (1) the owner has signed research/gold/XAUUSD_SIGNOFF.md (a line starting "APPROVED") and
(2) the data gate G1-G7 passes (research/phase3/xau.py). Logs two trials: xauusd_momentum_v1_1, xauusd_volatility_v1_1.

Run: python -m research.gold.xauusd_v11_run
"""
import hashlib
import json
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.signals import volatility as vol
from lab.validation.evaluate import holm
from research.foundation import series
from research.foundation.momentum import run as v10
from research.foundation.momentum import run_v1_1 as m11
from research.foundation.volatility import run as fv
from research.foundation.volatility.run_v1_1 import diagnostics

HERE = Path(__file__).parent
DESIGN = HERE / "XAUUSD_TRIAL_DESIGN.md"
SIGNOFF = HERE / "XAUUSD_SIGNOFF.md"
OUT = HERE / "output"
NAME = "GOLD_XAUUSD"
IN_SAMPLE, VALIDATION = ("2004-01-01", "2012-12-31"), ("2013-01-01", "2025-12-02")
FAMILY_R_BEFORE = m11.OUT / "cells_v1_1.csv"


def signed():
    return SIGNOFF.exists() and any(l.strip().startswith("APPROVED") for l in SIGNOFF.read_text(encoding="utf-8").splitlines())


def loader_frame():
    from research.phase3 import xau
    d = xau.phase3_data()                                   # raises unless G1-G7 pass
    s = d["df"].copy()
    s.index = pd.DatetimeIndex([pd.Timestamp(x).tz_localize("America/New_York") + pd.Timedelta(hours=17)
                                for x in s.index]).tz_convert("UTC").rename("close_time")
    return d, s


def momentum(df):
    series.INSTRUMENTS.setdefault(NAME, "Dukascopy XAUUSD spot BID, 17:00 New York sessions (reference for gold)")
    meta, cells, _ = v10.analyse(NAME, df)                 # side_cost: GOLD* -> 0.06 % per side, no funding
    meta["v1_1"], rows = m11.extras(NAME, df)
    prev = pd.read_csv(FAMILY_R_BEFORE)
    prev = prev[prev["family"] == "R (reference)"]
    assert len(prev) == 48, f"Family R before XAUUSD must hold 48 tests, found {len(prev)}"
    p_all = np.r_[prev["p"].to_numpy(float), [c["validation"]["p"] for c in cells]]
    adj = holm(np.nan_to_num(p_all, nan=1.0))[48:]
    for c, a in zip(cells, adj):
        c["p_holm_family_R_60"] = float(a)
        c["verdict"] = "reference only (Family R never validates an intended instrument)"
    return meta, cells, rows


def volatility(r):
    f = pd.DataFrame({"r": r, "RW30": vol.rw_forecast(r), "EWMA94": vol.ewma_forecast(r, 0.94)})
    f["GJR-N"], params = vol.garch_family_forecast(r, asym=True, dist="normal", min_days=750)
    out = {}
    for m in ("EWMA94", "GJR-N"):
        out[m] = {seg: {"v1": fv.evaluate(f.r, f[m], f.RW30, w), "v1_1": diagnostics(f.r, f[m], f.RW30, w)}
                  for seg, w in (("in_sample", IN_SAMPLE), ("validation", VALIDATION))}
    return f, params, out


def main():
    if not signed():
        raise SystemExit(f"BLOCKED: {SIGNOFF.name} is missing or not signed APPROVED by the owner; nothing run")
    d, df = loader_frame()
    OUT.mkdir(exist_ok=True)
    common = {"design": str(DESIGN.relative_to(HERE.parents[1])), "design_sha256": hashlib.sha256(DESIGN.read_bytes()).hexdigest(),
              "signoff_sha256": hashlib.sha256(SIGNOFF.read_bytes()).hexdigest(), "instrument": d["instrument"]}
    for kind, fn in (("momentum", lambda: momentum(df)), ("volatility", lambda: volatility(d["df"].ret.dropna()))):
        try:
            res = fn()
            status, err = "ok", ""
        except Exception:
            res, status, err = None, "failed", traceback.format_exc()[-2000:]
        if kind == "momentum" and res:
            meta, cells, rows = res
            (OUT / "xauusd_momentum_v1_1.json").write_text(json.dumps({"meta": meta, "cells": cells, "added": rows},
                                                                       indent=1, default=str), encoding="utf-8")
            other = {f"n{c['n']} h{c['h']}": [round(c["validation"]["ic"], 4), round(c["p_holm_family_R_60"], 4)]
                     for c in cells}
        elif res:
            f, params, out = res
            f.to_csv(OUT / "xauusd_forecasts_v1_1.csv")
            (OUT / "xauusd_volatility_v1_1.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
            other = {m: {s: {"qlike_gain": round(v["v1"]["qlike_gain_vs_rw30"], 4), "dm_p": round(v["v1"]["dm_p_better"], 6),
                             "mean_z2": round(v["v1"]["mean_z2"], 3)} for s, v in o.items()} for m, o in out.items()}
        else:
            other = {}
        tid = log_trial({"strategy": f"xauusd_{kind}_v1_1", "strategy_version": "1.1", "status": status, "timeframe": "1d",
                         "data_start": str(d["df"].index[0].date()), "data_end": str(d["df"].index[-1].date()),
                         "data_hash": data_hash(d["sources"]), "params": {**common, "family": "R (60 tests Holm)"
                         if kind == "momentum" else "context rows, unadjusted"},
                         "costs": "0.06 % per side, NET OF TRADING COSTS ONLY (no financing)" if kind == "momentum"
                         else "none (forecast evaluation)", "other": json.dumps(other)[:6000], "error": err})
        print(kind, status, tid)


if __name__ == "__main__":
    main()
