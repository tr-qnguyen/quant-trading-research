"""Extreme-tail check of the article 15 volatility forecasts (research/asset_data_model_review.md section M).
Descriptive, validation period only (the test year is the opened holdout); reads output/forecasts_<asset>.csv, which
holds for every day the forecasts made with data before that day, the return r and the truth x.

z = r / sigma_hat. For a calibrated normal forecast P(|z| > q) equals the nominal two-sided level. Reported:
- exceedance rate / nominal level at 5%, 1%, 0.2%, 0.1% (Kupiec p);
- empirical 99% and 99.9% quantiles of |z| vs normal 2.576 / 3.291 (ratio = factor by which sigma_hat would have
  to be multiplied to get the nominal coverage);
- the 5 non-overlapping 20-session windows with the highest realised variance (stress windows, chosen ex post from
  the truth, never used by any model): mean truth/forecast, exceedances, QLIKE gain of each model vs EWMA94;
- vol-spike onset days: |r| > 3 x the RW30 sigma known the day before.
No trial row: no model, parameter or rule is chosen here.

--source v2 reads output/v2 (estimator grid+pattern-v2) and also writes output/v2/tail_calibration.json, the versioned
artifact the dashboard reads (lab/live/presession.tail_warning): per asset the model, its estimator version, the
series, the evaluation period (validation only, never the test year), the sha256 of the forecasts file and the ratios.
The dashboard refuses (NOT VALIDATED) an artifact whose model, estimator or series differ from what it runs.
Run: python -m research.article15.tail_risk [--source v2]
"""
import argparse
import hashlib
from datetime import datetime, timezone
import json

import numpy as np
import pandas as pd

from lab.signals import volatility as vol
from research.article15 import run

LEVELS = {"5%": 1.959964, "1%": 2.575829, "0.2%": 3.090232, "0.1%": 3.290527}
MODELS = {"BTC": ["EWMA94", "GJR-N", "HAR-RV"], "NQ": ["EWMA94", "GJR-N"], "ES": ["EWMA94", "GJR-N"],
          "GOLD": ["EWMA94", "GARCH-t", "GJR-N"]}
DASHBOARD = {"BTC": "EWMA94", "GOLD": "EWMA94", "NQ": "GJR-N", "ES": "GJR-N"}
SERIES = {"BTC": "BTCUSDT-perp-1d-utc", "NQ": "NDX-yahoo-1d", "ES": "SPX-yahoo-1d", "GOLD": "GLD-yahoo-1d"}
GARCH_MODELS = {"GARCH-N", "GARCH-t", "GJR-N"}


def stress_windows(x, n=5, width=20):
    """Start dates of the n non-overlapping windows of `width` days with the highest mean truth x."""
    m = x.rolling(width).mean().shift(-(width - 1)).dropna().sort_values(ascending=False)
    picked = []
    for t in m.index:
        if all(abs((t - p).days) >= width * 7 / 5 for p in picked):
            picked.append(t)
        if len(picked) == n:
            break
    return picked


def calibration(r, h):
    z = np.abs(r / np.sqrt(h))
    out = {}
    for name, q in LEVELS.items():
        hits = z > q
        nominal = float(name.rstrip("%")) / 100
        out[f"exceed {name}"] = float(hits.mean())
        out[f"ratio {name}"] = float(hits.mean() / nominal)
        out[f"Kupiec p {name}"] = run.kupiec(hits, nominal)
    out["q99 |z|"], out["q99.9 |z|"] = float(np.quantile(z, 0.99)), float(np.quantile(z, 0.999))
    out["scale needed 1%"], out["scale needed 0.1%"] = out["q99 |z|"] / LEVELS["1%"], out["q99.9 |z|"] / LEVELS["0.1%"]
    out["max |z|"] = float(z.max())
    return out


def artifact(res, src, estimator):
    """Versioned calibration record for the dashboard (one entry per asset, the dashboard model only)."""
    assets = {}
    for asset, v in res.items():
        m = DASHBOARD[asset]
        c = v["calibration"][m]
        path = src / f"forecasts_{asset}.csv"
        assets[asset] = {"model": m, "estimator": estimator if m in GARCH_MODELS else "n/a (EWMA, no fit)",
                         "series": SERIES[asset], "evaluation": "validation", "period": v["period"], "days": v["days"],
                         "uses_test_year": False, "forecasts_file": str(path.relative_to(run.OUT.parents[2])),
                         "forecasts_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                         "ratio 1%": round(c["ratio 1%"], 2), "ratio 0.1%": round(c["ratio 0.1%"], 2),
                         "Kupiec p 1%": c["Kupiec p 1%"], "Kupiec p 0.1%": c["Kupiec p 0.1%"]}
    return {"artifact": "tail_calibration", "version": 2, "created_utc": datetime.now(timezone.utc).isoformat(),
            "script": "research/article15/tail_risk.py", "assets": assets}


def main(source=""):
    src = run.OUT / source if source else run.OUT
    res = {}
    for asset, models in MODELS.items():
        f = pd.read_csv(src / f"forecasts_{asset}.csv", index_col=0, parse_dates=True)
        v = f[run.in_period(f.index, run.ASSETS[asset]["val"])].dropna(subset=models + ["RW30", "x"])
        r, x = v.r.to_numpy(), v.x.to_numpy()
        cal = {m: calibration(r, v[m].to_numpy()) for m in models}
        L = {m: run.loss(x, v[m].to_numpy()) for m in models}
        windows = []
        for start in stress_windows(v.x):
            w = v.loc[start:].iloc[:20]
            i = v.index.get_indexer(w.index)
            row = {"start": str(start.date()), "end": str(w.index[-1].date()),
                   "realised sigma (daily)": float(np.sqrt(w.x.mean()))}
            for m in models:
                h = w[m].to_numpy()
                row[f"{m} truth/forecast"] = float((w.x / h).mean())
                row[f"{m} exceed 1%"] = int((np.abs(w.r) > LEVELS["1%"] * np.sqrt(h)).sum())
                if m != "EWMA94":
                    row[f"{m} QLIKE gain vs EWMA94"] = float((L["EWMA94"][i] - L[m][i]).mean())
            windows.append(row)
        prev_rw = v.RW30.shift(1)                                  # RW30 for day t-1 is known before day t
        onset = (np.abs(v.r) > 3 * np.sqrt(prev_rw)).to_numpy()
        on = {m: {"days": int(onset.sum()), "median |z|": float(np.median(np.abs(r[onset] / np.sqrt(v[m].to_numpy()[onset])))),
                  "share beyond 2.576": float((np.abs(r[onset]) > LEVELS["1%"] * np.sqrt(v[m].to_numpy()[onset])).mean())}
              for m in models}
        top = (np.abs(v.r) / np.sqrt(v[DASHBOARD[asset]])).sort_values(ascending=False).head(10)
        res[asset] = {"period": [str(v.index[0].date()), str(v.index[-1].date())], "days": len(v),
                      "calibration": cal, "stress_windows": windows, "vol_spike_onset": on,
                      "largest |z| (dashboard model)": {str(k.date()): round(float(z), 2) for k, z in top.items()}}
        print(f"## {asset} ({len(v)} days)")
        print(pd.DataFrame(cal).T[["ratio 1%", "Kupiec p 1%", "ratio 0.1%", "q99 |z|", "scale needed 1%", "q99.9 |z|",
                                    "scale needed 0.1%", "max |z|"]].round(3).to_string())
        print(pd.DataFrame(windows).round(3).to_string())
        print(json.dumps(on))
    (src / "tail_risk.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    if source:
        (src / "tail_calibration.json").write_text(json.dumps(artifact(res, src, vol.ESTIMATOR_VERSION), indent=1),
                                                   encoding="utf-8")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--source", default="")
    main(a.parse_args().source)
