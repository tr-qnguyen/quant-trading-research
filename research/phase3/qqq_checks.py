"""QQQUSDT data checks of phase 3 (design.md section 8): funding per event from the raw API pages, fee sensitivity
(all fee levels ASSUMED, none verified), spread and book-walk cost from the public depth sample, and the distance to
liquidation per leverage. Descriptive: no trial, no trade. Run: python -m research.phase3.qqq_checks
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.foundation import series
from research.phase3 import book_sample
from research.phase3.run import clean

OUT = Path(__file__).parent / "output" / "QQQ"
FEE_LEVELS = {  # maker %, taker %, source (research/qqqusdt/REPORT.md section 1); every level is ASSUMED
    "promo_0_0.025": (0.0, 0.025, "undated TradFi promotion quote"),
    "promo_0_0.04": (0.0, 0.04, "TradFi promotion guide dated 2026-11-04"),
    "standard_0.02_0.05": (0.02, 0.05, "standard USD-M tier 0 (project default)"),
    "defillama_tqqq_0.0268_0.0568": (0.0268, 0.0568, "DefiLlama figure for TQQQUSDT, a different contract"),
}
LEVERAGES = (1, 2, 3, 5, 10, 20)


def liquidation_distance(leverage, mmr):
    """Isolated one-way long, first bracket (maintenance amount 0): liq = E (1 - 1/L) / (1 - MMR), so the adverse
    move to liquidation is 1 - (1 - 1/L) / (1 - MMR) (short: (1 + 1/L) / (1 + MMR) - 1). Fees and funding paid out of
    margin bring it closer. shortcut: bracket table needs a signed key (leverageBracket), so cum = 0 is assumed."""
    return 1 - (1 - 1 / leverage) / (1 - mmr), (1 + 1 / leverage) / (1 + mmr) - 1


def funding_events():
    rows = []
    for p in sorted(series.QQQ_RAW.glob("fapi_v1_fundingRate_*.json")):
        rows += json.loads(p.read_text(encoding="utf-8"))
    f = pd.DataFrame(rows)
    f["t"] = pd.to_datetime(f.fundingTime.astype("int64"), unit="ms", utc=True)
    f["rate"] = f.fundingRate.astype(float)
    return f.drop_duplicates(["fundingTime", "fundingRate"]).sort_values("t").reset_index(drop=True)


def funding_summary(f):
    gaps_h = (f.t.diff().dt.total_seconds() / 3600).round(3)
    hourly = f.set_index("t").rate
    out = {"events": len(f), "first": str(f.t.iloc[0]), "last": str(f.t.iloc[-1]),
           "interval_hours_counts": {str(k): int(v) for k, v in gaps_h.value_counts().sort_index().items()},
           "rate_types": f.get("rateType", pd.Series(dtype=str)).value_counts().to_dict(),
           "special_events": f[f.get("rateType", "") == "Special"][["t", "rate"]].astype(str).to_dict("records"),
           "mean_rate_pct": float(f.rate.mean() * 100), "max_abs_rate_pct": float(f.rate.abs().max() * 100),
           "share_zero_rate": float((f.rate == 0).mean()), "sum_pct": float(f.rate.sum() * 100)}
    for days in (1, 2):
        # cost of a long held for `days` from every UTC hour: sum of the rates of events inside (start, start + days]
        starts = pd.date_range(f.t.iloc[0].ceil("h"), f.t.iloc[-1] - pd.Timedelta(days=days), freq="h")
        cs = np.r_[0.0, np.cumsum(hourly.to_numpy())]
        lo = np.searchsorted(hourly.index.to_numpy(), starts.to_numpy(), side="right")
        hi = np.searchsorted(hourly.index.to_numpy(), (starts + pd.Timedelta(days=days)).to_numpy(), side="right")
        paid = (cs[hi] - cs[lo]) * 100
        out[f"long_{days}d_funding_pct"] = {"mean": float(paid.mean()), "p05": float(np.quantile(paid, 0.05)),
                                             "p95": float(np.quantile(paid, 0.95)), "max": float(paid.max()),
                                             "events_per_window_mean": float((hi - lo).mean())}
    return out


def fee_table(slippage_bp, sigma_1d, abs_move):
    rows = {}
    for k, (mk, tk, src) in FEE_LEVELS.items():
        rt_taker = 2 * tk / 100 + 2 * slippage_bp / 1e4
        rt_maker = 2 * mk / 100
        rows[k] = {"maker_pct": mk, "taker_pct": tk, "source": src, "status": "ASSUMED",
                   "round_trip_taker_plus_slippage_pct": rt_taker * 100, "round_trip_maker_pct": rt_maker * 100,
                   "rt_taker_over_sigma_1d": rt_taker / sigma_1d,
                   "rt_taker_over_median_abs_1d": rt_taker / abs_move[1],
                   "rt_taker_over_median_abs_2d": rt_taker / abs_move[2],
                   "breakeven_ic_1d_approx": rt_taker / (sigma_1d * 0.798)}  # E|r| = 0.798 sigma under a Normal
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f = funding_events()
    info = json.loads((series.QQQ_RAW / "fapi_v1_exchangeInfo_20261209.json").read_text(encoding="utf-8"))
    sym = next(s for s in info["symbols"] if s["symbol"] == "QQQUSDT")
    mmr = float(sym["maintMarginPercent"]) / 100
    df = series.qqqusdt_perp()
    r = df.ret.dropna()
    sigma_1d = float(r.tail(60).std())
    abs_move = {1: float(r.abs().median()), 2: float(r.rolling(2).sum().abs().median())}
    book, errors = book_sample.summarize()
    bk = {}
    for s, g in book.groupby("symbol"):
        bk[s] = {"snapshots": len(g), "first": g.t.min(), "last": g.t.max(),
                 **{c: {"median": float(g[c].median()), "p90": float(g[c].quantile(0.9)), "max": float(g[c].max())}
                    for c in g.columns if c not in ("symbol", "t")}}
    slip = bk.get("QQQUSDT", {}).get("buy_200_bp_vs_mid", {}).get("median", np.nan)
    res = {"funding": funding_summary(f), "contract": {k: sym.get(k) for k in ("contractType", "underlyingType",
           "maintMarginPercent", "requiredMarginPercent", "liquidationFee", "marketTakeBound", "onboardDate")},
           "liquidation_distance_pct": {L: [100 * x for x in liquidation_distance(L, mmr)] for L in LEVERAGES},
           "liquidation_distance_in_sigma_1d": {L: liquidation_distance(L, mmr)[0] / sigma_1d for L in LEVERAGES},
           "sigma_1d_last60": sigma_1d, "median_abs_move": abs_move,
           "book_sample": bk, "book_errors": errors,
           "fee_sensitivity": fee_table(0.0 if not np.isfinite(slip) else slip, sigma_1d, abs_move)}
    (OUT / "qqq_checks.json").write_text(json.dumps(clean(res), indent=1, default=str), encoding="utf-8")
    print(json.dumps(clean(res), indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
