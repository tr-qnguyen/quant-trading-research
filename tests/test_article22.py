import copy

from research.article22 import evaluate as e22
from research.article23 import evaluate as e23

H = ("4h", "24h", "72h", "120h")


def t(p=0.001, diff=-0.01, ci_hi=-0.01):
    return {"p_better": p, "diff": diff, "rel": ci_hi, "rel_ci95": (ci_hi - 0.02, ci_hi)}


def cal_ok():
    return {"lower_1pct": (0.01, (0.005, 0.015)), "upper_1pct": (0.01, (0.005, 0.015))}


def cmp22(over=None):
    tests = {k: t() for k in ("IS98", "IS80", "MAE", "B_m1", "B_m2", "B_m3", "B_pm1", "B_pm1_2b")}
    one = {h: {"tests": copy.deepcopy(tests)} for h in H}
    c = {m: copy.deepcopy(one) for m in ("M1_L3", "M1_L1", "M1_L5")}
    for (m, h, k), v in (over or {}).items():
        c[m][h]["tests"][k] = v
    return c


def test_a22_clear_win_passes():
    assert e22.decide(cmp22())["passes"]


def test_a22_one_winning_horizon_is_not_enough():
    c = cmp22({("M1_L3", "72h", "B_pm1"): t(p=0.4), ("M1_L3", "120h", "B_pm1_2b"): t(p=0.3)})
    r = e22.decide(c)
    assert r["1_wins_touch_pm1"] == ["24h"] and not r["passes"]


def test_a22_worse_stop_touch_or_tail_blocks():
    assert not e22.decide(cmp22({("M1_L3", "120h", "B_m3"): t(ci_hi=0.05)}))["passes"]
    assert not e22.decide(cmp22({("M1_L3", "24h", "IS98"): t(ci_hi=0.04)}))["passes"]


def test_a22_sensitivity_block_length_must_agree():
    assert not e22.decide(cmp22({("M1_L5", "72h", "B_pm1"): t(p=0.5, diff=0.002)}))["passes"]


def test_a22_untestable_horizon_does_not_pass():
    c = cmp22()
    c["M1_L3"]["72h"] = {"origins": 40, "not_evaluable": True}
    assert not e22.decide(c)["passes"]


def cmp23(over=None):
    c = {h: {"tests": {k: t() for k in ("IS98", "IS98_2b", "IS80", "MAE")}, "calibration": cal_ok()} for h in H}
    for (h, k), v in (over or {}).items():
        c[h]["tests"][k] = v
    return c


def test_a23_win_passes_and_replication_veto_blocks():
    rep_ok = cmp23({(h, "IS98"): t(p=0.5) for h in H})
    assert e23.decide(cmp23(), rep_ok)["passes"]
    rep_bad = cmp23({("72h", "IS98"): t(p=0.99)})
    r = e23.decide(cmp23(), rep_bad)
    assert r["replication_worse"] == ["72h"] and not r["passes"]


def test_a23_guardrail_and_calibration_block():
    rep = cmp23({(h, "IS98"): t(p=0.5) for h in H})
    assert not e23.decide(cmp23({("4h", "IS98"): t(ci_hi=0.05)}), rep)["passes"]
    c = cmp23()
    for h in ("24h", "72h"):
        c[h]["calibration"] = {"lower_1pct": (0.03, (0.02, 0.04)), "upper_1pct": (0.01, (0.005, 0.015))}
    assert not e23.decide(c, rep)["passes"]
