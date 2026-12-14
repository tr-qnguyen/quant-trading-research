"""Audit of the claim "single-asset momentum needs 31-87 years" (research/foundation/sample_size.py, section 2).
Descriptive arithmetic on pre-cutoff returns only: no signal is tested, no trial is logged. Deterministic.
python -m research.foundation.sample_size_audit
"""
import math
from statistics import NormalDist

import numpy as np

from research.foundation import sample_size as ss
from research.foundation.momentum.run import SPLIT
from research.foundation.series import LOADERS

Z = NormalDist().inv_cdf
ICS, HS, SRS = (0.02, 0.05, 0.10), (1, 5, 20), (0.3, 0.5, 1.0)


def years_sharpe(sr, alpha=0.05, power=0.80, m=1):
    """Years of i.i.d. returns for a two-sided t-test of mean = 0 (equivalently Sharpe = 0) at annual Sharpe sr:
    ((z_{1-alpha/(2m)} + z_power) / sr)^2. Daily data does not help: N_days * SR_daily^2 = years * SR^2."""
    return ((Z(1 - alpha / (2 * m)) + Z(power)) / sr) ** 2


def n_ic(ic, alpha=0.05, power=0.80, m=1):
    """Independent observations to detect a correlation ic (Fisher z): ((z_a + z_b) / atanh(ic))^2 + 3."""
    return ((Z(1 - alpha / (2 * m)) + Z(power)) / math.atanh(ic)) ** 2 + 3


def min_ic(n_eff, alpha=0.05, power=0.80, m=1):
    return math.tanh((Z(1 - alpha / (2 * m)) + Z(power)) / math.sqrt(n_eff - 3))


def main():
    p = print
    p("== A. The 31-87 years claim (sample_size.py: n_needed(sr) with sd 1 = ((z_a+z_b)/SR)^2) ==")
    p(f"z_0.975 = {Z(0.975):.4f}, z_0.80 = {Z(0.80):.4f}; Holm first step m=36: z = {Z(1 - 0.05 / 72):.4f}")
    for sr in SRS:
        assert abs(years_sharpe(sr) - ss.n_needed(sr)) < 1e-9
        p(f"annual SR {sr}: {years_sharpe(sr):.1f} years (m=1), {years_sharpe(sr, m=36):.1f} years (m=36)")
    p("Meaning: years of i.i.d. returns for a t-test of the MEAN return (Sharpe) of one rule, two-sided 5 %, power "
      "80 %. It is not the sample size for a directional / IC test, and it assumes i.i.d. returns (fat tails and "
      "volatility clustering make it larger, not smaller).")

    p("\n== B. Directional IC test: n = ((z_a+z_b)/atanh(IC))^2 + 3 independent obs; overlapping h-day outcomes: "
      "N_eff = N / h ==")
    for ic in ICS:
        p(f"IC {ic}: n = {n_ic(ic):.0f} (m=1), {n_ic(ic, m=36):.0f} (m=36)")
    for name in ("NQ_FUT", "ES_FUT"):
        df = LOADERS[name]()
        r = df["ret"]
        n_all = int(r.notna().sum())
        n_val = int(r[df.index >= df.index[int(len(df) * SPLIT)]].notna().sum())
        per_year = n_all / ((df.index[-1] - df.index[0]).days / 365.25)
        p(f"{name} (fixed loader): {df.index[0].date()} -> {df.index[-1].date()}, valid returns N = {n_all} "
          f"({per_year:.0f}/y), validation (last 40 %) N = {n_val}")
        for h in HS:
            for label, n in (("full", n_all), ("validation", n_val)):
                ne = n / h
                p(f"  h={h:2d} {label:10s}: N_eff = {ne:7.0f}; min detectable IC (80 %) = {min_ic(ne):.3f} (m=1), "
                  f"{min_ic(ne, m=36):.3f} (m=36)")
            p(f"  h={h:2d} years needed for IC 0.02/0.05/0.10 (m=1): " + ", ".join(
                f"{n_ic(ic) * h / per_year:.1f}" for ic in ICS) + "; m=36: " + ", ".join(
                f"{n_ic(ic, m=36) * h / per_year:.1f}" for ic in ICS))

    p("\n== C. ACF of squared returns: what lag 20 measures ==")
    for name in ("NQ_FUT", "ES_FUT", "BTC"):
        r = LOADERS[name]()["ret"].to_numpy()
        lags = np.arange(1, 253)
        a = ss.acf(r ** 2, lags)
        first_half = int(lags[np.argmax(a <= a[0] / 2)]) if (a <= a[0] / 2).any() else None
        phi = (a[19] / a[0]) ** (1 / 19) if a[19] > 0 else float("nan")
        p(f"{name}: ACF r^2 lag 1 {a[0]:.3f}, 5 {a[4]:.3f}, 20 {a[19]:.3f}, 60 {a[59]:.3f}, 120 {a[119]:.3f}, "
          f"250 {a[249]:.3f}, lag 1260 (~5 y) {ss.acf(r ** 2, [1260])[0]:.3f}")
        p(f"  half-life: first lag with ACF <= ACF(1)/2 = {first_half} obs; geometric fit rho_k = rho_1 phi^(k-1) "
          f"through lags 1 and 20: phi = {phi:.4f}, half-life = {math.log(0.5) / math.log(phi):.1f} obs")
    p("Reading: lag 20 = about one trading month. A positive ACF of r^2 there is volatility clustering on a 1-2 month "
      "scale. It says nothing about a ~5-year bear-market cycle.")

    p("\n== D. Bear-market count (separate empirical count, sample_size.bear_markets) ==")
    p("Rule: on close prices (futures: continuous front month, roll jumps of ~0.5-1 % included), a bear starts at the last peak once the index is >= 20 % "
      "below it; it ends at the trough once the index has risen >= 20 % from that trough; then a new peak is tracked "
      "(Lunde-Timmermann style symmetric 20 % filters). An episode still open at the end is counted.")
    for name in ("NQ_FUT", "ES_FUT", "NQ_CASH", "ES_CASH"):
        df = LOADERS[name]()
        bears = ss.bear_markets(df["close"].to_numpy())
        years = (df.index[-1] - df.index[0]).days / 365.25
        starts = sorted({df.index[s].year for s, _, _ in bears})
        p(f"{name}: {len(bears)} bear episodes in {years:.1f} y ({years / max(len(bears), 1):.1f} y per episode); "
          f"distinct start years {len(starts)}: {starts}")
    p("Episodes cluster (2000-2002, 2008-2009); counting them is not an ACF property and gives a small, "
      "non-independent sample of regimes.")


if __name__ == "__main__":
    main()
