"""Phase 3 dashboard status (design.md section 6): one block per asset with momentum by horizon, volatility forecast,
regime, FHS intervals, validation status, data freshness and BLOCKED flags. No trading signal is shown unless a
momentum cell passed its rule (none did). Uses the latest closed daily bars (display only, never for research).

Run: python -m research.phase3.dashboard   -> research/phase3/output/dashboard_status.json and .md
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.binance import fetch_klines_api
from research.foundation.momentum.run import ewma_sigma
from research.phase3 import lib
from research.phase3.run import NS, OUT, clean

ROOT = Path(__file__).resolve().parents[2]
SYMBOLS = {"BTC": "BTCUSDT", "QQQ": "QQQUSDT"}
LOOKBACK_DAYS = 1100
LEVELS = (0.8, 0.9, 0.98)


def latest_closes(symbol, now):
    end = now.floor("D")                                    # bars opening before today 00:00 UTC are closed
    raw = ROOT / "data" / "raw" / "binance_api" / f"phase3_dashboard_{end:%Y%m%d}"
    bars = fetch_klines_api(symbol, "1d", end - pd.Timedelta(days=LOOKBACK_DAYS), end, "last", raw)
    close = bars["close"].astype(float)
    close.index = pd.DatetimeIndex(close.index.tz_localize(None) if close.index.tz else close.index, name="date")
    return close


TOUCH_LEVELS = (2, 3, 5, 10)


def fhs_band(close, sigma_1d, pool, horizons=(1, 2, 5), n=20000, seed=20261210):
    """FHS-EWMA simulation from today's sigma (the method with the best tail calibration in phase 3 on BTC)."""
    rng = np.random.default_rng(seed)
    sims = lib.sim_fhs_ewma(sigma_1d ** 2, pool, max(horizons), n, rng).cumsum(axis=1)
    last = float(close.iloc[-1])
    out = {}
    for H in horizons:
        x = sims[:, H - 1]
        out[f"{H}d"] = {f"{int(c * 100)}%": {"log_return": [float(np.quantile(x, (1 - c) / 2)), float(np.quantile(x, (1 + c) / 2))],
                                            "price": [last * math.exp(np.quantile(x, (1 - c) / 2)),
                                                      last * math.exp(np.quantile(x, (1 + c) / 2))]}
                        for c in LEVELS}
    # touch probabilities on daily closes only: intraday wicks touch more often, so these are lower bounds
    for H in horizons:
        path = sims[:, :H]
        out[f"{H}d"]["touch_close_basis"] = {f"{k}%": {"down": float((path.min(1) <= math.log(1 - k / 100)).mean()),
                                                        "up": float((path.max(1) >= math.log(1 + k / 100)).mean())}
                                              for k in TOUCH_LEVELS}
    return out


def normal_band(close, sigma_1d, horizons=(1, 2)):
    from statistics import NormalDist
    last = float(close.iloc[-1])
    out = {}
    for H in horizons:
        out[f"{H}d"] = {}
        for c in LEVELS:
            q = NormalDist().inv_cdf((1 + c) / 2) * sigma_1d * math.sqrt(H)
            out[f"{H}d"][f"{int(c * 100)}%"] = {"log_return": [-q, q], "price": [last * math.exp(-q), last * math.exp(q)]}
    return out


def block(asset, close, res, now):
    df = pd.DataFrame({"close": close, "ret": np.log(close).diff()})
    mom = {}
    for n in NS:
        s = lib.momentum_signals(df, n, 365).iloc[-1]
        mom[n] = {"roc_pct": float(s.roc * 100) if np.isfinite(s.roc) else None,
                  "z": float(s.z) if np.isfinite(s.z) else None, "pct_rank": float(s.pct + 0.5) if np.isfinite(s.pct) else None}
    sig = ewma_sigma(df.ret)
    sigma_ewma = float(sig.iloc[-1])
    v = res.get("volatility", {})
    model = v.get("recommended", "EWMA94")
    r = df.ret.dropna()
    sigma_rw30 = float(np.sqrt((r.tail(30) ** 2).mean()))
    sigma = sigma_rw30 if model == "RW30" else sigma_ewma
    past = sig.dropna().iloc[-731:-1]
    pct = float((past < sigma_ewma).mean() * 100) if len(past) >= 250 else None
    regime = None if pct is None else "LOW" if pct < 20 else "HIGH" if pct > 80 else "NORMAL"
    pool = (df.ret / sig.shift(1)).dropna().to_numpy()
    fhs_ok = len(pool) >= 250
    m = res.get("momentum", {})
    age_h = (now - (close.index[-1] + pd.Timedelta(days=1)).tz_localize("UTC")).total_seconds() / 3600
    unc = v.get("per_model", {}).get(model, {}).get("uncertainty_abs_z_q10_q90")
    return {
        "asset": asset, "instrument": res.get("instrument"), "display_data": f"{SYMBOLS[asset]} 1d last price via REST, closed bars only (research used the pre-cutoff archive)", "evidence_label": res.get("max_label"),
        "data_freshness": {"last_closed_bar_utc_day": str(close.index[-1].date()), "age_hours_since_close": round(age_h, 1),
                           "stale": age_h > 30},
        "momentum": mom,
        "directional_bias": "NONE: no momentum cell passed its rule (phase 3 trial "
                            f"{res.get('momentum_trial')}); values are descriptive" if not m.get("any_predictive")
                            else "see report",
        "momentum_state": lib.momentum_states(pd.Series([mom[65]["z"] or np.nan]), pd.Series([mom[14]["z"] or np.nan])).iloc[0],
        "volatility": {"model": model, "model_reason": v.get("recommend_reason"),
                       "sigma_1d_pct": sigma * 100, "sigma_2d_pct": sigma * math.sqrt(2) * 100,
                       "sigma_annual_pct": sigma * math.sqrt(365) * 100,
                       "historical_rv21_pct": float(np.sqrt((r.tail(21) ** 2).mean()) * 100),
                       "percentile_vs_730d": pct, "regime": regime,
                       "forecast_uncertainty": {"abs_z_q10_q90_oos": unc,
                                                "meaning": "80 % of realised |daily return| / sigma fell in this range"
                                                           " in the out-of-sample window"},
                       "status": "PARTIAL: beats RW30 (Holm) on reused data; Normal tails under-stated"
                       if asset == "BTC" else "EXPLORATORY: 214 scored days, EWMA not better than RW30"},
        "probability_band": {"method": "FHS-EWMA simulation (20 000 paths)" if fhs_ok else
                           "Normal (FHS BLOCKED: < 250 standardized residuals); tails likely under-stated",
                           "bands": fhs_band(close, sigma_ewma, pool) if fhs_ok else normal_band(close, sigma),
                           "warning": "probability bands for the close, not price targets; intraday extremes go further"},
        "validation_status": {"momentum": "NOT VALIDATED" + (", underpowered" if asset == "BTC" else " (EXPLORATORY sample)"),
                              "volatility": "PARTIAL" if asset == "BTC" else "EXPLORATORY",
                              "momentum_x_volatility": "NOT VALIDATED" if asset == "BTC" else "BLOCKED (< 250 sigma history)",
                              "montecarlo_paths": "PARTIAL (FHS-EWMA calibrated at 1-2 days)" if asset == "BTC"
                              else "BLOCKED (< 250 residuals)",
                              "montecarlo_trades": "STRATEGY_NOT_VALIDATED"},
        "trade_signal": "NONE (no validated model)",
    }


def main():
    now = pd.Timestamp.now(tz="UTC")
    out = {"generated_utc": now.isoformat(), "assets": {}}
    for asset, sym in SYMBOLS.items():
        res_path = OUT / asset / "results.json"
        res = json.loads(res_path.read_text(encoding="utf-8")) if res_path.exists() else {}
        try:
            out["assets"][asset] = block(asset, latest_closes(sym, now), res, now)
        except Exception as e:                       # network or data failure: shown as BLOCKED, never hidden
            out["assets"][asset] = {"asset": asset, "status": "BLOCKED", "reason": repr(e)}
    xg = OUT / "XAU" / "gate.json"
    gate = json.loads(xg.read_text(encoding="utf-8")) if xg.exists() else {}
    xres = OUT / "XAU" / "results.json"
    out["assets"]["XAU"] = {"asset": "XAU", "instrument": "Dukascopy XAUUSD spot (research history only, no live feed here)",
                            "status": "OK (reference only)" if gate.get("all_pass") else "BLOCKED",
                            "gate": {g: gate.get(g, {}).get("pass") for g in ("G1", "G2", "G3", "G4", "G5", "G6", "G7")},
                            "results_available": xres.exists(), "trade_signal": "NONE"}
    (OUT / "dashboard_status.json").write_text(json.dumps(clean(out), indent=1, default=str), encoding="utf-8")
    print(json.dumps(clean(out), indent=1, default=str)[:7000])


if __name__ == "__main__":
    main()
