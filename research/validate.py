"""Module 5 — statistical and out-of-sample validation of the logged trials (SPEC section 6, Tier B + C).
Run: python -m research.validate -> research/module5_report.md. Reads research/trials.csv and research/trades/.
Not a new trial: it only re-reads trade logs of trials already run. Deterministic (fixed seeds).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data.store import load
from lab.signals import structure
from lab.signals.mtf import align_closed
from lab.validation import evaluate, stats

OUT = Path(__file__).parent
CONFIG = {
    "oos_cut": "2024-01-01",     # declared before looking at any per-period result
    "blocks": [1, 5, 10, 20],
    "n_boot": 10000,
    "seed": 0,
    "acf_lags": 5,
    "t_reference": 3.0,          # Harvey, Liu & Zhu (2016) hurdle for many tried strategies
}


def fmt(df, f="{:.3g}"):
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join([df.index.name or ""] + cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for i, row in df.iterrows():
        cells = [f.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in row]
        lines.append(f"| {i} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def load_trials():
    t = pd.read_csv(OUT / "trials.csv")
    p = t.params.map(json.loads)
    t["layer"] = p.map(lambda x: x["layer"])
    t["tp"] = p.map(lambda x: x["signal"]["tp_mode"])
    t["risk"] = p.map(lambda x: x["backtest"]["risk_frac"])
    t["max_open"] = p.map(lambda x: x["backtest"]["max_open"])
    t["engine"] = p.map(lambda x: x.get("engine_version", "0.1.0"))
    t["t_net"] = t.net.map(lambda x: json.loads(x)["t_stat_r_net"])
    return t


def main():
    trials = load_trials()
    n_trials = len(trials)
    trials["p_net"] = [evaluate.t_test_mean([])[1] if np.isnan(t) else evaluate.norm_sf(t) for t in trials.t_net]
    trials["p_holm"] = evaluate.holm(trials.p_net.fillna(1.0))
    current = trials[(trials.engine == "0.2.0") & (trials.risk == 0.02)].copy()   # R per trade does not depend on risk
    current["config"] = "L" + current.layer.astype(str) + " " + current.tp + " max" + current.max_open.astype(str)
    trades = {r.config: pd.read_parquet(OUT / "trades" / f"{r.trial_id}.parquet") for r in current.itertuples()}
    cut = pd.Timestamp(CONFIG["oos_cut"], tz="UTC")
    d1 = load("BTCUSDT_last_1d")
    regime_d1 = structure.regime_structure(d1, 2)

    rows, boot, acf_rows, oos_rows = {}, {}, {}, {}
    for r in current.itertuples():
        tr = trades[r.config].sort_values("entry_time")
        rn = tr.net_r.to_numpy()
        t, p = evaluate.t_test_mean(rn)
        rows[r.config] = {"trial": r.trial_id, "trades": len(rn), "mean_R_gross": tr.gross_r.mean(),
                          "mean_R_net": rn.mean(), "median_R_net": float(np.median(rn)), "t_net": t,
                          "p_net": p, "p_holm_all_trials": r.p_holm, **evaluate.top_trade_dependence(rn)}
        ci = evaluate.bootstrap_ci(rn, CONFIG["blocks"], CONFIG["n_boot"], CONFIG["seed"])
        boot[r.config] = {f"b{b}": f"[{ci.loc[b, 'ci_low']:.2f}, {ci.loc[b, 'ci_high']:.2f}]" for b in ci.index}
        rho, band = stats.acf(rn, CONFIG["acf_lags"]), stats.acf_bands(rn, CONFIG["acf_lags"])
        acf_rows[r.config] = {"acf_lag1": rho[1], "robust_band_lag1": band.robust.iloc[0],
                              f"lags outside robust band (/{CONFIG['acf_lags']})": int((rho.abs() > band.robust).sum())}
        ins, oos = evaluate.split_by_time(tr, cut)
        oos_rows[r.config] = {"IS trades": len(ins), "IS mean R net": ins.net_r.mean(),
                              "OOS trades": len(oos), "OOS mean R net": oos.net_r.mean(),
                              "OOS t": evaluate.t_test_mean(oos.net_r)[0]}
    res = pd.DataFrame(rows).T.rename_axis("config")
    oos = pd.DataFrame(oos_rows).T.rename_axis("config")
    best = oos["IS mean R net"].astype(float).idxmax()

    yearly = pd.DataFrame({c: tr.groupby(tr.entry_time.dt.year).net_r.mean() for c, tr in trades.items()}).T
    yearly.index.name = "config"
    first = [c for c in res.index if " first max1" in c]
    reg_rows = {}
    for c in first + ([best] if best not in first else []):
        tr = trades[c]
        decided = pd.DatetimeIndex(tr.entry_time) - pd.Timedelta("15min")
        lab = align_closed(regime_d1, "1D", decided, "15min").to_numpy()
        g = tr.assign(regime=lab).groupby("regime").net_r
        reg_rows[c] = {k: f"{m:.2f} (n={n})" for k, m, n in zip(g.mean().index, g.mean(), g.size())}

    data = load("BTCUSDT_last_15m")
    rep = [
        "# Module 5 — Statistical and out-of-sample validation\n",
        f"- Data: BTCUSDT {data.index[0]:%Y-%m-%d} → {data.index[-1]:%Y-%m-%d} (holdout ≥ 2025-12-03 excluded).",
        f"- Trials in `research/trials.csv`: **{n_trials}** (all count for multiple testing). Analysed below: the "
        f"{len(current)} trials of engine 0.2.0 at 2% risk; the 3% twins have the same trades and R, only sizing differs.",
        "- R = net P&L / risk amount per trade (NET = after fees, slippage, funding). GROSS = before costs.",
        f"- Config: `{CONFIG}`\n",
        "## 1. Edge per configuration (Tier B)\n",
        fmt(res),
        f"\n`p_net` = one-sided p-value of mean R ≤ 0 (normal approx.). `p_holm_all_trials` = Holm-adjusted over all "
        f"{n_trials} trials. Reference hurdle t ≈ {CONFIG['t_reference']}. The t-test assumes independent trades and "
        "finite variance; with the fat right tail of the `farthest` variant (one trade +490R) it is unreliable, see "
        "the `without_top_k` columns.\n",
        "## 2. Bootstrap 95% CI of mean net R, by block length (trades)\n",
        fmt(pd.DataFrame(boot).T.rename_axis("config")),
        "\nBlock = 1 is the i.i.d. bootstrap; longer blocks keep runs of dependent trades together.\n",
        "## 3. Autocorrelation of trade results\n",
        fmt(pd.DataFrame(acf_rows).T.rename_axis("config")),
        "\n## 4. Out-of-sample by time (Tier C)\n",
        f"In-sample = entries before {CONFIG['oos_cut']}, out-of-sample = from {CONFIG['oos_cut']} to the holdout.\n",
        fmt(oos),
        f"\n**Selection test:** the configuration with the best in-sample mean R is `{best}` "
        f"(IS {oos.loc[best, 'IS mean R net']:.3f} R) → out-of-sample {oos.loc[best, 'OOS mean R net']:.3f} R "
        f"over {int(oos.loc[best, 'OOS trades'])} trades.\n",
        "### Mean net R by entry year\n",
        fmt(yearly),
        "\n## 5. Mean net R by D1 structure regime at the decision\n",
        fmt(pd.DataFrame(reg_rows).T.rename_axis("config")),
        "\nRegime = `regime_structure` of the last closed D1 bar. Few trades per cell: descriptive only.\n",
    ]
    (OUT / "module5_report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "module5_report.md")


if __name__ == "__main__":
    main()
