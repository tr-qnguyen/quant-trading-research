"""Independent re-computation of the pre-session dashboard numbers from the raw provider files of one run
(research/asset_data_model_review.md section J). Read-only.

Independence: no function of lab/live/presession.py, lab/live/checks.py or lab/signals is called. Raw JSON is parsed
here, and every formula is written again from its specification (report section E/F), with the parameters re-declared
below. The dashboard's own output is read from <run>/results.json and <run>/gjr_fits_<market>.json and compared.
GJR: (1) the variance filter is re-run with the logged parameters of each monthly fit; (2) the latest fit is re-estimated
with the independent Nelder-Mead of research/article15/garch_fit_audit.py.
Run: python -m research.article15.verify_dashboard [data/raw/live/presession/<run>]
"""
import glob
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.article15 import garch_fit_audit as audit

ROOT = Path(__file__).resolve().parents[2]
NY = "America/New_York"
HORIZONS = {"long": 130, "mid": 65, "short": 14, "very_short": 2}     # SPEC 11 / article 13
LAM, N0, PCT_WINDOW, ATR_N = 0.94, 30, 730, 14
SESSIONS = {"Asia": (20, 0), "London": (2, 5)}                       # New York hours
CONTRACT = {"NQ": "MNQ", "ES": "MES"}
INDEX = {"NQ": "5ENDX", "ES": "5EGSPC"}
TOL = 1e-9


# ---------------------------------------------------------------- raw parsing
def binance_bars(run, symbol, interval):
    rows = {}
    for f in sorted(glob.glob(str(run / f"fapi_v1_klines_symbol={symbol}_interval={interval}_*.json"))):
        for k in json.loads(Path(f).read_text(encoding="utf-8")):
            rows[k[0]] = [float(k[1]), float(k[2]), float(k[3]), float(k[4]), int(k[6])]
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["open", "high", "low", "close", "close_ms"]).sort_index()
    df.index = pd.to_datetime(df.index, unit="ms", utc=True)
    return df


def yahoo_bars(path):
    r = json.loads(Path(path).read_text(encoding="utf-8"))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")}, dtype=float,
                      index=pd.to_datetime(r["timestamp"], unit="s", utc=True))
    return df.dropna(how="all", subset=["open", "high", "low", "close"]), pd.Timestamp(r["meta"]["regularMarketTime"], unit="s", tz="UTC")


# ---------------------------------------------------------------- formulas, from the specification
def ewma_path(x2):
    """h[0..n]: h[N0] = mean(x2[:N0]); h[t+1] = LAM h[t] + (1-LAM) x2[t]; h[n] is the forecast for the next obs."""
    h = [math.nan] * (len(x2) + 1)
    h[N0] = sum(x2[:N0]) / N0
    for t in range(N0, len(x2)):
        h[t + 1] = LAM * h[t] + (1 - LAM) * x2[t]
    return [v for v in h if not math.isnan(v)]


def wilder_atr(d):
    a = None
    prev = None
    for o, hi, lo, c in d[["open", "high", "low", "close"]].itertuples(index=False):
        tr = hi - lo if prev is None else max(hi - lo, abs(hi - prev), abs(lo - prev))
        a = tr if a is None else a + (tr - a) / ATR_N
        prev = c
    return a


def percentile(path):
    hist = path[-PCT_WINDOW:]
    return 100.0 * sum(v < path[-1] for v in hist) / len(hist)


def gjr_filter(r, a, b, g, var):
    h, out = var, []
    w = (1 - a - b - g / 2) * var
    for x in r:
        out.append(h)
        h = w + (a + (g if x < 0 else 0.0)) * x * x + b * h
    out.append(h)
    return out                                         # out[t] = forecast for r[t]; out[-1] = next session


def gold_session_variance(days_utc, r):
    """Sum of r^2 per GOLD session; a Monday session whose Monday is not closed yet (last day Sat/Sun) is dropped."""
    sess = pd.Series(np.asarray(r) ** 2).groupby(pd.Index([session_of_day(t).tz_localize(None) for t in days_utc])).sum()
    return sess.iloc[:-1] if days_utc[-1].day_of_week >= 5 else sess


def ny_at(day, hour):
    """New York wall time `hour` on `day`; on the US DST start day 02:00 does not exist and becomes 03:00."""
    return (day + pd.Timedelta(hours=hour)).tz_localize(NY, nonexistent="shift_forward")


def session_of_day(ts):
    """GOLD session clock: Saturday and Sunday UTC days belong to the following Monday."""
    return ts + pd.Timedelta(days={5: 2, 6: 1}.get(ts.day_of_week, 0))


# ---------------------------------------------------------------- per market
def expected(market, run, now):
    out = {}
    if market in ("BTC", "QQQ", "GOLD"):
        sym = {"BTC": "BTCUSDT", "QQQ": "QQQUSDT", "GOLD": "XAUUSDT"}[market]
        d1 = binance_bars(run, sym, "1d")
        d1 = d1[d1.close_ms < now.value // 10 ** 6]                         # closed: close time before now
        m15 = binance_bars(run, sym, "15m")
        m15 = m15[m15.close_ms < now.value // 10 ** 6]
        close = d1.close
        r = np.log(close.to_numpy()[1:] / close.to_numpy()[:-1])
        if market in ("BTC", "QQQ"):  # calendar clock, as presession.VOL_MODEL
            path = [math.sqrt(v) for v in ewma_path(list(r * r))]
            k = {n: h for n, h in HORIZONS.items()}
        else:
            days = [session_of_day(t) for t in close.index[1:]]
            sess = gold_session_variance(close.index[1:], r)
            path = [math.sqrt(v) for v in ewma_path(list(sess.to_numpy()))]
            k = {n: len(set(days[-h:])) for n, h in HORIZONS.items()}
        level_d1, price_bars, data_time = d1, m15, now
        day_of = lambda idx: idx.tz_convert("UTC").tz_localize(None).normalize()
    else:
        idx, _ = yahoo_bars(run / f"{INDEX[market]}_since1999_1d.json")
        sess_now = (now.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize()
        day_of = lambda i: (i.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize()
        idx = idx[day_of(idx.index) < sess_now].dropna(subset=["close"])
        close = idx.close
        r = list(np.log(close.to_numpy()[1:] / close.to_numpy()[:-1]))
        fits = json.loads((run / f"gjr_fits_{market}.json").read_text(encoding="utf-8"))
        rd = close.index[1:].tz_convert(NY).tz_localize(None).normalize()
        months = pd.Index(rd.strftime("%Y-%m"))
        path_h = {}
        for f in fits["fits"]:
            h = gjr_filter(r, f["alpha"], f["beta"], f["gamma"], f["var"])
            m = f["refit_day"][:7]
            for i in np.flatnonzero(months == m):
                path_h[i] = h[i]
            if f is fits["fits"][-1]:
                path_h[len(r)] = h[-1]                          # forecast for the next session
            n_train = f["n_obs"]
            if (sum(x * x for x in r[:n_train]) / n_train) / f["var"] - 1 > 1e-12:
                out["GJR var target mismatch"] = f["refit_day"]
        path = [math.sqrt(path_h[i]) for i in sorted(path_h)]
        last = fits["fits"][-1]
        refit = audit.nelder_mead(lambda a, b, g: audit.loglik(r[:last["n_obs"]], a, b, g),
                                  (last["alpha"], last["beta"], last["gamma"]))
        ll_prod = audit.loglik(r[:last["n_obs"]], last["alpha"], last["beta"], last["gamma"])
        out["GJR latest fit: independent LL - production LL"] = refit[1] - ll_prod
        out["GJR latest fit: independent params"] = [round(float(v), 4) for v in refit[0]]
        sig_nm = math.sqrt(gjr_filter(r, *refit[0], sum(x * x for x in r[:last["n_obs"]]) / last["n_obs"])[-1])
        out["GJR sigma: independent fit / production - 1"] = sig_nm / path[-1] - 1
        k = dict(HORIZONS)
        res = json.loads((run / "results.json").read_text(encoding="utf-8"))["results"]
        tick = (next(x for x in res if x["market"] == market).get("contract") or {}).get("code")
        if tick is None:
            return out
        level_d1, _ = yahoo_bars(run / f"{tick}.CME_6mo_1d.json")
        level_d1 = level_d1[day_of(level_d1.index) < sess_now]
        price_bars, data_time = yahoo_bars(run / f"{tick}.CME_60d_15m.json")
        price_bars = price_bars[(price_bars.index + pd.Timedelta("15min") <= data_time) &
                                (price_bars.index == price_bars.index.floor("15min"))]
    out["sigma"] = path[-1]
    out["percentile"] = percentile(path)
    for name, n in HORIZONS.items():
        roc = close.iloc[-1] / close.iloc[-1 - n] - 1
        out[f"ROC {name}"] = roc
        out[f"z {name}"] = math.log(1 + roc) / (path[-1] * math.sqrt(k[name]))
    out["ATR"] = wilder_atr(level_d1)
    out["price"] = float(price_bars.close.iloc[-1])
    dates = day_of(level_d1.index)
    out["PDH"], out["PDL"] = float(level_d1.high.iloc[-1]), float(level_d1.low.iloc[-1])
    sess_today = day_of(pd.DatetimeIndex([now]))[0]
    prev_monday = sess_today - pd.Timedelta(days=sess_today.day_of_week + 7)
    wk = level_d1[(dates >= prev_monday) & (dates < prev_monday + pd.Timedelta(days=7))]
    out["PWH"], out["PWL"] = float(wk.high.max()), float(wk.low.min())
    for name, (sh, eh) in SESSIONS.items():
        day = data_time.tz_convert(NY).tz_localize(None).normalize()
        for back in range(8):
            d = day - pd.Timedelta(days=back)
            s = ny_at(d, sh)
            e = ny_at(d if sh < eh else d + pd.Timedelta(days=1), eh)
            part = price_bars[(price_bars.index >= s) & (price_bars.index < e)]
            if e <= data_time and len(part):
                # independent completeness rule: both windows lie inside CME and Binance trading hours on any day the
                # venue trades, so every 15m slot of the window must hold a finite bar (holiday early closes: stricter)
                need = int((e - s) / pd.Timedelta("15min"))
                have = int(part[["high", "low", "close"]].notna().all(axis=1).sum())
                if have < need:
                    out[f"{name} H"] = out[f"{name} L"] = f"WITHHELD ({have} of {need} bars)"
                else:
                    out[f"{name} H"], out[f"{name} L"] = float(part.high.max()), float(part.low.min())
                break
    return out


def shown(r):
    """The dashboard's own numbers for one market (from results.json)."""
    out = {}
    v = r.get("vol") or {}
    if v:
        out["sigma"], out["percentile"] = v["sigma_day"], v["percentile"]
    for name, row in ((r.get("momentum") or {}).get("rows") or {}).items():
        out[f"ROC {name}"], out[f"z {name}"] = row["roc"], row["z"]
    out["ATR"], out["price"] = r.get("atr_d1"), r.get("price")
    for row in r.get("levels") or []:
        if row["status"] == "VALID":
            out[row["level"]] = row["price"]
    return out


def compare(run):
    res = json.loads((run / "results.json").read_text(encoding="utf-8"))
    now = pd.Timestamp(res["now_utc"])
    rows = []
    for r in res["results"]:
        if "error" in r:
            rows.append({"market": r["market"], "metric": "ERROR", "dashboard": r["error"]})
            continue
        exp, got = expected(r["market"], run, now), shown(r)
        for k, e in exp.items():
            g = got.get(k)
            row = {"market": r["market"], "metric": k, "independent": e, "dashboard": g}
            if isinstance(e, float) and isinstance(g, (int, float)) and g is not None and not math.isnan(g):
                row["abs diff"] = abs(e - g)
                row["rel diff"] = abs(e - g) / max(abs(e), 1e-300)
                row["agreement"] = "match" if row["rel diff"] < 1e-9 else "MISMATCH"
            elif isinstance(e, str) and e.startswith("WITHHELD"):
                row["agreement"] = "both withheld" if g is None else "DASHBOARD SHOWS A VALUE THE VERIFIER WITHHOLDS"
            elif isinstance(e, float) and g is None:
                row["agreement"] = "only verifier has a value"
            else:
                row["agreement"] = "information"
            rows.append(row)
    t = pd.DataFrame(rows)
    t.to_csv(run / "independent_check.csv", index=False)
    return t


if __name__ == "__main__":
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(sorted(glob.glob(str(ROOT / "data/raw/live/presession/2*")))[-1])
    pd.set_option("display.width", 200)
    print(run)
    print(compare(run).to_string())
