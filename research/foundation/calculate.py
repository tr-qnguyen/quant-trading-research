"""Milestone A calculation layer: momentum and volatility for BTC, NQ, ES, GOLD in one long output schema.

Run: python -m research.foundation.calculate  ->  research/foundation/output/calc/indicators.parquet (+ latest.csv)

Formulas are the ones of the foundation audit and the dashboard (no new indicator, no new parameter):
- ROC_n,t   = sum of valid daily log returns over rows t-n+1..t (NaN if < 90 % valid), n in 130/65/14/2 rows.
- z_n,t     = ROC_n,t / (sigma_t * sqrt(m)), sigma_t = EWMA(0.94) of returns <= t, m = valid returns in the window.
- sigma_fc  = the dashboard variance model's forecast for the NEXT observation, known at close t:
              EWMA 0.94 (BTC, GOLD on the session clock), GJR-GARCH(1,1)-normal refit monthly, expanding window
              (NQ, ES; lab.signals.volatility.garch_family_forecast).
- rv_21     = realised volatility sqrt(mean r^2) over the last 21 observations <= t (looks back, not a forecast).
sigma is a risk estimate (typical size of the next move); it is not a maximum loss and not a tail guarantee.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from lab.signals import volatility as vol
from research.foundation import series
from research.foundation.momentum.run import features
from research.foundation.volatility.run import gold_session_frame

OUT = Path(__file__).resolve().parent / "output" / "calc"
HORIZONS = (130, 65, 14, 2)
RV_WINDOW = 21
GJR_MIN_DAYS = 750                      # first GJR fit after 750 returns (article 15, dashboard)
SCHEMA = ["asset", "instrument_key", "instrument", "source", "role", "timeframe", "close_time", "available_at",
          "indicator", "parameter", "value", "unit", "periods_per_year", "data_quality"]

# key -> (asset, role, timeframe, variance model, periods per year used to annualise)
INSTRUMENTS = {
    "BTC": ("BTC", "target", "1d UTC day", "EWMA94", 365),
    "NQ_FUT": ("NQ", "target", "1d CME session (17:00 New York close)", "GJR-N", 252),
    "ES_FUT": ("ES", "target", "1d CME session (17:00 New York close)", "GJR-N", 252),
    "QQQ_PERP": ("QQQ", "target", "1d UTC day (24/7 venue)", "EWMA94", 365),
    "GOLD_PERP": ("GOLD", "research only", "1d UTC day; volatility on Mon-Fri sessions (weekend folded into Monday)",
                  "EWMA94-session", 252),
    "NQ_CASH": ("NQ", "reference: cash index, not futures", "1d NYSE session (16:00 New York close)", "GJR-N", 252),
    "ES_CASH": ("ES", "reference: cash index, not futures", "1d NYSE session (16:00 New York close)", "GJR-N", 252),
    "GOLD_ETF": ("GOLD", "proxy: GLD ETF, not XAUUSDT", "1d NYSE session", "EWMA94", 252),
    "GOLD_FUT": ("GOLD", "proxy: GC=F futures, roll not modelled, not XAUUSDT", "1d CME session", "EWMA94", 252),
}
SOURCE = {"BTC": "Binance data.binance.vision archive + REST (data/processed/BTCUSDT_last_1d)",
          "QQQ_PERP": "Binance fapi/v1/klines raw (data/raw/binance_api/qqqusdt_20261209)",
          "GOLD_PERP": "Binance fapi/v1/klines raw (data/raw/binance_api/agent1_20261209)",
          "NQ_CASH": "Yahoo chart API (data/processed/NDX_1d)", "ES_CASH": "Yahoo chart API (data/processed/SPX_1d)"}


def source_of(key):
    return SOURCE.get(key, "Yahoo chart API raw (data/raw/yahoo/agent1_20261209)")


def with_next_slot(r, step):
    """Append an empty observation after the last one, so a forecast function returns the forecast for it."""
    return pd.concat([r, pd.Series([np.nan], index=[r.index[-1] + step])])


def variance_forecast(r, model):
    """Value at t = variance forecast for observation t from returns before t; last row = next observation."""
    if model.startswith("EWMA94"):
        return vol.ewma_variance(r ** 2, 0.94)
    if model == "GJR-N":
        h, _ = vol.garch_family_forecast(r.fillna(0.0), asym=True, dist="normal", min_days=GJR_MIN_DAYS)
        return h
    raise ValueError(f"unknown model {model}")


def long_rows(frame, key, quality):
    asset, role, timeframe, _, ppy = INSTRUMENTS[key]
    out = frame.melt(id_vars=["close_time", "available_at"], var_name="col", value_name="value")
    out[["indicator", "parameter", "unit"]] = out["col"].str.split("|", expand=True)
    out = out.drop(columns="col")
    out["asset"], out["instrument_key"], out["instrument"] = asset, key, series.INSTRUMENTS[key]
    out["source"], out["role"], out["timeframe"], out["periods_per_year"] = source_of(key), role, timeframe, ppy
    out["data_quality"] = np.where(out["value"].isna(), "insufficient_or_excluded_data", quality)
    return out[SCHEMA]


def momentum_block(df):
    cols = {}
    for n in HORIZONS:
        f = features(df, n)
        cols[f"roc|n={n}|log return over n rows"] = f["roc"]
        cols[f"z|n={n}|sd units"] = f["z"]
    out = pd.DataFrame(cols)
    out.insert(0, "available_at", df.index)          # known at the close of the bar it is stamped on
    out.insert(0, "close_time", df.index)
    return out.reset_index(drop=True)


def volatility_block(key, df):
    """Calendar clock (all but GOLD_PERP): one observation per bar, NaN returns (roll, gap, excluded) skipped."""
    _, _, _, model, ppy = INSTRUMENTS[key]
    r = df["ret"].dropna()
    # shortcut: next slot = next weekday for exchange-traded series (holidays ignored); it only labels the forecast
    step = pd.Timedelta(days=1) if key == "BTC" else pd.offsets.BDay(1)
    h = variance_forecast(with_next_slot(r, step), model)
    known_at = pd.Series(r.index, index=r.index).reindex(h.index).shift(1)   # forecast for t is known at close t-1
    forecast = pd.DataFrame({"close_time": h.index, "available_at": known_at.to_numpy(),
                             f"sigma_fc|model={model};for=close_time|daily sd of log return": np.sqrt(h.to_numpy()),
                             f"sigma_fc_ann|model={model};x sqrt({ppy})|annualised sd": np.sqrt(h.to_numpy() * ppy)})
    rv = np.sqrt((r ** 2).rolling(RV_WINDOW).mean())
    realised = pd.DataFrame({"close_time": r.index, "available_at": r.index,
                             f"rv|window={RV_WINDOW}|daily sd of log return, realised": rv.to_numpy()})
    return [forecast, realised]


def gold_session_block(df):
    """XAUUSDT on the dashboard session clock: v = session sum of daily r^2; EWMA forecast per session."""
    s = gold_session_frame(df)
    s = s[s["complete"]]
    v = s["v"]
    h = vol.ewma_variance(with_next_slot(v, pd.Timedelta(days=3 if v.index[-1].day_of_week == 4 else 1)), 0.94)
    rv = np.sqrt(v.rolling(RV_WINDOW).mean())
    rv_close = pd.DatetimeIndex(v.index).tz_localize("UTC") + pd.Timedelta(days=1)
    # session date (New York-free naive date of the UTC day); close of that session = next UTC midnight
    close_time = pd.DatetimeIndex(h.index).tz_localize("UTC") + pd.Timedelta(days=1)
    known_at = pd.Series(close_time).shift(1)               # forecast for a session is known at the previous close
    forecast = pd.DataFrame({"close_time": close_time, "available_at": known_at.to_numpy(),
                             "sigma_fc|model=EWMA94-session;for=close_time|session sd of log return":
                                 np.sqrt(h.to_numpy()),
                             "sigma_fc_ann|model=EWMA94-session;x sqrt(252)|annualised sd": np.sqrt(h.to_numpy() * 252)})
    realised = pd.DataFrame({"close_time": rv_close, "available_at": rv_close,
                             f"rv|window={RV_WINDOW} sessions|session sd of log return, realised": rv.to_numpy()})
    return [forecast, realised]


def calculate(key, df=None):
    """All indicators of one instrument in the long schema. df: loader frame (close_time index, close, ret)."""
    df = series.LOADERS[key]() if df is None else df
    quality = "ok_post_cutoff_opened_holdout" if df.attrs.get("after_holdout_cutoff") else "ok"
    vol_frames = gold_session_block(df) if key == "GOLD_PERP" else volatility_block(key, df)
    rows = pd.concat([long_rows(f, key, quality) for f in [momentum_block(df), *vol_frames]], ignore_index=True)
    rows.attrs = dict(df.attrs)
    return rows


def main(keys=None):
    OUT.mkdir(parents=True, exist_ok=True)
    frames, notes = [], {}
    for key in keys or INSTRUMENTS:
        rows = calculate(key)
        frames.append(rows)
        notes[key] = {k: v for k, v in rows.attrs.items()}
        print(key, len(rows), rows["close_time"].min(), rows["close_time"].max(), notes[key])
    out = pd.concat(frames, ignore_index=True)
    out.to_parquet(OUT / "indicators.parquet", index=False)
    latest = (out.dropna(subset=["value"]).sort_values("close_time")
              .groupby(["instrument_key", "indicator", "parameter"], as_index=False).tail(1))
    latest.to_csv(OUT / "latest.csv", index=False)
    (OUT / "loader_notes.json").write_text(json.dumps(notes, indent=1, default=str), encoding="utf-8")
    return out


if __name__ == "__main__":
    main(sys.argv[1:] or None)
