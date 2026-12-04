"""Module 2 — statistical exploration outside the holdout. Run: python -m research.explore
Writes research/module2_report.md + research/fig/*.png. Deterministic: reruns give identical output."""
from pathlib import Path
from statistics import NormalDist

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from lab.data.store import holdout_start, load
from lab.signals import structure
from lab.validation import stats

OUT = Path(__file__).parent
FIG = OUT / "fig"
CONFIG = {
    "acf_lags": 48,
    "vol_window_days": 30,
    # Regime definitions locked in Module 3. Thresholds fixed before seeing results, not optimized.
    "regime_ma": {"ma_long": 200, "ma_mid": 50, "slope_n": 20, "slope_min": 0.01},
    "regime_momentum": {"n": 60, "thr": 0.10},
    "regime_structure": {"swing_n": 2},  # ICT rulebook section 1 default
}


def fmt_table(df, floatfmt="{:.4g}"):
    cols = [str(c) for c in df.columns]
    lines = ["| | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for i, row in df.iterrows():
        cells = [floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in row]
        lines.append(f"| {i} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def plot_dist(r, name):
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4))
    z = (r - r.mean()) / r.std()
    a.hist(z, bins=200, density=True, alpha=0.6, label="observed")
    x = np.linspace(-6, 6, 400)
    a.plot(x, np.exp(-x**2 / 2) / np.sqrt(2 * np.pi), "r", label="normal N(0,1)")
    a.set(xlim=(-6, 6), yscale="log", ylim=(1e-5, 1), title=f"{name}: density (log scale)", xlabel="z-score")
    a.legend()
    zs = np.sort(z.values)
    q = [NormalDist().inv_cdf((i + 0.5) / len(zs)) for i in range(len(zs))]
    b.plot(q, zs, ".", ms=2)
    b.plot([-5, 5], [-5, 5], "r")
    b.set(title=f"{name}: QQ-plot vs normal", xlabel="normal quantile", ylabel="observed quantile")
    fig.tight_layout()
    fig.savefig(FIG / f"dist_{name}.png", dpi=110)
    plt.close(fig)


def plot_acf(r, name, lags):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
    for ax, x, t in ((axes[0], r, "r"), (axes[1], r.abs(), "|r|")):
        b = stats.acf_bands(x, lags)
        ax.bar(range(1, lags + 1), stats.acf(x, lags), width=0.6)
        for col, style in (("standard", "k--"), ("robust", "r-")):
            ax.plot(b.index, b[col], style, lw=1, label=f"95% band {col}")
            ax.plot(b.index, -b[col], style, lw=1)
        ax.set(title=f"{name}: ACF of {t}", xlabel="lag")
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / f"acf_{name}.png", dpi=110)
    plt.close(fig)


def main():
    FIG.mkdir(exist_ok=True)
    cut = holdout_start()
    h1 = load("BTCUSDT_last_1h")
    qqq = load("QQQ_1d")
    bars = {"BTC_1h": h1, "BTC_4h": stats.resample_ohlc(h1, "4h"), "BTC_1d": stats.resample_ohlc(h1, "1D")}
    rets = {k: stats.log_returns(v.close) for k, v in bars.items()}
    rets["QQQ_1d"] = stats.log_returns(qqq.close_adj)
    ppy = {"BTC_1h": 24 * 365, "BTC_4h": 6 * 365, "BTC_1d": 365, "QQQ_1d": 252}
    lags = CONFIG["acf_lags"]
    rep = [f"# Module 2 — Statistical exploration\n",
           f"- Data: BTCUSDT {h1.index[0]:%Y-%m-%d} → {h1.index[-1]:%Y-%m-%d}; QQQ {qqq.index[0]:%Y-%m-%d} → "
           f"{qqq.index[-1]:%Y-%m-%d}. Holdout (≥ {cut:%Y-%m-%d}) removed by `load()`.",
           "- BTC 4h/1d aggregated from 1h (bars missing hours dropped: "
           + ", ".join(f"{k} {len(v)} bars" for k, v in bars.items()) + "). QQQ uses `close_adj` (split + dividend adjusted).",
           "- Return = log return. Descriptive statistics only, **not** strategy results; not logged to `trials.csv`.",
           f"- Config: `{CONFIG}`\n"]

    # 1. Distribution
    desc = pd.DataFrame({k: stats.describe_returns(r, ppy[k]) for k, r in rets.items()})
    rep += ["## 1. Return distribution\n", fmt_table(desc),
            "\n`>ksd_obs` = observed count of |r − mean| > k·std; `>ksd_normal` = expected count if returns were "
            "normal. `hill_alpha` = Hill tail index (top 5% of |r|): tail P(|r|>x) ~ x^−α, smaller α = fatter tail; "
            "α < 4 means theoretical kurtosis is infinite → sample kurtosis is unstable.\n"]
    for k, r in rets.items():
        plot_dist(r, k)
        rep.append(f"![{k}](fig/dist_{k}.png)")

    # 2–3. Autocorrelation and volatility clustering
    rows = {}
    for k, r in rets.items():
        rho, rho_abs, b = stats.acf(r, lags), stats.acf(r.abs(), lags), stats.acf_bands(r, lags)
        rows[k] = {"acf_r_lag1": rho[1], "band_standard": b.standard.iloc[0], "band_robust_lag1": b.robust.iloc[0],
                   f"lags outside standard band (/{lags})": int((rho.abs() > b.standard).sum()),
                   f"lags outside robust band (/{lags})": int((rho.abs() > b.robust).sum()),
                   "acf_abs_r_lag1": rho_abs[1], f"acf_abs_r_lag{lags}": rho_abs[lags]}
        plot_acf(r, k, lags)
    rep += ["\n## 2. Return autocorrelation and 3. Volatility clustering\n", fmt_table(pd.DataFrame(rows)),
            f"\nBy chance alone ~5% of lags ({lags * 0.05:.1f}/{lags}) fall outside a 95% band even with no true autocorrelation. "
            "The standard band ±1.96/√n assumes i.i.d.; under volatility clustering only the robust band is valid. "
            "A positive, slowly decaying ACF of |r| = volatility clustering.\n"]
    rep += [f"![{k}](fig/acf_{k}.png)" for k in rets]
    vol = rets["BTC_1d"].rolling(CONFIG["vol_window_days"]).std() * np.sqrt(365)
    vq = rets["QQQ_1d"].rolling(21).std() * np.sqrt(252)
    fig, ax = plt.subplots(figsize=(11, 3.5))
    ax.plot(vol, label=f"BTC ({CONFIG['vol_window_days']} days)")
    ax.plot(vq[vq.index >= vol.index[0]], label="QQQ (21 sessions)")
    ax.set(title="Annualized volatility (rolling)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "rolling_vol.png", dpi=110)
    plt.close(fig)
    rep.append("\n![rolling vol](fig/rolling_vol.png)\n")

    # 4. BTC D1 market regimes
    close = bars["BTC_1d"].close
    regimes = {"MA": structure.regime_ma(close, CONFIG["regime_ma"]),
               "Momentum": structure.regime_momentum(close, CONFIG["regime_momentum"]),
               "Structure": structure.regime_structure(bars["BTC_1d"], CONFIG["regime_structure"]["swing_n"])}
    next_r = rets["BTC_1d"].shift(-1)  # return on day t+1 grouped by the regime of day t (regime uses data ≤ t only)
    rep.append("## 4. BTC market regimes (D1) — the three Module 3 definitions\n")
    for name, lab in regimes.items():
        valid = lab.dropna()
        sp = stats.spell_lengths(lab).groupby("label").length
        t = pd.DataFrame({"% of time": valid.value_counts(normalize=True) * 100,
                          "spells": sp.size(), "mean length (days)": sp.mean(), "longest": sp.max(),
                          "mean r(t+1) %": next_r.groupby(valid).mean() * 100,
                          "r(t+1) std %": next_r.groupby(valid).std() * 100})
        counts = stats.markov_counts(lab)
        P = stats.transition_probs(counts)
        dwell = pd.DataFrame({"P(stay)": pd.Series(np.diag(P.reindex(columns=P.index, fill_value=0)), index=P.index),
                              "1/(1−P) days": stats.dwell_time(P), "observed mean spell (days)": sp.mean()})
        mt = stats.markov_order_test(lab)
        rep += [f"### {name} ({valid.index[0]:%Y-%m-%d} → {valid.index[-1]:%Y-%m-%d}, {len(valid)} days)\n",
                fmt_table(t),
                "\n**Markov chain** (labels from `lab/signals/structure.py`, Module 3)\n",
                "Transition counts (row = yesterday, column = today):\n", fmt_table(counts),
                "\nP(today | yesterday) %:\n", fmt_table(P * 100, "{:.1f}"),
                "\nExpected dwell time 1/(1−P_ii):\n",
                fmt_table(dwell, "{:.2f}"),
                "\nThe last two columns match **by construction**, not as evidence for Markov: P_ii is estimated from those "
                "same spells, so 1/(1−P̂) = days / exits ≈ mean spell length (small gap from the unfinished last spell). "
                "The real check is the G² test below.\n",
                f"\nMarkov property test (H0: first order suffices, t-2 adds no information): "
                f"G² = {mt['G2']:.1f}, df = {mt['df']}, p = {mt['p_value']:.3g}, n = {mt['n']} triples.\n"]
    both = pd.concat(regimes, axis=1).dropna()
    trend_only = both.replace({"pullback_up": "up", "pullback_down": "down"})
    rep += ["### How far the definitions agree (% of days, pullbacks folded into their trend)\n"]
    for a, b in (("MA", "Momentum"), ("Structure", "MA"), ("Structure", "Momentum")):
        same = (trend_only[a] == trend_only[b]).mean() * 100
        rep += [f"\nRow = {a}, column = {b} (same label on {same:.0f}% of days):\n",
                fmt_table(pd.crosstab(both[a], both[b], normalize="all") * 100, "{:.1f}")]
    rep += [
            "\n`r(t+1)` is descriptive only: estimated from few spells, days are dependent, no test — "
            "**not** evidence of an edge.\n"]
    colors = {"up": "#2a9d8f", "pullback_up": "#a8dadc", "down": "#e63946", "pullback_down": "#f4a3a8", "range": "#cccccc"}
    fig, axes = plt.subplots(len(regimes), 1, figsize=(11, 3 * len(regimes)), sharex=True)
    for ax, (name, lab) in zip(axes, regimes.items()):
        ax.plot(close, "k", lw=0.8)
        ax.set(yscale="log", title=f"BTC D1 — {name} regime")
        for state, c in colors.items():
            ax.fill_between(close.index, 0, 1, where=(lab == state).values, color=c, alpha=0.6,
                            transform=ax.get_xaxis_transform(), label=state, lw=0)
        ax.legend(fontsize=7, ncol=5)
    fig.tight_layout()
    fig.savefig(FIG / "regimes.png", dpi=110)
    plt.close(fig)
    rep.append("![regimes](fig/regimes.png)\n")

    (OUT / "module2_report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "module2_report.md")


if __name__ == "__main__":
    main()
