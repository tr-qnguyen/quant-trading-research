"""Post-hoc pairwise comparison EGARCH-N vs GJR-N (NQ, ES) on the benchmark v3 forecasts (G.v3). Not part of the
declared decision rule and not used to select: it measures whether the v3 winner differs from the model on the page.
Output research/article15/output/v3/egarch_vs_gjr.csv. Run: python -m research.article15.pairwise_v3
"""
import pandas as pd

from lab.signals import volatility as vol
from research.article15 import run

OUT = run.OUT / "v3"


def main():
    rows = []
    for a in ("NQ", "ES"):
        f = pd.read_csv(OUT / f"forecasts_{a}.csv", index_col=0, parse_dates=True)
        models = [c for c in f.columns if c not in ("r", "x")]
        for name, per in (("validation", run.ASSETS[a]["val"]), ("test (opened holdout)", run.TEST)):
            m = run.in_period(f.index, per) & f[models].notna().all(axis=1).to_numpy() & f.x.notna().to_numpy()
            e = f[m]
            lg, le = run.loss(e.x.to_numpy(), e["GJR-N"].to_numpy()), run.loss(e.x.to_numpy(), e["EGARCH-N"].to_numpy())
            mean, stat, p1 = vol.diebold_mariano(lg, le, run.DM_LAGS)
            se = mean / stat
            yr = pd.Series(lg - le, index=e.index).groupby(e.index.year).mean()
            rows.append({"asset": a, "period": name, "days": int(m.sum()), "EGARCH gain over GJR-N (QLIKE)": mean,
                         "CI95 low": mean - 1.96 * se, "CI95 high": mean + 1.96 * se, "DM stat": stat,
                         "p (2-sided)": 2 * min(p1, 1 - p1), "years EGARCH better": f"{int((yr > 0).sum())}/{len(yr)}"})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "egarch_vs_gjr.csv", index=False)
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
