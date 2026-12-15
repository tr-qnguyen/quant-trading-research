"""Audit of articles 1-14 (no trial). Run: python -m research.audit_1_14.funding_delay_impact

Mean net R of every logged ICT trial (articles 1-4, T00001-T00077) under the original funding window
(exec_delay 0) and under the corrected one (1 min, engine since 2026-12-14). Same setups, data and costs."""
import json
from pathlib import Path

import pandas as pd

from lab.backtest import engine
from lab.data.store import load
from lab.signals import ict

ROOT = Path(__file__).parents[1]
log = pd.read_csv(ROOT / "trials.csv")
log = log[log.strategy.isin(["ict_fvg"])]
cache, rows = {}, []
for t in log.itertuples():
    p = json.loads(t.params)
    if "signal" not in p or "backtest" not in p:
        continue
    sym = p.get("symbol", "BTCUSDT")
    if sym not in cache:
        cache[sym] = ({k: load(f"{sym}_last_{k}") for k in ict.FREQ}, load(f"{sym}_mark_15m"), load(f"{sym}_funding"))
    bars, mark, fund = cache[sym]
    setups = ict.ict_setups(bars, {**ict.BASE_CFG, **p["signal"]})   # keys added later default to the old behaviour
    out = {}
    for d in ("0s", "1min"):
        tr, _ = engine.run_backtest(setups, bars["15m"], mark, fund, {**p["backtest"], "exec_delay": d})
        out[d] = tr
    saved = ROOT / "trades" / f"{t.trial_id}.parquet"
    same = saved.exists() and len(pd.read_parquet(saved)) == len(out["0s"]) and \
        (pd.read_parquet(saved).net_r - out["0s"].net_r).abs().max() < 1e-9
    a, b = out["0s"], out["1min"]
    rows.append({"trial": t.trial_id, "symbol": sym, "trades_0": len(a), "trades_1": len(b),
                 "meanR_0": a.net_r.mean(), "meanR_1": b.net_r.mean(), "reproduces_saved": same})
    print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(Path(__file__).with_name("funding_delay_impact.csv"), index=False)
