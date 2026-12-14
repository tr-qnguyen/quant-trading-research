"""Append article 15 to research/trials.csv: one row per (asset, model) and one per gold weekend method, so every
candidate counts in the multiple-testing record (CLAUDE.md rule 6). Forecast evaluation only: no trading, so no
GROSS/NET returns and no costs. Run once, after run.py: python -m research.article15.log_trials
Note: T00223-T00225 (first run, 2026-12-07) were written with the key "method" holding the session SUBSET name; the
metrics in "other" are complete. Kept as written (trials are never edited). From 2026-12-08 the params hold separate
fields "methods", "session_subset" and "dataset", checked by validate_gold_weekend_params (tests/test_trial_schema.py).
"""
import json

import pandas as pd

from lab.backtest.trials import log_trial
from research.article15.run import ASSETS, LAMBDAS, TEST, OUT

VERSION = "0.1.0"
METRICS = ["QLIKE (x>0)", "gain vs RW30", "gain vs EWMA94", "Holm p vs RW30", "Holm p vs EWMA94", "MZ slope",
           "exceed 1.96 (5%)", "Kupiec p 5%"]
DATA = {"BTC": "processed BTCUSDT_last_1d + BTCUSDT_last_15m (Binance perp, last price)",
        "NQ": "processed NDX_1d (Yahoo ^NDX cash index)", "ES": "processed SPX_1d (Yahoo ^GSPC cash index)",
        "GOLD": "data/raw/yahoo/GLD_chart_2026-12-07.json (GLD ETF, NYSE sessions)"}
HASH = {"BTC": ["BTCUSDT_last_1d", "BTCUSDT_last_15m"], "NQ": ["NDX_1d"], "ES": ["SPX_1d"],
        "GOLD": ["data\\raw\\yahoo\\GLD_chart_2026-12-07.json"]}


def main():
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    sha = json.loads((OUT / "data_audit.json").read_text(encoding="utf-8"))["sha256"]
    ids = []
    for asset, cfg in ASSETS.items():
        val = pd.read_csv(OUT / f"validation_{asset}.csv", index_col=0)
        test = pd.read_csv(OUT / f"test_{asset}.csv", index_col=0)
        s = summary[asset]
        for model in val.index:
            params = {"asset": asset, "model": model, "data": DATA[asset], "train": cfg["train"], "validation": cfg["val"],
                      "test (opened holdout)": TEST, "refit": "monthly, expanding window", "min_days": cfg["min_days"],
                      "truth": "15m realized variance" if asset == "BTC" else "squared daily log return"}
            if model == "EWMA-opt":
                params.update(lambda_grid=[float(LAMBDAS[0]), float(LAMBDAS[-1]), len(LAMBDAS)], lambda_chosen=s["lambda_opt"])
            ids.append(log_trial({
                "strategy": "a15_vol_forecast", "strategy_version": VERSION, "status": "ok", "timeframe": "1d",
                "data_start": s["first"], "data_end": s["last"],
                "data_hash": "+".join(sha[k][:16] for k in HASH[asset]), "params": params,
                "costs": "n/a: forecast evaluation, no trading",
                "other": {"validation": {m: val.loc[model, m] for m in METRICS if m in val},
                          "test": {m: test.loc[model, m] for m in METRICS if m in test},
                          "decision": f"{s['choice']}: {s['reason']}"}}))
    gw = pd.read_csv(OUT / "gold_weekend.csv", index_col=0)
    for subset in gw.index:                    # one row per session subset; each holds methods A, B and C
        ids.append(log_trial(gold_weekend_record(subset, gw.loc[subset])))
    print("logged", ids[0], "->", ids[-1], f"({len(ids)} rows)")


GOLD_METHODS = ["A calendar days", "B folded weekend return", "C session realized variance"]
GOLD_SUBSETS = ["all sessions", "Mondays (weekend + Monday)", "Tue-Fri"]
GOLD_PARAM_KEYS = {"methods", "session_subset", "dataset", "model", "truth"}


def validate_gold_weekend_params(params):
    """Schema of the article 15 gold-weekend trial params: methods, session subset and dataset are separate fields.
    Raises ValueError on the old layout (T00223-T00225 put the session subset under 'method')."""
    if set(params) != GOLD_PARAM_KEYS:
        raise ValueError(f"gold weekend params keys {sorted(params)} != {sorted(GOLD_PARAM_KEYS)}")
    if params["methods"] != GOLD_METHODS:
        raise ValueError(f"methods must list {GOLD_METHODS}")
    if params["session_subset"] not in GOLD_SUBSETS:
        raise ValueError(f"unknown session subset {params['session_subset']!r}")
    return params


def gold_weekend_record(subset, row):
    params = validate_gold_weekend_params({
        "methods": GOLD_METHODS, "session_subset": subset, "model": "EWMA 0.94",
        "dataset": "Binance USD-M XAUUSDT perp klines 1d + 15m, data/raw/binance_api/article15/",
        "truth": "15m realized variance per Mon-Fri session"})
    return {"strategy": "a15_gold_weekend", "strategy_version": VERSION, "status": "ok", "timeframe": "1d sessions",
            "data_start": "2026-01-23", "data_end": "2026-12-04",
            "data_hash": "see research/article15/output/data_audit.json (XAUUSDT klines)", "params": params,
            "costs": "n/a: forecast evaluation, no trading",
            "other": {k: (float(v) if isinstance(v, (int, float)) else str(v)) for k, v in row.items()}}


if __name__ == "__main__":
    main()
