"""Build the dashboard's data files from logged results (holdout excluded): research/dashboard/*.json.
Run: python -m research.dashboard_data   (after research.article8.run and research.article9.run)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.signals import momentum
from research.article9.run import arms

OUT = Path(__file__).parent / "dashboard"
CODE = Path(__file__).read_text(encoding="utf-8")


def write(name, rows, inputs):
    meta = [{"label": "dashboard_data.py", "value": CODE, "type": "code", "lang": "python"},
            {"label": "Inputs", "value": inputs}, {"label": "Data window", "value": "to 2025-12-02, holdout excluded"}]
    clean = [{k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items()} for r in rows]
    (OUT / f"{name}.json").write_text(json.dumps({"rows": clean, "meta": meta}, default=str), encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    a = arms("BTCUSDT")
    vf = pd.read_parquet(Path(__file__).parent / "vol_forecasts.parquet").loc["BTCUSDT"]
    vf.index = pd.DatetimeIndex(vf.index)
    from lab.data.store import load
    d = load("BTCUSDT_last_1d")
    sig = momentum.tsmom_signal(d.close, momentum.CFG["lookbacks"]).shift(1)   # signal held that day
    days = a["momentum"].index
    eq = {k: (1 + v.net).cumprod() for k, v in a.items()}
    rows = [{"date": t.strftime("%Y-%m-%d"), "close": round(float(d.close[t]), 2),
             "signal": round(float(sig[t]), 3), "weight": round(float(a["momentum"].weight[t]), 4),
             "garch_vol": round(float(np.sqrt(vf.GARCH[t] * 365)), 4),
             "realized_vol": round(float(np.sqrt(vf.RV[t] * 365)), 4),
             "eq_momentum": round(float(eq["momentum"][t]), 4), "eq_vt_long": round(float(eq["vol-target long"][t]), 4),
             "eq_buy_hold": round(float(eq["buy & hold"][t]), 4)} for t in days]
    write("btc_daily", rows, "BTCUSDT 1d/15m bars, GARCH forecasts (article 8), article 9 strategy arms")

    log = pd.read_csv(Path(__file__).parent / "trials.csv")
    mine = log[log.strategy == "tsmom_vt"]
    summ = []
    for tid, p in zip(mine.trial_id, mine.params):
        sym = json.loads(p)["symbol"]
        saved = pd.read_parquet(Path(__file__).parent / "trades" / f"{tid}.parquet")
        for arm in ["momentum", "vol-target long", "buy & hold"]:
            r = saved.xs(arm, level="arm").net
            e = (1 + r).cumprod()
            summ.append({"coin": sym, "arm": arm, "trial": tid,
                         "sharpe": round(float(r.mean() / r.std() * np.sqrt(365)), 3),
                         "cagr": round(float(e.iloc[-1] ** (365 / len(r)) - 1), 4),
                         "max_dd": round(float((e / e.cummax() - 1).min()), 4)})
    write("strategy_summary", summ, "research/trials.csv tsmom_vt trials and their saved daily returns")

    from lab.signals.volatility import qlike
    allf = pd.read_parquet(Path(__file__).parent / "vol_forecasts.parquet")
    scores = []
    for sym in allf.index.get_level_values(0).unique():
        f = allf.loc[sym]
        f = f[pd.DatetimeIndex(f.index) >= pd.Timestamp("2022-01-01", tz="UTC")].dropna()
        base = qlike(f.RV, f.RW30).mean()
        for k in ["RW30", "EWMA", "GARCH", "HAR"]:
            q = qlike(f.RV, f[k]).mean()
            scores.append({"coin": sym, "model": k, "qlike": round(float(q), 4),
                           "gain_vs_rw30_pct": round(float((base - q) / base), 4)})
    write("vol_scores", scores, "research/vol_forecasts.parquet (article 8), QLIKE from 2022-01-01")


if __name__ == "__main__":
    main()
