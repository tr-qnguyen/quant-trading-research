"""Research article 8: volatility forecasts vs the 30-day baseline (design: research/article8/design.md).
Run: python -m research.article8.run -> research/article8/report.md and research/vol_forecasts.parquet (used by article 9).
"""
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import load
from lab.signals import volatility as vol
from lab.validation import evaluate
from research.article1.run import fmt

OUT = Path(__file__).parents[1]                # research/
CONFIG = {"symbols": ["BTCUSDT", "ETHUSDT", "SOLUSDT"], "start": "2022-01-01", "alpha": 0.05, "dm_lags": 5}
MODELS = ["EWMA", "GARCH", "HAR"]


def forecasts(sym):
    daily = load(f"{sym}_last_1d")
    r = vol.daily_returns(daily)
    rv = vol.realized_variance(load(f"{sym}_last_15m")).reindex(r.index)
    g, params = vol.garch_forecast(r)
    f = pd.DataFrame({"RV": rv, "r": r, "RW30": vol.rw_forecast(r), "EWMA": vol.ewma_forecast(r), "GARCH": g,
                      "HAR": vol.har_forecast(rv)})
    return f, params


def main():
    start = pd.Timestamp(CONFIG["start"], tz="UTC")
    rows, all_f, params = {}, {}, {}
    for sym in CONFIG["symbols"]:
        f, params[sym] = forecasts(sym)
        all_f[sym] = f
        e = f[f.index >= start].dropna()
        loss = {k: vol.qlike(e.RV, e[k]) for k in ["RW30"] + MODELS}
        for k in ["RW30"] + MODELS:
            row = {"days": len(e), "mean QLIKE": loss[k].mean(),
                   "MSE (×1e8)": ((e.RV - e[k]) ** 2).mean() * 1e8,
                   "|r| > 2σ̂ share": (e.r.abs() > 2 * np.sqrt(e[k])).mean()}
            if k != "RW30":
                gain, stat, p = vol.diebold_mariano(loss["RW30"], loss[k], CONFIG["dm_lags"])
                row |= {"QLIKE gain vs RW30": gain, "DM stat": stat, "p": p}
            rows[(sym, k)] = row
    table = pd.DataFrame(rows).T
    table.index = [f"{s} {k}" for s, k in table.index]
    btc = [f"BTCUSDT {k}" for k in MODELS]
    table["p Holm (BTC)"] = np.nan
    table.loc[btc, "p Holm (BTC)"] = evaluate.holm(table.loc[btc, "p"].astype(float).to_numpy())
    table = table.rename_axis("coin, model")
    beats = [k for k in MODELS if table.loc[f"BTCUSDT {k}", "p Holm (BTC)"] < CONFIG["alpha"]
             and all(table.loc[f"{s} {k}", "mean QLIKE"] < table.loc[f"{s} RW30", "mean QLIKE"]
                     for s in CONFIG["symbols"][1:])]
    gp = params["BTCUSDT"]
    pd.concat({s: f for s, f in all_f.items()}, names=["symbol"]).to_parquet(OUT / "vol_forecasts.parquet")

    rep = [
        "# Research article 8 — forecasting tomorrow's volatility\n",
        "## Question\n",
        "Do EWMA, GARCH(1,1) or HAR-RV forecast the next day's variance better than the simple 30-day average?\n",
        "## Method\n",
        "Declared before any forecast was computed: `research/article8/design.md`. Data: "
        + ", ".join(CONFIG["symbols"]) + " daily, 2021-01-01 → 2025-12-02 (holdout excluded); forecasts evaluated "
        f"from {CONFIG['start']}. Truth = realized variance from M15 returns. Loss QLIKE (lower = better); "
        f"Diebold–Mariano vs RW30, Newey–West {CONFIG['dm_lags']} lags, one-sided; Holm over 3 models on BTC.\n",
        "## Result\n", fmt(table),
        f"\nBTC GARCH parameters (monthly re-fits): α {gp.alpha.min():.3f}–{gp.alpha.max():.3f}, "
        f"β {gp.beta.min():.3f}–{gp.beta.max():.3f}, persistence α+β last fit {gp.alpha.iloc[-1] + gp.beta.iloc[-1]:.3f}.\n",
        "\n## Conclusion\n",
        (f"**Beats the 30-day baseline by the declared rule:** {', '.join(beats)}." if beats else
         "**No model beats the 30-day baseline by the declared rule.**"),
        " Article 9 sizes with GARCH as declared, whatever this result.\n",
    ]
    (OUT / "article8" / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "article8" / "report.md")


if __name__ == "__main__":
    main()
