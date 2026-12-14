"""Independent check of lab.signals.volatility.fit_egarch: own scalar EGARCH log-likelihood (plain loop, no shared code)
maximised by the Nelder-Mead of garch_fit_audit.py from 4 starts. Read-only; prints one row per sample.
Run: python -m research.article15.egarch_audit
"""
import math
import time

import numpy as np

from lab.signals import volatility as vol
from research.article15 import run
from research.article15.garch_fit_audit import nelder_mead


def loglik(p, r):
    c, a, b, g = p
    if not (-1 <= c <= 1 and 0 <= a <= 0.5 and 0.5 <= b <= 0.999 and -0.5 <= g <= 0.5):
        return -1e18
    var = sum(x * x for x in r) / len(r)
    lv, k, lh, ll = math.log(var), math.sqrt(2 / math.pi), math.log(var), 0.0
    for x in r:
        z = x / math.exp(lh / 2)
        ll -= 0.5 * (lh + z * z)
        lh = min(max((1 - b) * (lv + c) + b * lh + a * (abs(z) - k) + g * z, lv - 30), lv + 30)
    return ll


def main():
    for asset, n in (("NQ", 2800), ("NQ", 7000), ("ES", 7000), ("BTC", 1500), ("GOLD", 5000)):
        r = run.series(asset).r.to_numpy()[:n]
        t0 = time.perf_counter()
        prod = vol.fit_egarch(r)
        dt = time.perf_counter() - t0
        lp = loglik(prod[:4], r)
        best = max((nelder_mead(lambda *p: loglik(p, r), np.array(s, float))[0] for s in
                    ([0, 0.1, 0.95, -0.05], [0.2, 0.05, 0.98, -0.1], [-0.2, 0.2, 0.9, 0.0], [0, 0.15, 0.97, -0.15])),
                   key=lambda p: loglik(p, r))
        lb = loglik(best, r)
        print(f"{asset} n={len(r)} prod c,a,b,g={np.round(prod[:4], 4)} ll={lp:.4f} ({dt:.1f}s) | "
              f"NM {np.round(best, 4)} ll={lb:.4f} | gap(NM-prod)={lb - lp:.5f}", flush=True)


if __name__ == "__main__":
    main()
