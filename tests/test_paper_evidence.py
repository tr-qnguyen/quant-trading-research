"""Paper journal: instrument, spread at plan time and structured SRL2 evidence (lab/live/paper.py)."""
import json

import pandas as pd

from lab.live import paper
from tests.test_paper import PLAN, T0


def test_evidence_fields_parse_key_value_text():
    assert paper.evidence_fields("level=PDL 99.2; sweep = 98.9 ;note") == {"level": "PDL 99.2", "sweep": "98.9"}
    assert paper.evidence_fields(None) == {}


def test_srl2_plan_must_carry_every_evidence_key_other_strategies_are_free_text():
    full = "level=PDL 99.2; sweep=low 98.9; reclaim=close 99.9; of1=delta -350 (p75 210); of2=imb 0.12"
    assert paper.evidence_check({"strategy_version": "SRL2-v0", "setup_evidence": full}) == "complete"
    assert paper.evidence_check({"strategy_version": "srl2-v1", "setup_evidence": "level=PDL; sweep=1"}) == \
        "missing: reclaim, of1, of2"
    assert paper.evidence_check({"strategy_version": "", "setup_evidence": "swept PDL"}) == ""


def test_spread_from_book_ticker():
    get = lambda url: json.dumps({"bidPrice": "99.9", "askPrice": "100.1"}).encode()
    assert paper.spread_now(get) == round(0.2 / 100 * 1e4, 4)


def test_add_plan_records_instrument_spread_and_evidence_check():
    plan = {**PLAN, "strategy_version": "SRL2-v0", "setup_evidence": "level=PDL; sweep=98.9", "spread_bp": 0.01}
    j = paper.add_plan(paper.read(paper.JOURNAL.parent / "does_not_exist.csv"), plan, T0 + pd.Timedelta("1min"))
    row = j.iloc[-1]
    assert row.instrument == "BTCUSDT" and row.spread_bp == 0.01 and row.evidence_check == "missing: reclaim, of1, of2"
    text = "\n".join(paper.evaluate(j.assign(status="CLOSED", net_r=1.0, net_pnl_usd=4.5, exit_utc=str(T0))))
    assert "SRL2 evidence complete on 0 of 1 SRL2 trades" in text
