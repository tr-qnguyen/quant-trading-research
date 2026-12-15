"""Article 25 evaluation (design.md: Validation, Decision rule, Trials). Run once after research.article25.run:
    python -m research.article25.evaluate  -> output/result.json, report.md; 8 trials the first time.
"""
import json

import numpy as np
import pandas as pd

from lab.backtest import trials
from lab.data.store import PROCESSED
from lab.live.board import COSTS
from research.article25 import model as md
from research.article25 import run as ru

STRATEGY, VERSION = "a25_plan_evaluator", "1.0"
TEST_YEARS = (2023, 2024, 2025)
BENCH = ("M0", "M1", "M0cal")
LOSSES = {"log_loss": md.log_loss, "brier": md.brier}
CAL_TOL, CAL_MIN_N = 0.05, 200


def usable(plans):
    """Plans with every feature, a label and a risk; the rest is counted by reason."""
    why = pd.Series("", index=plans.index)
    why[plans["drop"].notna()] = plans["drop"]
    for c in ru.FEATURES + ["risk_usd", "rr", "p_M0", "p_M1"]:
        why[(why == "") & plans[c].isna()] = f"missing {c}"
    return plans[why == ""].copy(), why[why != ""].value_counts().to_dict()


def fit_predict(train, test):
    """LR and isotonic-recalibrated M0 fitted on `train`, predicted on `test`."""
    Xtr, Xte = md.standardize(train[ru.FEATURES].to_numpy(), test[ru.FEATURES].to_numpy())
    w = md.lr_fit(Xtr, train.y.to_numpy())
    iso = md.isotonic_fit(train.p_M0.to_numpy(), train.y.to_numpy())
    return md.lr_predict(w, Xte), md.isotonic_predict(iso, test.p_M0.to_numpy()), w


def walk_forward(df):
    """Expanding-window folds by calendar year; training = plans whose label ended before the fold started."""
    parts, coefs = [], {}
    end = df.t + pd.to_timedelta(df.hold_h, unit="h")
    for y in TEST_YEARS:
        start = pd.Timestamp(f"{y}-01-01", tz="UTC")
        test = df[(df.period == "A") & (df.t.dt.year == y)].copy()
        train = df[(df.period == "A") & (end <= start)]
        test["p_LR"], test["p_M0cal"], w = fit_predict(train, test)
        test["fold"] = y
        coefs[y] = {"n_train": len(train), "w": dict(zip(["intercept"] + ru.FEATURES, map(float, w)))}
        parts.append(test)
    return pd.concat(parts), coefs


def day_codes(t):
    d = t.dt.floor("D")
    return pd.factorize(d, sort=True)[0], d.nunique()


def compare(test):
    """Pooled loss differences LR - benchmark (per-day means, widest day-block CI) and per-year means."""
    y = test.y.to_numpy()
    codes, n_days = day_codes(test.t)
    out = {}
    for lname, f in LOSSES.items():
        lr = f(test.p_LR.to_numpy(), y)
        out[lname] = {"LR": float(lr.mean())}
        for b in BENCH:
            lb = f(test[f"p_{b}"].to_numpy(), y)
            daily = np.bincount(codes, lr - lb) / np.bincount(codes)
            ci = md.boot_ci(lambda i: daily[i].mean(), n_days)
            years = {int(yr): {"LR": float(lr[test.fold == yr].mean()), b: float(lb[test.fold == yr].mean())}
                     for yr in TEST_YEARS}
            out[lname][b] = {"mean": float(lb.mean()), "diff": float(daily.mean()), "ci95": ci, "years": years}
    return out


def m0_only(test):
    """M1 and M0-cal against M0 alone (design: the simpler-model fallback, conditions 1-3)."""
    y = test.y.to_numpy()
    codes, n_days = day_codes(test.t)
    out = {}
    for m in ("M1", "M0cal"):
        res = {}
        for lname, f in LOSSES.items():
            lm, l0 = f(test[f"p_{m}"].to_numpy(), y), f(test.p_M0.to_numpy(), y)
            daily = np.bincount(codes, lm - l0) / np.bincount(codes)
            res[lname] = {"diff": float(daily.mean()), "ci95": md.boot_ci(lambda i: daily[i].mean(), n_days),
                          "years_ok": all(lm[test.fold == yr].mean() <= l0[test.fold == yr].mean() for yr in TEST_YEARS)}
        cal = md.reliability(test[f"p_{m}"].to_numpy(), y)
        res["calibration_ok"] = all(abs(b["mean_p"] - b["observed"]) <= CAL_TOL for b in cal if b["n"] >= CAL_MIN_N)
        res["passes_vs_M0"] = res["calibration_ok"] and all(
            res[k]["ci95"][1] < 0 and res[k]["years_ok"] for k in LOSSES)
        out[m] = res
    return out


def decision_value(test, p_col="p_LR"):
    """Mean net R of plans with EV = p rr - (1 - p) > 0 minus the rest, with the day-block CI."""
    acc = (test[p_col] * test.rr - (1 - test[p_col]) > 0).to_numpy()
    r = test.net_r.to_numpy()
    codes, n_days = day_codes(test.t)
    sa, na = np.bincount(codes, r * acc, n_days), np.bincount(codes, acc.astype(float), n_days)
    sr, nr = np.bincount(codes, r * ~acc, n_days), np.bincount(codes, (~acc).astype(float), n_days)

    def stat(i):
        a, b = na[i].sum(), nr[i].sum()
        return sa[i].sum() / a - sr[i].sum() / b if a and b else np.nan
    ci = md.boot_ci(stat, n_days) if acc.any() and (~acc).any() else (float("nan"), float("nan"))   # one group empty
    return {"accepted": int(acc.sum()), "rejected": int((~acc).sum()),
            "mean_r_accepted": float(r[acc].mean()) if acc.any() else None,
            "mean_r_rejected": float(r[~acc].mean()) if (~acc).any() else None,
            "diff": float(stat(np.arange(n_days))), "ci95": ci}


def decide(cmp, cal, dv):
    c1 = all(cmp[l][b]["ci95"][1] < 0 for l in LOSSES for b in BENCH)
    c2 = all(v["LR"] <= v[b] for l in LOSSES for b in BENCH for v in cmp[l][b]["years"].values())
    c3 = all(abs(b["mean_p"] - b["observed"]) <= CAL_TOL for b in cal if b["n"] >= CAL_MIN_N)
    c4 = bool(np.isfinite(dv["ci95"][0]) and dv["ci95"][0] > 0)      # not evaluable (no accepted plan) = not met
    return {"1_better_than_all_ci": c1, "2_every_year": c2, "3_calibrated": c3, "4_accept_beats_reject": c4,
            "passes": c1 and c2 and c3 and c4}


def descriptive(test):
    y = test.y.to_numpy()
    terc = pd.qcut(test.sigma_24h, 3, labels=["low", "mid", "high"])
    out = {"exits": test.exit_reason.value_counts(normalize=True).round(4).to_dict(), "by_sigma_tercile": {}}
    for k, g in test.groupby(terc, observed=True):
        out["by_sigma_tercile"][str(k)] = {m: float(md.log_loss(g[f"p_{m}"].to_numpy(), g.y.to_numpy()).mean())
                                          for m in ("LR",) + BENCH}
    out["base_rate"] = float(y.mean())
    return out


def period_b(df):
    """Trained on all of period A, scored on period B (NOT CLEAN, no decision weight)."""
    end = df.t + pd.to_timedelta(df.hold_h, unit="h")
    train, test = df[(df.period == "A") & (end <= ru.FIRST_B)], df[df.period == "B"].copy()
    if test.empty:
        return {}
    test["p_LR"], test["p_M0cal"], _ = fit_predict(train, test)
    y = test.y.to_numpy()
    return {"n": len(test), **{l: {m: float(f(test[f"p_{m}"].to_numpy(), y).mean()) for m in ("LR",) + BENCH}
                               for l, f in LOSSES.items()}, "decision_value": decision_value(test)}


def main():
    plans = pd.read_parquet(ru.OUT / "plans.parquet")
    plans["hold_h"] = plans.bracket.map(lambda b: ru.BRACKETS[b]["hold_h"])
    df, dropped = usable(plans)
    df["y"] = (df.exit_reason == "target").astype(float)
    res = {"design_sha256": trials.data_hash([ru.HERE / "design.md"]), "plans": len(plans), "usable": len(df),
           "dropped": dropped, "brackets": {}}
    for name in ru.BRACKETS:
        d = df[df.bracket == name]
        test, coefs = walk_forward(d)
        cmp, cal = compare(test), md.reliability(test.p_LR.to_numpy(), test.y.to_numpy())
        dv = decision_value(test)
        res["brackets"][name] = {"n_test": len(test), "first_origin": str(d.t.min()), "last_origin_A": str(d[d.period == "A"].t.max()),
                                 "compare": cmp, "calibration_LR": cal, "decision_value": dv,
                                 "decision_value_by_model": {m: decision_value(test, f"p_{m}") for m in BENCH},
                                 "verdict": decide(cmp, cal, dv), "simpler_vs_M0": m0_only(test), "coefficients": coefs,
                                 "descriptive": descriptive(test), "period_B_not_clean": period_b(d)}
    res["LR_kept"] = all(b["verdict"]["passes"] for b in res["brackets"].values())
    res["simpler_proposed"] = [m for m in ("M0cal", "M1")
                               if all(b["simpler_vs_M0"][m]["passes_vs_M0"] for b in res["brackets"].values())]
    out = ru.OUT / "result.json"
    first = not out.exists()
    out.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    if first:
        base = {"strategy": STRATEGY, "strategy_version": VERSION, "status": "ok", "timeframe": "4h origins, 1m labels",
                "data_start": str(df.t.min().date()), "data_end": str(ru.LAST_A.date()),
                "data_hash": trials.data_hash([PROCESSED / f"{n}.parquet" for n in
                                               ("BTCUSDT_last_15m", "BTCUSDT_last_1m", "BTCUSDT_mark_1m", "BTCUSDT_oi_5m")]),
                "costs": COSTS}
        for name, b in res["brackets"].items():
            for m in ("LR", "M0cal", "M1", "M0"):
                other = ({"verdict": b["verdict"], "log_loss": b["compare"]["log_loss"]["LR"]} if m == "LR" else
                         {"vs_M0": b["simpler_vs_M0"].get(m), "log_loss": b["compare"]["log_loss"][m]["mean"]} if m != "M0" else
                         {"log_loss": b["compare"]["log_loss"]["M0"]["mean"], "role": "benchmark (board)"})
                trials.log_trial({**base, "params": {"model": m, "bracket": name, **ru.BRACKETS[name], "lambda": 1.0,
                                                     "features": ru.FEATURES, "test_years": TEST_YEARS, "seed": ru.SEED},
                                  "other": other})
    print(json.dumps({k: res[k] for k in ("usable", "dropped", "LR_kept", "simpler_proposed")}, indent=1, default=str))
    for name, b in res["brackets"].items():
        print(name, b["verdict"])


if __name__ == "__main__":
    main()
