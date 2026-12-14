"""Descriptive sample-size study for NQ / ES (BTC for comparison): how much data each research purpose needs.

Descriptive only: no signal is tested against forward returns, no trial is logged, no backtest is run.
Every series is cut at the holdout cutoff (loaders' default; hourly Yahoo bars are cut the same way).
Run: python -m research.foundation.sample_size  -> research/foundation/output/sample_size_output.txt
"""
import json
from statistics import NormalDist
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import holdout_start, load
from research.foundation.series import LOADERS, NY, YAHOO, roll_flags

OUT = Path(__file__).resolve().parent / "output" / "sample_size_output.txt"
VOL = Path(__file__).resolve().parent / "volatility" / "output"
HORIZONS = (130, 65, 14, 2)
POWER = 0.80


def acf(x, lags):
    """Autocorrelation by position on a regular grid; NaN pairs skipped, global mean and variance."""
    x = np.asarray(x, dtype=float)
    d = x - np.nanmean(x)
    var = np.nanmean(d * d)
    return np.array([np.nanmean(d[k:] * d[:-k]) / var for k in lags])


def z_two_sided(alpha, m=1):
    return NormalDist().inv_cdf(1 - alpha / (2 * m))  # Holm's first (strictest) step: alpha / m


def min_detectable(n_eff, alpha=0.05, m=1):
    """Smallest correlation / per-observation Sharpe detectable at 80 % power: (z_a + z_b) / sqrt(N_eff)."""
    return (z_two_sided(alpha, m) + NormalDist().inv_cdf(POWER)) / np.sqrt(n_eff)


def n_needed(effect, sd=1.0, alpha=0.05, m=1):
    return ((z_two_sided(alpha, m) + NormalDist().inv_cdf(POWER)) * sd / effect) ** 2


def n_two_rates(p0, p1, alpha=0.05):
    """One-sided binomial (normal approx.): n to tell exceedance rate p1 from nominal p0 at 80 % power."""
    za, zb = NormalDist().inv_cdf(1 - alpha), NormalDist().inv_cdf(POWER)
    return ((za * np.sqrt(p0 * (1 - p0)) + zb * np.sqrt(p1 * (1 - p1))) / (p1 - p0)) ** 2


def newey_west_sd(x, lags=5):
    d = np.asarray(x, dtype=float) - np.mean(x)
    v = np.mean(d * d)
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * np.mean(d[k:] * d[:-k])
    return np.sqrt(v)


def episodes(flag, min_gap=0):
    """(start, end) positions of runs of True; runs separated by fewer than min_gap False rows are merged."""
    flag = np.asarray(flag, dtype=bool)
    runs, start = [], None
    for i, f in enumerate(np.r_[flag, False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            if runs and start - runs[-1][1] - 1 < min_gap:
                runs[-1] = (runs[-1][0], i - 1)
            else:
                runs.append((start, i - 1))
            start = None
    return runs


def bear_markets(level, depth=0.20):
    """(peak, trough, decline) of bear markets on a price level series (close prices, not cumulated returns:
    zeroing excluded roll returns would invent or hide drawdowns).

    Lunde-Timmermann style dating with symmetric 20 % filters: a bear is a fall of >= depth from the last peak;
    it ends at the trough once the index has risen >= depth from that trough; then a new peak is tracked."""
    idx = np.asarray(level, dtype=float)
    bears, peak, trough, in_bear = [], 0, 0, False
    for i, v in enumerate(idx):
        if not in_bear:
            if v > idx[peak]:
                peak = i
            elif v <= idx[peak] * (1 - depth):
                in_bear, trough = True, i
        elif v < idx[trough]:
            trough = i
        elif v >= idx[trough] * (1 + depth):
            bears.append((peak, trough, idx[trough] / idx[peak] - 1))
            in_bear, peak = False, i
    if in_bear:
        bears.append((peak, trough, idx[trough] / idx[peak] - 1))  # still open at the end of the sample
    return bears


def sweep_days(bars, session, window):
    """Per session: did a bar in `window` trade beyond the previous session's high (low) and close back inside?

    bars: OHLC with columns open/high/low/close; session: session label per bar; window: bool per bar.
    Previous-session H/L uses every bar of that session. Returns a DataFrame per session with flags hi, lo."""
    rng = bars.groupby(session).agg(H=("high", "max"), L=("low", "min"))
    prev = rng.shift(1)
    pdh = prev["H"].reindex(session).to_numpy()
    pdl = prev["L"].reindex(session).to_numpy()
    hi = window & (bars["high"].to_numpy() > pdh) & (bars["close"].to_numpy() < pdh)
    lo = window & (bars["low"].to_numpy() < pdl) & (bars["close"].to_numpy() > pdl)
    out = pd.DataFrame({"hi": hi, "lo": lo}, index=bars.index).groupby(np.asarray(session)).any()
    return out[prev["H"].notna().reindex(out.index).to_numpy()]


def yahoo_hourly(symbol):
    r = json.loads((YAHOO / f"{symbol}_730d_1h.json").read_bytes())["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")}, dtype="float64",
                      index=pd.to_datetime(r["timestamp"], unit="s", utc=True))
    df = df[df.index + pd.Timedelta(hours=1) <= holdout_start()].dropna()
    df = df[df.index.minute == 0]  # drops the trailing live bar stamp
    grid = pd.date_range(df.index[0], df.index[-1], freq="1h")
    df = df.reindex(grid)
    ny = grid.tz_convert(NY)
    df["session"] = (ny + pd.Timedelta(hours=6)).date  # CME day 18:00 -> 17:00 New York
    df["ny_hour"] = ny.hour
    df["ret"] = np.log(df["close"]).diff()
    sessions = np.array(sorted(df.loc[df["close"].notna(), "session"].unique()))
    rolled = set(sessions[roll_flags(sessions)])
    df.loc[df["session"].isin(rolled), "ret"] = np.nan
    return df


def btc_hourly():
    b = load("BTCUSDT_last_15m").resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    ny = b.index.tz_convert(NY)
    b["session"] = (ny + pd.Timedelta(hours=7)).date  # same 17:00 New York day boundary as the futures
    b["ny_hour"] = ny.hour
    b["ret"] = np.log(b["close"]).diff()
    return b


def main():
    lines = []
    p = lines.append
    p(f"Holdout cutoff (all series cut there): {holdout_start()}")

    p("\n== 1. Daily properties ==")
    daily = {k: LOADERS[k]() for k in ("NQ_FUT", "ES_FUT", "NQ_CASH", "ES_CASH", "BTC")}
    for name, df in daily.items():
        r = df["ret"].to_numpy()
        n = int(np.isfinite(r).sum())
        years = (df.index[-1] - df.index[0]).days / 365.25
        per_year = n / years
        a_r = acf(r, (1, 2, 5))
        a_r2 = acf(r ** 2, (1, 5, 10, 20, 60))
        sum20, sum250 = acf(r ** 2, range(1, 21)).sum(), acf(r ** 2, range(1, 251)).sum()
        p(f"{name}: {df.index[0].date()} -> {df.index[-1].date()}, {years:.1f} y, n={n}, {per_year:.0f} obs/y; "
          f"sd {np.nanstd(r):.4f}/obs = {np.nanstd(r) * np.sqrt(per_year):.2f}/y; "
          f"kurtosis {pd.Series(r).kurt():.1f}")
        p(f"  ACF r lag1/2/5: {np.round(a_r, 3)}; ACF r^2 lag1/5/10/20/60: {np.round(a_r2, 3)}")
        p(f"  sum ACF r^2 lags1-20 {sum20:.2f}, 1-250 {sum250:.2f} -> variance-estimate N_eff = n/(1+2*sum): "
          f"{n / (1 + 2 * sum20):.0f} (L=20), {n / (1 + 2 * sum250):.0f} (L=250)")
        p("  non-overlapping windows per year / total: " + ", ".join(
            f"h{h}: {per_year / h:.1f}/{n // h}" for h in HORIZONS))
        bears = bear_markets(df["close"].to_numpy())
        p(f"  bear markets (20% fall from peak, 20% rise from trough; peak..trough): {len(bears)}: " + "; ".join(
            f"{df.index[s].date()}..{df.index[e].date()} ({d:.0%})" for s, e, d in bears))
        vol21 = pd.Series(r).rolling(21, min_periods=19).std().to_numpy()
        hv = episodes(vol21 > 2 * np.nanmedian(vol21), min_gap=63)
        p(f"  high-vol episodes (21-obs sd > 2x own median, merged if < 63 obs apart): {len(hv)}: " + "; ".join(
            f"{df.index[s].date()}..{df.index[e].date()}" for s, e in hv))
    for name in ("NQ_FUT", "ES_FUT", "BTC"):
        par = pd.read_csv(VOL / f"params_{name}_GJR-N.csv", index_col=0).iloc[-1]
        pers = par["alpha"] + par["beta"] + par["gamma"] / 2
        p(f"{name} GJR-N last refit persistence a+b+g/2 = {pers:.4f}, half-life {np.log(.5) / np.log(pers):.0f} obs")

    p("\n== 2. Power: minimum detectable IC / Sharpe (80 % power, two-sided alpha 0.05, Holm first step) ==")
    for m in (1, 12, 36):
        p(f"m={m}: z_a={z_two_sided(0.05, m):.2f}; IC needs N_eff = " + ", ".join(
            f"IC {ic}: {n_needed(ic, alpha=0.05, m=m):.0f}" for ic in (0.02, 0.05, 0.10)))
    per_year = {"NQ/ES (252/y)": 252, "BTC (365/y)": 365}
    for label, py in per_year.items():
        for h in (1, 5, 20):
            p(f"{label} outcome h={h} (N_eff = N/h): years for IC 0.02/0.05/0.10 at m=1: " + ", ".join(
                f"{n_needed(ic) * h / py:.1f}" for ic in (0.02, 0.05, 0.10)) + "; at m=36: " + ", ".join(
                f"{n_needed(ic, m=36) * h / py:.1f}" for ic in (0.02, 0.05, 0.10)))
    p("Annual Sharpe SR of a single-asset rule: years = ((z_a+z_b)/SR)^2: " + ", ".join(
        f"SR {sr}: {n_needed(sr):.0f} y (m=1) / {n_needed(sr, m=36):.0f} y (m=36)" for sr in (0.3, 0.5, 1.0)))

    p("\n== 3. Hourly (Yahoo 1h, pre-cutoff part only) ==")
    hourly = {"NQ=F": yahoo_hourly("NQ=F"), "ES=F": yahoo_hourly("ES=F"), "BTC": btc_hourly()}
    for name, h in hourly.items():
        r = h["ret"].to_numpy()
        n = int(np.isfinite(r).sum())
        days = (h.index[-1] - h.index[0]).days
        seas = pd.Series(r ** 2).groupby(h["ny_hour"].to_numpy()).mean()
        deseas = r / np.sqrt(seas.reindex(h["ny_hour"]).to_numpy())
        nyw = h["ny_hour"].between(9, 15).to_numpy() & np.isfinite(r)
        share = np.nansum(r[nyw] ** 2) / np.nansum(r ** 2)
        s115 = acf(deseas ** 2, range(1, 116)).sum()
        p(f"{name}: {h.index[0].date()} -> {h.index[-1].date()} ({days} d), valid hourly returns {n} "
          f"({n / days * 365.25:.0f}/y), sessions {h.loc[h['close'].notna(), 'session'].nunique()}")
        p(f"  ACF r lag1/2: {np.round(acf(r, (1, 2)), 3)}; ACF r^2 lag1/24: {np.round(acf(r ** 2, (1, 24)), 3)}; "
          f"deseasonalised r^2 lag1/24/120: {np.round(acf(deseas ** 2, (1, 24, 120)), 3)}")
        p(f"  seasonality: max/median mean r^2 by NY hour = {seas.max() / seas.median():.1f}; "
          f"09:00-16:00 NY bars hold {share:.0%} of variance in {nyw.sum() / n:.0%} of bars")
        p(f"  variance-estimate N_eff (deseasonalised, L=115 h): {n / (1 + 2 * s115):.0f} of {n}; "
          f"per year {n / (1 + 2 * s115) / days * 365.25:.0f}")

    p("\n== 4. Volatility validation sample size (OOS forecasts, foundation volatility outputs) ==")
    for name, model, start in (("NQ_FUT", "GJR-N", "2010-01-01"), ("ES_FUT", "GJR-N", "2010-01-01"),
                               ("BTC", "EWMA94", "2022-01-01")):
        f = pd.read_csv(VOL / f"forecasts_{name}.csv", parse_dates=["date"]).query("date >= @start")
        f = f.dropna(subset=["RW30", model, "r"])
        x = f["r"] ** 2
        d = (x / f["RW30"] + np.log(f["RW30"])) - (x / f[model] + np.log(f[model]))
        z2 = x / f[model]
        sd_d, sd_z2 = newey_west_sd(d), newey_west_sd(z2)
        exc = (z2 > 2.576 ** 2).mean()
        p(f"{name} {model} n={len(f)}: QLIKE diff mean {d.mean():.3f}, NW sd {sd_d:.2f}, SE {sd_d / np.sqrt(len(f)):.3f}; "
          f"n to detect diff 0.05/0.10 (m=1): {n_needed(0.05, sd_d):.0f}/{n_needed(0.10, sd_d):.0f}")
        p(f"  z^2 mean {z2.mean():.3f}, NW sd {sd_z2:.2f}; n for 95% CI +/-0.10 on mean z^2: "
          f"{(1.96 * sd_z2 / 0.10) ** 2:.0f}; +/-0.05: {(1.96 * sd_z2 / 0.05) ** 2:.0f}; 2.576-sigma exceedance {exc:.2%}; "
          f"ACF of exceedance flag lag1 {acf((z2 > 2.576 ** 2).astype(float), (1,))[0]:.3f}")
    p(f"Tail: n to tell 2% from nominal 1% (one-sided, 80%): {n_two_rates(0.01, 0.02):.0f}; "
      f"1.5% from 1%: {n_two_rates(0.01, 0.015):.0f}; 0.2% from 0.1%: {n_two_rates(0.001, 0.002):.0f}")

    p("\n== 5. Event frequency: previous-session high/low swept in a 09:00-16:00 NY hourly bar, close back inside ==")
    for name, h in hourly.items():
        bars = h.dropna(subset=["close"])
        win = bars["ny_hour"].between(9, 15).to_numpy()
        ev = sweep_days(bars, bars["session"].to_numpy(), win)
        years = (bars.index[-1] - bars.index[0]).days / 365.25
        any_ = ev["hi"] | ev["lo"]
        p(f"{name}: {len(ev)} sessions ({years:.2f} y); days with high sweep {ev['hi'].sum()}, low sweep "
          f"{ev['lo'].sum()}, either {any_.sum()} ({any_.mean():.0%}), both {(ev['hi'] & ev['lo']).sum()}; "
          f"either per year {any_.sum() / years:.0f}")
        rate = any_.sum() / years
        for label, n in (("L3 m=1", n_needed(0.1)), ("L3 m=18", n_needed(0.1, m=18))):
            p(f"  assumption mean 0.1 R, sd 1 R: {label} needs {n:.0f} events = {n / rate:.1f} y "
              f"(x4 for a variant that keeps 1/4 of events: {4 * n / rate:.1f} y)")

    text = "\n".join(lines)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
