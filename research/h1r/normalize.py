"""Normalised BTCUSDT USD-M data before 2021 for H1-R (raw stays in data/raw/h1r_pre2021/, untouched).

Writes data/processed/h1r_pre2021/BTCUSDT_{last_1d,last_15m,funding}.parquet for 2019-09-08 -> 2020-12-31.
Per row: `source` = 'vision' (official monthly archive, 2020) or 'api' (REST, only for 2019, where no archive file
exists). Known defects are FLAGGED in a `flag` column, never repaired or filled (research/h1r/h1r_data_readiness.md):
- 2019-09-24 1d bar: frozen at ~19:00 UTC (low = close = 8645.61, volume 41 % of the 15m sum);
- 15m bars with zero volume (listing day 2019-09-08/09: price repeated, no trades);
- 2019-09-08: partial listing day (onboard 17:55 UTC); 1d bar 2019-09-09: open differs from the 15m bars.
Mark-price klines are not normalised: H1-R (cap 1x, no stop) does not use them.
Run: python -m research.h1r.normalize
"""
from pathlib import Path

import pandas as pd

from research.h1r import validate as v

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed" / "h1r_pre2021"
END = "2020-12-31 23:59:59"
SWITCH = pd.Timestamp("2020-01-01", tz="UTC")


def splice(api, vis):
    a = api[api.index < SWITCH].assign(source="api")
    b = vis[(vis.index >= SWITCH) & (vis.index <= pd.Timestamp(END, tz="UTC"))].assign(source="vision")
    out = pd.concat([a, b])
    assert out.index.is_unique and out.index.is_monotonic_increasing
    return out.assign(flag="")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d1 = splice(v.api("1d", "last"), v.vision("klines", "1d"))
    d1.loc[pd.Timestamp("2019-09-24", tz="UTC"), "flag"] = "truncated_bar_1d_vs_15m"
    d1.loc[pd.Timestamp("2019-09-09", tz="UTC"), "flag"] = "open_differs_from_15m"
    d1.loc[pd.Timestamp("2019-09-08", tz="UTC"), "flag"] = "partial_listing_day"
    m15 = splice(v.api("15m", "last"), v.vision("klines", "15m"))
    m15.loc[m15.volume <= 0, "flag"] = "zero_volume"
    f = splice(v.bn.fetch_funding_api("BTCUSDT", v.fetch.API_START, v.fetch.API_END, v.API)[["rate"]],
               v.vision("fundingRate")[["rate", "interval_hours"]])
    for name, df in (("last_1d", d1), ("last_15m", m15), ("funding", f)):
        if name != "funding" and (df.index != df.index.floor("1D" if name == "last_1d" else "15min")).any():
            raise ValueError(f"{name}: off-grid timestamps")
        df.to_parquet(OUT / f"BTCUSDT_{name}.parquet")
        print(name, df.index.min(), df.index.max(), len(df), df.source.value_counts().to_dict(),
              df.flag[df.flag != ""].value_counts().to_dict())


if __name__ == "__main__":
    main()
