"""Article 23 corrected conditional EVT (design.md section 2): marginal tail quantile from a GPD on ALL excesses."""
import math

import numpy as np

from research.article21 import tails as tl


def evt_quantile_marginal(losses, times, run, p, u_q=0.90, min_clusters=30):
    """Marginal quantile of a loss variable at exceedance probability p (McNeil-Frey 2000, POT on standardized losses).

    u = u_q quantile; GPD (xi, beta) by ML on every excess over u; q_p = u + beta/xi ((p / Fbar_u)^(-xi) - 1).
    No extremal index: theta matters for return levels of block maxima, not for one forecast's quantile.
    Runs declustering (gap >= run) only counts independent clusters; None if fewer than min_clusters."""
    losses = np.asarray(losses, float)
    u = float(np.quantile(losses, u_q))
    sel = losses > u
    maxima, n_exc = tl.decluster_runs(np.asarray(times)[sel], losses[sel], run)
    if len(maxima) < min_clusters:
        return None
    fit = tl.gpd_fit(losses[sel] - u)
    ratio = p / (n_exc / len(losses))
    xi, beta = fit["xi"], fit["beta"]
    q = u + (beta * math.log(1 / ratio) if abs(xi) < 1e-9 else beta / xi * (ratio ** (-xi) - 1))
    return {"q": float(q), "u": u, "clusters": int(len(maxima)), "exceedances": int(n_exc),
            "theta": len(maxima) / n_exc, **fit}
