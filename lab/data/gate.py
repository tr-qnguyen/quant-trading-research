"""Data quality gate: runs on a bar frame before the calculation engine and the board use it. Report only: it never
repairs, fills or drops data. The caller decides what a status blocks (the board shows no number on STALE / INVALID).

Status vocabulary, shared with lab/data/collector_health.py:
  HEALTHY   every check passed
  DEGRADED  usable, with a warning (outlier bars, source mismatch, a reference that could not be checked)
  STALE     structurally fine but the last closed bar is too old
  INVALID   not fit for use (schema, timestamps, gaps, duplicates, OHLC, unsupported instrument, too little history)
"""
import numpy as np
import pandas as pd

from lab.data.quality import check_candles

HEALTHY, DEGRADED, STALE, INVALID = "HEALTHY", "DEGRADED", "STALE", "INVALID"
UNSUPPORTED = "UNSUPPORTED"          # a dataset the venue does not offer for the instrument: not missing, not zero
ORDER = [HEALTHY, DEGRADED, STALE, INVALID]
BLOCKING = {STALE, INVALID}
OHLC = ["open", "high", "low", "close"]

# What Binance USD-M offers per instrument, checked against collected data on 2026-12-15 (derivs.sqlite holds OI,
# funding and liquidation rows for all three). Deribit DVOL exists for BTC only. Anything not listed is unsupported.
INSTRUMENTS = {
    "BTCUSDT": {"klines": True, "mark_klines": True, "funding": True, "oi_5m": True, "liquidations": True, "dvol": True},
    "XAUUSDT": {"klines": True, "mark_klines": True, "funding": True, "oi_5m": True, "liquidations": True, "dvol": False},
    "QQQUSDT": {"klines": True, "mark_klines": True, "funding": True, "oi_5m": True, "liquidations": True, "dvol": False},
}


def supports(symbol, dataset):
    return bool(INSTRUMENTS.get(symbol, {}).get(dataset))


def worst(statuses):
    s = [x for x in statuses if x in ORDER]
    return max(s, key=ORDER.index) if s else HEALTHY


def _check(name, status, detail):
    return {"check": name, "status": status, "detail": detail}


def check_bars(bars, now, symbol, freq="15min", max_age_min=30, min_days=365, mark_price=None, mark_tol=0.01,
               outlier_days=7, outlier_z=30.0):
    """Ten checks on closed OHLC bars of a 24/7 venue. mark_price: an independent live reference (Binance mark) for
    the source-consistency check. Returns {"status", "checks": [...], "last_bar_end"}."""
    step = pd.Timedelta(freq)
    checks = [_check("instrument_support", HEALTHY if supports(symbol, "klines") else INVALID,
                     f"{symbol} klines {'supported' if supports(symbol, 'klines') else 'not in the instrument list'}")]
    missing_cols = [c for c in OHLC if c not in getattr(bars, "columns", [])]
    if missing_cols or len(bars) == 0:
        checks.append(_check("schema", INVALID, f"missing columns {missing_cols}" if missing_cols else "no rows"))
        return {"status": INVALID, "checks": checks, "last_bar_end": None}
    numeric = all(pd.api.types.is_float_dtype(bars[c]) or pd.api.types.is_integer_dtype(bars[c]) for c in OHLC)
    checks.append(_check("schema", HEALTHY if numeric else INVALID, "OHLC numeric" if numeric else "non-numeric OHLC"))

    idx = bars.index
    utc = isinstance(idx, pd.DatetimeIndex) and idx.tz is not None and str(idx.tz) == "UTC"
    if not utc:
        checks.append(_check("timestamp", INVALID, f"index must be a UTC DatetimeIndex, got {getattr(idx, 'tz', None)}"))
        return {"status": INVALID, "checks": checks, "last_bar_end": None}
    off = int((idx != idx.floor(freq)).sum())
    ordered = idx.is_monotonic_increasing
    checks.append(_check("timestamp", INVALID if off or not ordered else HEALTHY,
                         f"{off} bars off the {freq} grid, {'increasing' if ordered else 'NOT increasing'}"))
    dup = int(idx.duplicated().sum())
    checks.append(_check("duplicates", INVALID if dup else HEALTHY, f"{dup} duplicate timestamps"))
    missing = pd.date_range(idx.min(), idx.max(), freq=freq).difference(idx)
    checks.append(_check("missing_intervals", INVALID if len(missing) else HEALTHY,
                         f"{len(missing)} missing {freq} bars" + (f", first {missing[0]}" if len(missing) else "")))

    px = bars[OHLC]
    o, h, l, c = (px[k] for k in OHLC)
    bad = int((px.isna().any(axis=1) | (px <= 0).any(axis=1) | (h < np.maximum(o, c)) | (l > np.minimum(o, c))).sum())
    checks.append(_check("ohlc", INVALID if bad else HEALTHY, f"{bad} bars with NaN, non-positive or inconsistent OHLC"))

    # Warning only, real crashes trigger it. Robust z over 30 days; 30 (not the report's 10) because z 10-25 15m moves
    # around US releases are routine on all three assets (checked 2026-11/12): BTC 30 z is about 5-6% in 15 minutes.
    recent = bars[idx >= idx.max() - pd.Timedelta(days=30)]
    iss = check_candles(recent, None, outlier_z=outlier_z)
    out = iss[(iss.check == "outlier") & (pd.to_datetime(iss.time, utc=True) >= now - pd.Timedelta(days=outlier_days))]
    checks.append(_check("anomalies", DEGRADED if len(out) else HEALTHY,
                         f"{len(out)} bars with |log return| > {outlier_z:g} robust z in the last {outlier_days} days"))

    last_end = idx.max() + step
    age = (now - last_end).total_seconds() / 60
    checks.append(_check("freshness", STALE if age > max_age_min else HEALTHY,
                         f"last closed bar ended {age:.0f} min before {now:%Y-%m-%d %H:%M} UTC (limit {max_age_min})"))

    if mark_price is None or not np.isfinite(mark_price):
        checks.append(_check("source_consistency", DEGRADED, "no independent reference price: not checked"))
    else:
        dev = float(c.iloc[-1] / mark_price - 1)
        checks.append(_check("source_consistency", DEGRADED if abs(dev) > mark_tol else HEALTHY,
                             f"last close vs live mark price {dev:+.2%} (tolerance {mark_tol:.0%})"))

    span = (last_end - idx.min()) / pd.Timedelta(days=1)
    checks.append(_check("completeness", INVALID if span < min_days else HEALTHY,
                         f"{span:.0f} days of history, model needs {min_days}"))
    return {"status": worst(x["status"] for x in checks), "checks": checks, "last_bar_end": last_end}


def reasons(result, statuses=BLOCKING):
    """Plain-text details of the checks whose status is in `statuses`."""
    return [f"{x['check']}: {x['detail']}" for x in result["checks"] if x["status"] in statuses]
