"""Audit of the GJR-GARCH grid-search fits (research/asset_data_model_review.md section F.3).

Questions: is the grid optimum the real constrained maximum of the likelihood? Does it depend on the starting point?
Why does alpha sit at its lower bound 0 so often (NQ scenario B: 144 of 216 refits), and does that bound matter?

Independent of the production estimator (lab.signals.volatility.fit_garch_family): own scalar log-likelihood and own
Nelder-Mead search, written from the model definition, not copied from the production code.
Model (as declared in E.0): r_t = eps_t (zero mean), h_t+1 = omega + (alpha + gamma 1[r_t < 0]) r_t^2 + beta h_t,
omega = (1 - alpha - beta - gamma/2) * mean(r^2) (variance targeting), h_1 = mean(r^2), Gaussian quasi-likelihood
-1/2 sum(ln h_t + r_t^2 / h_t). Production region: 0 <= alpha <= 0.3, 0.5 <= beta, 0 <= gamma <= 0.3,
alpha + beta + gamma/2 < 0.999. Relaxed region (diagnostic only, never used for forecasts): alpha may go below 0 as long
as alpha + gamma >= 0 and every h_t stays positive.

For every audited refit: grid (alpha, beta, gamma) and its log-likelihood, the best Nelder-Mead optimum from 3 starts in
the production region, the relaxed optimum, LR = 2 (LL_relaxed - LL_constrained), and the next-day sigma under each.
Refits audited: every January refit plus every refit where the grid put alpha at 0 in a March, June, September or
December (a sample, to keep the run near 10 minutes). Output: output/garch_fit_audit.csv, garch_fit_audit.json.
No trial row: nothing is chosen. Run: python -m research.article15.garch_fit_audit        (estimator grid-v1)
                                     python -m research.article15.garch_fit_audit --v2   (grid+pattern-v2)
"""
import json
import math

import numpy as np
import pandas as pd

from lab.signals import volatility as vol
from research.article15 import run

STARTS = [(0.03, 0.88, 0.12), (0.08, 0.85, 0.05), (0.01, 0.95, 0.06)]


def loglik(r, a, b, g, relaxed=False):
    """Gaussian quasi log-likelihood; -inf outside the allowed region."""
    if relaxed:
        if a + g < 0 or a < -0.3 or g > 0.6 or b < 0 or a + b + g / 2 >= 0.999:
            return -math.inf
    elif not (0 <= a <= 0.3 and 0.5 <= b and 0 <= g <= 0.3 and a + b + g / 2 < 0.999):
        return -math.inf
    var = sum(x * x for x in r) / len(r)
    w = (1 - a - b - g / 2) * var
    h, ll = var, 0.0
    for x in r:
        if h <= 0:
            return -math.inf
        ll -= 0.5 * (math.log(h) + x * x / h)
        h = w + (a + (g if x < 0 else 0.0)) * x * x + b * h
    return ll


def next_var(r, a, b, g):
    var = sum(x * x for x in r) / len(r)
    w = (1 - a - b - g / 2) * var
    h = var
    for x in r:
        h = w + (a + (g if x < 0 else 0.0)) * x * x + b * h
    return h


def nelder_mead(f, x0, step=0.02, tol=1e-7, max_iter=600):
    """Maximise f from x0 (standard reflection / expansion / contraction / shrink)."""
    n = len(x0)
    pts = [np.array(x0, float)] + [np.array(x0, float) + step * np.eye(n)[i] for i in range(n)]
    vals = [f(*p) for p in pts]
    for _ in range(max_iter):
        order = np.argsort(vals)[::-1]
        pts, vals = [pts[i] for i in order], [vals[i] for i in order]
        if abs(vals[0] - vals[-1]) < tol and np.isfinite(vals[-1]):
            break
        c = np.mean(pts[:-1], axis=0)
        xr = c + (c - pts[-1]); fr = f(*xr)
        if fr > vals[0]:
            xe = c + 2 * (c - pts[-1]); fe = f(*xe)
            pts[-1], vals[-1] = (xe, fe) if fe > fr else (xr, fr)
        elif fr > vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = c + 0.5 * (pts[-1] - c); fc = f(*xc)
            if fc > vals[-1]:
                pts[-1], vals[-1] = xc, fc
            else:
                pts = [pts[0] + 0.5 * (p - pts[0]) for p in pts]
                vals = [f(*p) for p in pts]
    i = int(np.argmax(vals))
    return pts[i], vals[i]


def audit_fit(r, estimator=vol.LEGACY_ESTIMATOR):
    """Columns "grid" = the production estimator named by `estimator` (default: the article 15 v1 grid)."""
    a0, b0, g0, _, _ = vol.fit_garch_family(r, asym=True, dist="normal", estimator=estimator)
    ll_grid = loglik(r, a0, b0, g0)
    best = max((nelder_mead(lambda a, b, g: loglik(r, a, b, g), s) for s in STARTS + [(a0, b0, g0)]),
               key=lambda t: t[1])
    starts_ll = [nelder_mead(lambda a, b, g: loglik(r, a, b, g), s)[1] for s in STARTS[:2]]
    rel = nelder_mead(lambda a, b, g: loglik(r, a, b, g, relaxed=True), best[0])
    rel = max([rel, nelder_mead(lambda a, b, g: loglik(r, a, b, g, relaxed=True), (-0.02, b0, g0 + 0.04))],
              key=lambda t: t[1])
    sg = math.sqrt(next_var(r, a0, b0, g0))
    return {"alpha grid": a0, "beta grid": b0, "gamma grid": g0, "LL grid": ll_grid,
            "alpha NM": best[0][0], "beta NM": best[0][1], "gamma NM": best[0][2], "LL NM": best[1],
            "LL NM - grid": best[1] - ll_grid, "LL spread across starts": max(starts_ll) - min(starts_ll),
            "alpha relaxed": rel[0][0], "beta relaxed": rel[0][1], "gamma relaxed": rel[0][2],
            "LR relaxed vs constrained": 2 * max(rel[1] - best[1], 0.0),
            "sigma next grid": sg,
            "sigma next NM / grid - 1": math.sqrt(next_var(r, *best[0])) / sg - 1,
            "sigma next relaxed / grid - 1": math.sqrt(next_var(r, *rel[0])) / sg - 1}


def refit_days(index, min_days):
    months = index.strftime("%Y-%m")
    starts = np.flatnonzero(np.r_[True, months[1:] != months[:-1]])
    return [i for i in starts if i >= min_days]


def series_sets():
    nq = run.series("NQ")
    return {"NQ-A": nq, "NQ-B": nq[nq.index >= "2006-01-04"], "ES": run.series("ES")}


def main(estimator=vol.LEGACY_ESTIMATOR, tag=""):
    rows = []
    for name, df in series_sets().items():
        r = df.r.to_numpy()
        for i in refit_days(df.index, run.ASSETS["NQ"]["min_days"]):
            d = df.index[i]
            a0 = vol.fit_garch_family(r[:i], asym=True, estimator=vol.LEGACY_ESTIMATOR)[0]   # same sample for v1 and v2
            if not (d.month == 1 or (a0 == 0 and d.month in (3, 6, 9, 12))):
                continue
            row = {"series": name, "estimator": estimator, "refit day": str(d.date()), "n": i,
                   **audit_fit(list(r[:i]), estimator)}
            rows.append(row)
            print(name, row["refit day"], {k: round(v, 4) for k, v in row.items() if isinstance(v, float)}, flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(run.OUT / f"garch_fit_audit{tag}.csv", index=False)
    summ = {}
    for name, g in t.groupby("series"):
        at0 = g["alpha grid"] == 0
        summ[name] = {"fits audited": len(g), "alpha = 0 (grid)": int(at0.sum()),
                      "max LL NM - grid": float(g["LL NM - grid"].max()),
                      "max LL spread across starts": float(g["LL spread across starts"].max()),
                      "max |sigma NM/grid - 1|": float(g["sigma next NM / grid - 1"].abs().max()),
                      "alpha = 0 fits: LR relaxed median / max": [float(g.loc[at0, "LR relaxed vs constrained"].median()),
                                                                   float(g.loc[at0, "LR relaxed vs constrained"].max())]
                      if at0.any() else None,
                      "alpha = 0 fits: relaxed alpha range": [float(g.loc[at0, "alpha relaxed"].min()),
                                                              float(g.loc[at0, "alpha relaxed"].max())] if at0.any() else None,
                      "max |sigma relaxed/grid - 1|": float(g["sigma next relaxed / grid - 1"].abs().max())}
    (run.OUT / f"garch_fit_audit{tag}.json").write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    import sys
    if "--v2" in sys.argv:                          # audit the corrected estimator on the same refits
        main(vol.ESTIMATOR_VERSION, "_v2")
    else:
        main()
