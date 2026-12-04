"""Data quality checks (SPEC section 3). REPORT only, never modify data.

Each function returns a DataFrame with columns check, time, detail — empty means no issues.
"""
import numpy as np
import pandas as pd

COLUMNS = ["check", "time", "detail"]
STANDARD_INTERVALS_H = {1.0, 2.0, 4.0, 8.0}


def _issues(rows):
    return pd.DataFrame(rows, columns=COLUMNS)


def _rows(check, times, detail=""):
    return [(check, t, detail) for t in times]


def check_candles(df, freq=None, outlier_z=10.0):
    """Check klines. freq (e.g. '1h', '4h', '1D') enables gap and grid checks; None for daily data with holidays (QQQ)."""
    idx, rows = df.index, []
    if not isinstance(idx, pd.DatetimeIndex) or idx.tz is None or str(idx.tz) != "UTC":
        rows += _rows("bad_timezone", [None], f"index must be a UTC DatetimeIndex, got tz={getattr(idx, 'tz', None)}")
    rows += _rows("duplicate_timestamp", idx[idx.duplicated()])
    rows += _rows("out_of_order", idx[1:][np.diff(idx.asi8) < 0])
    if freq and isinstance(idx, pd.DatetimeIndex) and len(idx):
        rows += _rows("off_grid", idx[idx != idx.floor(freq)], f"not on the {freq} grid — suspect timezone shift")
        full = pd.date_range(idx.min().floor(freq), idx.max(), freq=freq)
        rows += _rows("gap", full.difference(idx), f"missing {freq} bar")

    o, h, l, c = (df[k] for k in ["open", "high", "low", "close"])
    rows += _rows("missing_value", idx[df[["open", "high", "low", "close"]].isna().any(axis=1)])
    rows += _rows("non_positive_price", idx[(df[["open", "high", "low", "close"]] <= 0).any(axis=1)])
    bad = (h < np.maximum(o, c)) | (l > np.minimum(o, c))
    rows += _rows("invalid_ohlc", idx[bad], "high < max(open, close) or low > min(open, close)")

    # Outlier: |log return - median| / (1.4826·MAD) > threshold. MAD is robust to the outliers themselves.
    r = np.log(c.where(c > 0)).diff()
    med = r.median()
    mad = (r - med).abs().median()
    if mad and mad > 0:
        score = (r - med).abs() / (1.4826 * mad)
        flagged = score > outlier_z
        rows += [("outlier", t, f"log return {r[t]:+.4f}, score {score[t]:.1f}") for t in idx[flagged.to_numpy()]]
    return _issues(rows)


def check_funding(df):
    """Check funding: duplicates, missing values, irregular spacing, and list interval changes (8h->4h is valid)."""
    idx, rows = df.index, []
    rows += _rows("duplicate_timestamp", idx[idx.duplicated()])
    rows += _rows("out_of_order", idx[1:][np.diff(idx.asi8) < 0])
    for col in ["rate", "mark_price"]:
        if col in df:
            rows += _rows("missing_value", idx[df[col].isna().to_numpy()], f"{col} empty")
    # Binance funding_time is off by a few ms -> round spacing before comparing.
    hours = (idx.to_series().diff().iloc[1:] / pd.Timedelta(hours=1)).round(2)
    rows += [("irregular_interval", t, f"{v} hours since previous") for t, v in hours.items()
             if v not in STANDARD_INTERVALS_H]
    std = hours[hours.isin(STANDARD_INTERVALS_H)]
    changed = std[std != std.shift()].iloc[1:]
    rows += [("interval_change", t, f"interval changed to {v} hours") for t, v in changed.items()]
    return _issues(rows)


def compare_sources(a, b, tol=1e-9, names=("A", "B")):
    """Compare two sources over the same period (e.g. vision vs API): timestamps in only one side, relative price diff > tol."""
    rows = _rows(f"only_in_{names[0]}", a.index.difference(b.index))
    rows += _rows(f"only_in_{names[1]}", b.index.difference(a.index))
    common = a.index.intersection(b.index)
    for col in a.columns.intersection(b.columns):
        x, y = a.loc[common, col], b.loc[common, col]
        rel = ((x - y).abs() / y.abs()).fillna(0)
        rows += [("price_mismatch", t, f"{col}: {x[t]} vs {y[t]}") for t in common[(rel > tol).to_numpy()]]
    return _issues(rows)


def compare_returns(a_close, b_close, tol=0.01, names=("A", "B")):
    """Compare daily returns of two price series tracking the same asset (e.g. QQQ vs the NDX index).

    Price levels differ (QQQ ≈ NDX/40) so prices are not compared directly; compare r = close_t/close_{t−1} − 1 on
    common sessions. Absolute gap > tol on a day -> suspect one side has bad data that day.
    """
    common = a_close.index.intersection(b_close.index)
    ra, rb = a_close.loc[common].pct_change(), b_close.loc[common].pct_change()
    diff = (ra - rb).abs()
    return _issues([("return_mismatch", t, f"{names[0]} {ra[t]:+.2%} vs {names[1]} {rb[t]:+.2%}")
                    for t in common[(diff > tol).to_numpy()]])


def compare_last_mark(last, mark, tol=0.01):
    """Last-price close deviates from mark price by more than tol (default 1%)."""
    common = last.index.intersection(mark.index)
    rel = (last.loc[common, "close"] / mark.loc[common, "close"] - 1).abs()
    return _issues([("last_mark_divergence", t, f"diff {rel[t]:.2%}") for t in common[(rel > tol).to_numpy()]])


def write_report(sections, path, notes=(), max_detail=20):
    """sections: {name: (data DataFrame or None, issues DataFrame)} -> Markdown file."""
    lines = ["# Data quality report", "",
             "Generated by `python -m lab.data.download`. Report only, data is NOT modified.", "",
             "| Dataset | Rows | From | To | Issues |", "|---|---|---|---|---|"]
    for name, (data, issues) in sections.items():
        counts = ", ".join(f"{k}: {v}" for k, v in issues["check"].value_counts().items()) or "none"
        if data is None or data.empty:
            lines.append(f"| {name} | — | — | — | {counts} |")
        else:
            lines.append(f"| {name} | {len(data)} | {data.index.min()} | {data.index.max()} | {counts} |")
    if notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    lines += ["", "## Details (at most %d rows per check)" % max_detail]
    for name, (_, issues) in sections.items():
        if issues.empty:
            continue
        lines += ["", f"### {name}", "", "| check | time | detail |", "|---|---|---|"]
        for _, grp in issues.groupby("check", sort=False):
            lines += [f"| {r.check} | {r.time} | {r.detail} |" for r in grp.head(max_detail).itertuples()]
            if len(grp) > max_detail:
                lines.append(f"| {grp['check'].iloc[0]} | … | {len(grp) - max_detail} more rows |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
