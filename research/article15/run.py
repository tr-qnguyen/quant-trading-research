"""Article 15: which daily volatility forecast is best for BTC, NQ, ES, GOLD (design declared in
research/asset_data_model_review.md section E.0 before any result). Forecasting test, not a trading test.

Run: python -m research.article15.run            -> research/article15/output/*.csv (+ tables printed as Markdown)
     python -m research.article15.run --gold-weekend
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import load
from lab.signals import volatility as vol
from lab.validation.evaluate import holm, norm_sf
from research.article15 import data

OUT = Path(__file__).parent / "output"
NY = "America/New_York"
TEST = ("2025-12-03", "2026-12-02")
LAST_DAY = "2026-12-02"
ASSETS = {
    "BTC": {"train": ("2021-02-01", "2022-12-31"), "val": ("2023-01-01", "2025-12-02"), "min_days": 365},
    "NQ": {"train": ("1999-02-01", "2009-12-31"), "val": ("2010-01-01", "2025-12-02"), "min_days": 750},
    "ES": {"train": ("1999-02-01", "2009-12-31"), "val": ("2010-01-01", "2025-12-02"), "min_days": 750},
    "GOLD": {"train": ("2004-12-01", "2012-12-31"), "val": ("2013-01-01", "2025-12-02"), "min_days": 750},
}
LAMBDAS = np.round(np.arange(0.85, 0.99501, 0.005), 3)
DM_LAGS = 5
BENCH, INCUMBENT = "RW30", "EWMA94"


def series(asset):
    """DataFrame indexed by trading day (naive date): r = daily log return, x = truth (RV for BTC, r² otherwise),
    r2 = r². Data cut at LAST_DAY (inclusive)."""
    if asset == "BTC":
        d1 = load("BTCUSDT_last_1d", include_holdout=True)
        r = vol.daily_returns(d1)
        rv = vol.realized_variance(load("BTCUSDT_last_15m", include_holdout=True)).reindex(r.index)
        day = r.index.tz_convert("UTC").tz_localize(None).normalize()
        df = pd.DataFrame({"r": r.to_numpy(), "x": rv.to_numpy()}, index=day)
    else:
        px = load({"NQ": "NDX_1d", "ES": "SPX_1d"}[asset], include_holdout=True) if asset != "GOLD" else data.gld()[0]
        c = px.close.dropna()
        r = np.log(c).diff().dropna()
        day = r.index.tz_convert(NY).tz_localize(None).normalize()
        df = pd.DataFrame({"r": r.to_numpy()}, index=day)
        df["x"] = df.r ** 2
    df["r2"] = df.r ** 2
    df = df[df.index <= LAST_DAY]
    assert df.index.is_unique and df.index.is_monotonic_increasing
    return df


def loss(x, h):
    """QLIKE up to a model-independent constant: x/h + ln h (defined when x = 0). Differences equal QLIKE differences."""
    return x / h + np.log(h)


def qlike(x, h):
    ok = x > 0
    q = x[ok] / h[ok]
    return float((q - np.log(q) - 1).mean())


def in_period(index, period):
    return (index >= period[0]) & (index <= period[1])


def choose_lambda(df, period):
    rs = pd.Series(df.r.to_numpy(), index=df.index)
    scores = {}
    for lam in LAMBDAS:
        h = vol.ewma_forecast(rs, lam).to_numpy()
        m = in_period(df.index, period) & ~np.isnan(h) & df.x.notna().to_numpy()
        scores[float(lam)] = float(loss(df.x.to_numpy()[m], h[m]).mean())
    best = min(scores, key=scores.get)
    return best, scores


def forecasts(asset, df, estimator=vol.ESTIMATOR_VERSION):
    """estimator: GARCH-family fitting procedure (lab.signals.volatility.ESTIMATOR_VERSION; "grid-v1" reproduces the
    2026-12-07 run)."""
    cfg = ASSETS[asset]
    rs = pd.Series(df.r.to_numpy(), index=df.index)
    lam, scores = choose_lambda(df, cfg["train"])
    f, params, runtime = {}, {}, {}

    def timed(name, fn):
        t0 = time.perf_counter()
        out = fn()
        runtime[name] = time.perf_counter() - t0
        return out

    f["RW30"] = timed("RW30", lambda: vol.rw_forecast(rs))
    f["EWMA94"] = timed("EWMA94", lambda: vol.ewma_forecast(rs, 0.94))
    f["EWMA-opt"] = timed("EWMA-opt", lambda: vol.ewma_forecast(rs, lam))
    g, p = timed("GARCH-N", lambda: vol.garch_forecast(rs, cfg["min_days"], estimator))
    f["GARCH-N"], params["GARCH-N"] = g, p.assign(gamma=0.0, nu=np.inf)
    f["GARCH-t"], params["GARCH-t"] = timed("GARCH-t", lambda: vol.garch_family_forecast(rs, dist="t", min_days=cfg["min_days"], estimator=estimator))
    f["GJR-N"], params["GJR-N"] = timed("GJR-N", lambda: vol.garch_family_forecast(rs, asym=True, min_days=cfg["min_days"], estimator=estimator))
    if asset == "BTC":
        xs = pd.Series(df.x.to_numpy(), index=df.index)
        f["HAR-RV"] = timed("HAR-RV", lambda: vol.har_forecast(xs, cfg["min_days"]))
    return pd.DataFrame(f), params, runtime, lam, scores


def kupiec(hits, p):
    """Kupiec proportion-of-failures LR test, chi2(1) p-value via the normal: P(chi2_1 > LR) = 2 * P(Z > sqrt(LR))."""
    n, k = len(hits), int(hits.sum())
    if n == 0:
        return np.nan
    pi = k / n
    ll0 = (n - k) * np.log(1 - p) + k * np.log(p)
    ll1 = ((n - k) * np.log(1 - pi) if k < n else 0) + (k * np.log(pi) if k > 0 else 0)
    return float(2 * norm_sf(np.sqrt(max(2 * (ll1 - ll0), 0))))


def evaluate(df, f, period, models):
    m = in_period(df.index, period) & f[models].notna().all(axis=1).to_numpy() & df.x.notna().to_numpy()
    e, fx = df[m], f[m]
    x, r = e.x.to_numpy(), e.r.to_numpy()
    L = {k: loss(x, fx[k].to_numpy()) for k in models}
    rows = {}
    rw = fx[BENCH].to_numpy()
    shock = np.r_[False, (np.abs(r[:-1]) > 3 * np.sqrt(rw[:-1]))]             # day after a 3-sigma move
    tercile = rw >= np.quantile(rw, 2 / 3)
    years = e.index.year
    for k in models:
        h = fx[k].to_numpy()
        gain = L[BENCH] - L[k]
        by_year = pd.Series(gain).groupby(years).mean()
        b = np.polyfit(h, x, 1)[0]
        row = {"days": len(e), "first": e.index[0].date(), "last": e.index[-1].date(),
               "QLIKE (x>0)": qlike(x, h), "gain vs RW30": gain.mean(),
               "gain vs EWMA94": (L[INCUMBENT] - L[k]).mean(),
               "MSE var x1e8": float(((x - h) ** 2).mean() * 1e8),
               "mean x/h": float((x / h).mean()), "MZ slope": float(b),
               "exceed 1.96 (5%)": float((np.abs(r) > 1.96 * np.sqrt(h)).mean()),
               "Kupiec p 5%": kupiec(np.abs(r) > 1.96 * np.sqrt(h), 0.05),
               "exceed 2.576 (1%)": float((np.abs(r) > 2.576 * np.sqrt(h)).mean()),
               "Kupiec p 1%": kupiec(np.abs(r) > 2.576 * np.sqrt(h), 0.01),
               "years better than RW30": f"{int((by_year > 0).sum())}/{len(by_year)}",
               "worst year gain": float(by_year.min()),
               "gain high-vol tercile": float(gain[tercile].mean()),
               "gain after 3σ shock": float(gain[shock].mean()) if shock.any() else np.nan,
               "shock days": int(shock.sum())}
        if (x > 0).all() and "RV" in str(df.attrs.get("truth", "")):
            row["MSE log var"] = float(((np.log(x) - np.log(h)) ** 2).mean())
        if k != BENCH:
            row["DM vs RW30 stat"], row["p vs RW30 (1-sided)"] = vol.diebold_mariano(L[BENCH], L[k], DM_LAGS)[1:]
        if k != INCUMBENT:
            _, stat, p1 = vol.diebold_mariano(L[INCUMBENT], L[k], DM_LAGS)
            row["DM vs EWMA94 stat"], row["p vs EWMA94 (2-sided)"] = stat, float(2 * min(p1, 1 - p1))
        rows[k] = row
    t = pd.DataFrame(rows).T
    for col, holm_col in (("p vs RW30 (1-sided)", "Holm p vs RW30"), ("p vs EWMA94 (2-sided)", "Holm p vs EWMA94")):
        ps = t[col].dropna().astype(float)
        t.loc[ps.index, holm_col] = holm(ps.to_numpy())
    return t


def param_summary(params):
    out = {}
    for k, p in params.items():
        pers = p.alpha + p.beta + p.gamma / 2
        out[k] = {"refits": len(p), "alpha": f"{p.alpha.min():.3f}-{p.alpha.max():.3f}",
                  "beta": f"{p.beta.min():.3f}-{p.beta.max():.3f}", "gamma": f"{p.gamma.min():.3f}-{p.gamma.max():.3f}",
                  "nu": f"{p.nu.min():g}-{p.nu.max():g}", "persistence": f"{pers.min():.3f}-{pers.max():.3f}",
                  "boundary hits": int(((pers >= 0.997) | (p.alpha <= 0) | (p.beta <= 0.5) | (p.nu == 4) | (p.nu == 60)).sum()),
                  "last fit": f"a={p.alpha.iloc[-1]:.3f} b={p.beta.iloc[-1]:.3f} g={p.gamma.iloc[-1]:.3f} nu={p.nu.iloc[-1]:g}"}
    return pd.DataFrame(out).T


def decide(val, test):
    """Declared rule (E.0)."""
    cand = val.drop(index=BENCH)["gain vs RW30"].astype(float).idxmax()
    beats_rw = (val["Holm p vs RW30"].dropna().astype(float) < 0.05)
    sig_vs_inc = (cand != INCUMBENT and float(val.loc[cand, "Holm p vs EWMA94"]) < 0.05
                  and float(val.loc[cand, "gain vs EWMA94"]) > 0)
    confirmed = cand != INCUMBENT and float(test.loc[cand, "gain vs EWMA94"]) > 0
    if sig_vs_inc and confirmed:
        return cand, f"SWITCH to {cand}: beats EWMA94 on validation (Holm p {float(val.loc[cand, 'Holm p vs EWMA94']):.3g}) and on test"
    if not beats_rw.any():
        return INCUMBENT, "NO CLEAR WINNER — no model shown better than a 30-day average (Holm p >= 0.05)"
    why = (f"best validation model {cand}" + ("" if cand == INCUMBENT else
           f", difference vs EWMA94 not significant (Holm p {float(val.loc[cand, 'Holm p vs EWMA94']):.3g})"
           if not sig_vs_inc else ", significant on validation but NOT confirmed on test"))
    return INCUMBENT, f"KEEP EWMA94 (NO CLEAR WINNER vs EWMA94): {why}"


def run_all():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for asset, cfg in ASSETS.items():
        df = series(asset)
        df.attrs["truth"] = "RV" if asset == "BTC" else "r2"
        f, params, runtime, lam, scores = forecasts(asset, df)
        models = list(f.columns)
        val, test = evaluate(df, f, cfg["val"], models), evaluate(df, f, TEST, models)
        val["runtime s"] = pd.Series(runtime)
        choice, reason = decide(val, test)
        f.assign(r=df.r, x=df.x).to_csv(OUT / f"forecasts_{asset}.csv")
        val.to_csv(OUT / f"validation_{asset}.csv")
        test.to_csv(OUT / f"test_{asset}.csv")
        ps = param_summary(params)
        ps.to_csv(OUT / f"params_{asset}.csv")
        if asset == "BTC":                      # robustness: truth = r² instead of RV
            df2 = df.assign(x=df.r2)
            evaluate(df2, f, cfg["val"], models).to_csv(OUT / f"validation_{asset}_r2truth.csv")
        summary[asset] = {"obs": len(df), "first": str(df.index[0].date()), "last": str(df.index[-1].date()),
                          "lambda_opt": lam, "lambda_scores": scores, "choice": choice, "reason": reason}
        print(f"## {asset}  lambda_opt={lam}  -> {choice}: {reason}", flush=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")


def gold_weekend():
    """XAUUSDT: calendar (A), folded weekend return (B), session realized variance (C); all forecasts made with data up
    to the previous close; Monday target = Sat + Sun + Mon M15 RV (session), Tue-Fri target = that UTC day's RV."""
    d1, m15 = data.xau("1d"), data.xau("15m")
    d1 = d1[d1.index < pd.Timestamp("2026-12-07", tz="UTC")]                # last closed day 2026-12-06
    m15 = m15[m15.index < pd.Timestamp("2026-12-07", tz="UTC")]
    r = vol.daily_returns(d1)
    rv = vol.realized_variance(m15).reindex(r.index)
    dow = r.index.day_of_week
    session = r.index + pd.to_timedelta(np.select([dow == 5, dow == 6], [2, 1], 0), unit="D")
    rB = r.groupby(session).sum()
    vC = (r ** 2).groupby(session).sum()
    truth = rv.groupby(session).apply(lambda v: v.sum() if v.notna().all() else np.nan)   # no partial sessions
    hA = vol.ewma_forecast(r)                                              # per calendar day
    hB, hC = vol.ewma_forecast(rB), vol.ewma_variance(vC)                  # per session
    # A's forecast of a session made at the previous close: h for the next calendar day x days in the session
    days_in = pd.Series(1, index=session).groupby(level=0).size()
    first_day = pd.Series(r.index, index=session).groupby(level=0).min()
    hA_s = pd.Series(hA.reindex(first_day.to_numpy()).to_numpy(), index=first_day.index) * days_in
    e = pd.DataFrame({"truth": truth, "A": hA_s, "B": hB, "C": hC, "days": days_in}).dropna()
    e = e[e.days == e.index.map(lambda t: 3 if t.day_of_week == 0 else 1)]   # complete sessions only
    out = {}
    for part, mask in (("all sessions", np.ones(len(e), bool)), ("Mondays (weekend + Monday)", e.index.day_of_week == 0),
                       ("Tue-Fri", e.index.day_of_week > 0)):
        s = e[mask]
        L = {k: loss(s.truth.to_numpy(), s[k].to_numpy()) for k in "ABC"}
        row = {"sessions": len(s), "first": s.index[0].date(), "last": s.index[-1].date()}
        for k in "ABC":
            row[f"QLIKE {k}"] = qlike(s.truth.to_numpy(), s[k].to_numpy())
            row[f"mean truth/h {k}"] = float((s.truth / s[k]).mean())
        for a, b in (("A", "C"), ("B", "C"), ("A", "B")):
            m_, stat, p1 = vol.diebold_mariano(L[a], L[b], DM_LAGS)
            row[f"gain {b} vs {a}"], row[f"p {b} vs {a} (2-sided)"] = m_, float(2 * min(p1, 1 - p1))
        out[part] = row
    t = pd.DataFrame(out).T
    t.to_csv(OUT / "gold_weekend.csv")
    wk = (r ** 2).groupby(dow).mean()
    gld = series("GOLD")
    g = gld[gld.index >= "2013-01-01"]
    gld_dow = (g.r2.groupby(g.index.day_of_week).mean() / g.r2.mean())
    extra = {"xau_mean_r2_by_dow_x1e4": (wk * 1e4).round(3).to_dict(), "xau_weekend_share": float((wk[5] + wk[6]) / wk.sum()),
             "gld_r2_by_dow_relative_2013_2025": gld_dow.round(3).to_dict(), "xau_days": len(r),
             "xau_first": str(r.index[0]), "xau_last": str(r.index[-1])}
    (OUT / "gold_weekend.json").write_text(json.dumps(extra, indent=1), encoding="utf-8")
    print(t.T.to_string())
    print(extra)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--gold-weekend", action="store_true")
    if a.parse_args().gold_weekend:
        OUT.mkdir(parents=True, exist_ok=True)
        gold_weekend()
    else:
        run_all()
