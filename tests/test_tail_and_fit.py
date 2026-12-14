"""Dashboard tail warning from the versioned calibration artifact, GJR fit status and fallback (lab/live/presession.py)."""
import numpy as np
import pandas as pd
import pytest

from lab.live import presession as p
from lab.signals import volatility


def cal(**over):
    e = {"model": "GJR-N", "estimator": volatility.ESTIMATOR_VERSION, "series": "NDX-yahoo-1d", "period": ["2010-01-04", "2025-12-02"],
         "days": 4004, "uses_test_year": False, "ratio 1%": 1.7, "ratio 0.1%": 5.2}
    e.update(over)
    return {"assets": {"NQ": e}}


def test_tail_warning_valid_when_model_estimator_and_series_match():
    st, txt = p.tail_warning("NQ", cal())
    assert st == p.VALID and "1.7x" in txt and "5.2x" in txt and "not a maximum move" in txt


@pytest.mark.parametrize("over, word", [({"model": "EWMA94"}, "page runs GJR-N"),
                                        ({"estimator": "grid-v1"}, "stale"),
                                        ({"uses_test_year": True}, "holdout"),
                                        ({"series": "QQQ-yahoo-1d"}, "proxy only")])
def test_tail_warning_refuses_incompatible_calibration(over, word):
    st, txt = p.tail_warning("NQ", cal(**over))
    assert st == p.NOT_VALIDATED and word in txt


def test_tail_warning_missing_artifact_or_asset(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "TAIL_CAL", tmp_path / "absent.json")
    assert p.tail_warning("NQ")[0] == p.NOT_VALIDATED
    assert p.tail_warning("ES", cal())[0] == p.NOT_VALIDATED


def test_gold_calibration_on_gld_is_only_a_proxy():
    c = {"assets": {"GOLD": {"model": "EWMA94", "estimator": "n/a (EWMA, no fit)", "series": "GLD-yahoo-1d",
                             "period": ["2013-01-02", "2025-12-02"], "days": 3250, "uses_test_year": False,
                             "ratio 1%": 2.5, "ratio 0.1%": 8.6}}}
    st, txt = p.tail_warning("GOLD", c)
    assert st == p.NOT_VALIDATED and "proxy only" in txt and "2.5x" in txt


def closes(n=1200, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2021-01-04", periods=n)
    return pd.Series(100 * np.exp(np.cumsum(0.01 * rng.standard_normal(n))), index=idx)


def test_failed_gjr_fit_falls_back_to_ewma_and_says_so(monkeypatch):
    def boom(r, nxt, keep=0):
        raise ValueError("no finite log-likelihood")
    monkeypatch.setattr(p, "gjr_path", boom)
    c = closes()
    s = p.sigma_path(c, "NQ")
    assert "GJR fit failed" in s.attrs["fallback"] and np.isfinite(s.iloc[-1])
    v = p.vol_panel(c, "NQ", sig=s)
    assert v["model"] == "EWMA94 FALLBACK" and v["tail"][0] == p.NOT_VALIDATED and v["fits"] == []


def test_fit_bounds_flags_active_constraints():
    row = pd.Series({"alpha": 0.0, "beta": 0.88, "gamma": 0.19})
    assert p.fit_bounds(row) == ["alpha=0"]
    assert p.fit_bounds(pd.Series({"alpha": 0.02, "beta": 0.9, "gamma": 0.13})) == []


def summ(**over):
    s = {"NQ": {"choice": "GJR-N", "estimator": volatility.ESTIMATOR_VERSION, "reason": "SWITCH to GJR-N: beats EWMA94"},
         "BTC": {"choice": "EWMA94", "estimator": volatility.ESTIMATOR_VERSION, "reason": "KEEP EWMA94 (NO CLEAR WINNER vs EWMA94)"},
         "GOLD": {"choice": "EWMA94", "estimator": volatility.ESTIMATOR_VERSION, "reason": "KEEP EWMA94"}}
    s["NQ"].update(over)
    return s


def test_model_evidence_valid_only_when_the_comparison_chose_the_model_the_page_runs():
    st, txt = p.model_evidence("NQ", summ())
    assert st == p.VALID and "GJR-N" in txt
    assert p.model_evidence("BTC", summ())[0] == p.VALID and "NO CLEAR WINNER" in p.model_evidence("BTC", summ())[1]
    assert p.model_evidence("NQ", summ(choice="EWMA94"))[0] == p.NOT_VALIDATED
    assert p.model_evidence("NQ", summ(estimator="grid-v1"))[0] == p.NOT_VALIDATED
    assert p.model_evidence("ES", summ())[0] == p.NOT_VALIDATED                 # no entry for the asset
    st, txt = p.model_evidence("GOLD", summ())
    assert st == p.NOT_VALIDATED and "GLD" in txt


def test_model_evidence_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "MODEL_SUMMARY", tmp_path / "none.json")
    assert p.model_evidence("NQ")[0] == p.NOT_VALIDATED


def decision(**over):
    d = {"NQ": {"model": "GJR-N", "decided": "2026-12-08", "by": "owner",
                "challengers": "EGARCH-N (v3 rule pick; vs GJR-N p 0.78, not significant)"}}
    d["NQ"].update(over)
    return d


def test_model_evidence_states_the_challenger_and_the_owner_decision():
    st, txt = p.model_evidence("NQ", summ(), decision())
    assert st == p.VALID and "EGARCH-N" in txt and "owner" in txt and "2026-12-08" in txt
    assert p.model_evidence("NQ", summ(), decision(model="EGARCH-N"))[0] == p.NOT_VALIDATED    # page != decision
    assert p.model_evidence("NQ", summ(), {})[0] == p.VALID                                      # no decision on file
