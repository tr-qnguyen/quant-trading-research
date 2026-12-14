"""QQQUSDT perpetual: data audit, ETF tracking check, descriptive momentum / volatility diagnostics.

Every bar of QQQUSDT is after the 2025-12-03 holdout cutoff and the history is about 245 days, so nothing here can
validate a signal: the output is descriptive and the verdicts are BLOCKED by sample size. No NQ / QQQ-ETF result is
transferred to this instrument.

Run: python -m research.qqqusdt.run
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.backtest.trials import data_hash, log_trial
from lab.data.binance import fetch_klines_api
from lab.data.store import load
from research.foundation import calculate, series

OUT = Path(__file__).parent / "output"
MIN_VOL_DAYS = 500        # same threshold as the foundation volatility rule (N >= 500 scored days)
MIN_MOM_YEARS = 5         # foundation momentum needs multi-year samples; NQ_ES_DATA_OPTIONS.md section 3


def hourly(price):
    return fetch_klines_api("QQQUSDT", "1h", *series.QQQ_FETCH, price, series.QQQ_RAW)


def audit():
    h, m = hourly("last"), hourly("mark")
    grid = pd.date_range(h.index.min(), h.index.max(), freq="h", tz="UTC")
    local = h.index.tz_convert("America/New_York")
    weekend = local.dayofweek >= 5
    r = np.log(h["close"]).diff()
    j = h["close"].to_frame("last").join(m["close"].rename("mark"), how="inner")
    f = series.qqqusdt_funding()
    gaps = f.index.to_series().diff().dt.round("min").value_counts()
    return {
        "hourly_bars": len(h), "first_bar_open": str(h.index.min()), "last_bar_open": str(h.index.max()),
        "missing_hours": int(len(grid.difference(h.index))), "zero_volume_hours": int((h["volume"] == 0).sum()),
        "flat_hours": int((h["high"] == h["low"]).sum()),
        "weekend_hour_share": float(weekend.mean()),
        "mean_abs_hourly_ret_weekend": float(r[weekend].abs().mean()),
        "mean_abs_hourly_ret_weekday": float(r[~weekend].abs().mean()),
        "last_vs_mark_abs_rel_p99": float((j["last"] / j["mark"] - 1).abs().quantile(0.99)),
        "last_vs_mark_abs_rel_max": float((j["last"] / j["mark"] - 1).abs().max()),
        "funding_events": len(f), "funding_interval_counts": {str(k): int(v) for k, v in gaps.items()},
        "funding_mean_per_event": float(f["rate"].mean()), "funding_abs_max": float(f["rate"].abs().max()),
        "funding_sum_per_365d_long_pays": float(f["rate"].sum() * 365 / ((f.index.max() - f.index.min()).days or 1)),
    }


def etf_tracking():
    """Perp last price at the ETF close hour vs QQQ ETF close (unadjusted close_raw). Different instruments: the perp
    trades 24/7 against a USDT price, the ETF only in the NYSE session; this measures how closely the perp follows."""
    h = hourly("last")
    perp_at = h["close"].copy()
    perp_at.index = perp_at.index + pd.Timedelta(hours=1)  # close time of the hourly bar
    etf = load("QQQ_1d", include_holdout=True)["close_raw"]  # data audit only, opened-holdout period; not used for any signal choice
    both = pd.concat([etf.rename("etf"), perp_at.rename("perp")], axis=1, join="inner").dropna()
    ret = np.log(both).diff().dropna()
    prem = both["perp"] / both["etf"] - 1
    return {"common_days": len(both), "first": str(both.index.min()), "last": str(both.index.max()),
            "daily_ret_corr": float(ret.corr().iloc[0, 1]),
            "tracking_error_daily_std": float((ret["perp"] - ret["etf"]).std()),
            "premium_mean": float(prem.mean()), "premium_abs_p95": float(prem.abs().quantile(0.95))}


def diagnostics():
    df = series.LOADERS["QQQ_PERP"]()
    rows = calculate.calculate("QQQ_PERP", df)
    wide = rows.pivot_table(index="close_time", columns=["indicator", "parameter"], values="value")
    sigma = wide[("sigma_fc", "model=EWMA94;for=close_time")]
    r = df["ret"]
    z2 = (r / sigma).pow(2).dropna()
    rw30 = r.pow(2).rolling(30).mean().shift(1)
    pair = pd.concat([r.pow(2), sigma.pow(2), rw30], axis=1, keys=["r2", "ewma", "rw30"]).dropna()
    qlike = lambda v: float((np.log(v) + pair["r2"] / v).mean())
    nxt = r.shift(-1)
    ic = {}
    for n in (2, 14, 65, 130):
        x = wide[("z", f"n={n}")].reindex(r.index)
        ok = x.notna() & nxt.notna()
        ic[f"n={n}"] = {"n_obs": int(ok.sum()),
                        "spearman_ic_h1": float(x[ok].rank().corr(nxt[ok].rank())) if ok.sum() > 2 else None,
                        "min_detectable_ic_approx": float(2 / np.sqrt(ok.sum())) if ok.sum() else None}
    return df, {
        "daily_returns": int(r.notna().sum()), "first_close": str(df.index.min()), "last_close": str(df.index.max()),
        "vol": {"scored_days": len(z2), "mean_z2": float(z2.mean()), "share_abs_z_gt_2_576": float((z2 > 2.576 ** 2).mean()),
                "qlike_ewma94": qlike(pair["ewma"]), "qlike_rw30": qlike(pair["rw30"]), "paired_days": len(pair)},
        "momentum_ic_next_day": ic,
    }


def main():
    OUT.mkdir(exist_ok=True)
    a, t = audit(), etf_tracking()
    df, d = diagnostics()
    verdict = {
        "L1": "READY (indicators computed and covered by the foundation calculation tests)",
        "L2_volatility": "BLOCKED" if d["vol"]["scored_days"] < MIN_VOL_DAYS else "TO_TEST",
        "L2_momentum": "BLOCKED" if d["daily_returns"] < MIN_MOM_YEARS * 365 else "TO_TEST",
        "reason": f"{d['daily_returns']} daily returns (< {MIN_VOL_DAYS} scored days, < {MIN_MOM_YEARS} years), "
                  "all after the opened holdout cutoff",
    }
    res = {"audit": a, "etf_tracking": t, "diagnostics": d, "verdict": verdict}
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    raw_files = sorted(series.QQQ_RAW.glob("fapi_v1_klines_*interval=1d*.json"))
    tid = log_trial({"strategy": "qqqusdt_foundation_descriptive", "strategy_version": "1.0", "status": "ok",
                     "timeframe": "1d (+1h audit)", "data_start": d["first_close"][:10], "data_end": d["last_close"][:10],
                     "data_hash": data_hash(raw_files), "params": {"horizons": [130, 65, 14, 2], "vol_model": "EWMA94",
                                                                  "min_vol_days": MIN_VOL_DAYS, "min_mom_years": MIN_MOM_YEARS},
                     "costs": "none (descriptive, no trades)", "gross": "", "net": "",
                     "other": {"verdict": verdict, "mean_z2": d["vol"]["mean_z2"], "etf_corr": t["daily_ret_corr"]}})
    print(tid, json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
