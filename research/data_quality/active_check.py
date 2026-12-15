"""Integrity check of every dataset the active work reads (report only, data NOT modified).

Run: python -m research.data_quality.active_check  -> research/data_quality/active_check_<UTC date>.md
Uses the existing lab.data.quality checks; full history including the opened year (integrity counts only, no statistics
of returns). 24/7 perps are checked on their bar grid; exchange-hours series (QQQ, indices, Dukascopy) without a grid.
"""
from pathlib import Path

import pandas as pd

from lab.data import quality as q
from lab.data.store import load

HERE = Path(__file__).resolve().parent
CANDLES = {"BTCUSDT_last_15m": "15min", "BTCUSDT_last_1h": "1h", "BTCUSDT_last_4h": "4h", "BTCUSDT_last_1d": "1D",
           "BTCUSDT_mark_15m": "15min", "BTCUSDT_mark_1d": "1D", "XAUUSDT_last_15m": "15min",
           "QQQUSDT_last_15m": "15min", "QQQUSDT_last_1h": "1h", "XAUUSD_duka_1h": None, "QQQ_duka_1h": None,
           "QQQ_1d": None, "NDX_1d": None, "SPX_1d": None}


def summary_row(name, df, issues):
    counts = issues.check.value_counts().to_dict() if len(issues) else {}
    return {"dataset": name, "rows": len(df), "first": str(df.index[0])[:16], "last": str(df.index[-1])[:16],
            **{k: counts.get(k, 0) for k in ("gap", "duplicate_timestamp", "invalid_ohlc", "missing_value",
                                             "non_positive_price", "outlier", "bad_timezone")}}


def main():
    rows, sections = [], {}
    for name, freq in CANDLES.items():
        try:
            df = load(name, include_holdout=True)
        except FileNotFoundError:
            rows.append({"dataset": name, "rows": "missing file"})
            continue
        iss = q.check_candles(df, freq=freq)
        rows.append(summary_row(name, df, iss))
        sections[name] = (df, iss)
    fund = load("BTCUSDT_funding", include_holdout=True)
    sections["BTCUSDT_funding"] = (fund, q.check_funding(fund))
    last, mark = load("BTCUSDT_last_15m", include_holdout=True), load("BTCUSDT_mark_15m", include_holdout=True)
    lm = q.compare_last_mark(last, mark)
    sections["BTCUSDT last vs mark 15m (>1%)"] = (None, lm)
    out = HERE / f"active_check_{pd.Timestamp.now(tz='UTC'):%Y%m%d}.md"
    q.write_report(sections, out, notes=["Gaps on 24/7 perps are missing exchange bars (kept as missing, never filled).",
                                         "Outliers are robust-z > 10 log returns: flagged for a look, not errors."])
    print(out.read_text(encoding="utf-8").split("## Notes")[0])
    print("report:", out)


if __name__ == "__main__":
    main()
