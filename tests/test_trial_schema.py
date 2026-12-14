"""Trial-log schema: research/trials.csv columns and the article 15 gold-weekend params (method vs session subset)."""
import csv
import json

import pandas as pd
import pytest

from lab.backtest.trials import FIELDS, TRIALS, log_trial
from research.article15 import log_trials as lt


def test_gold_weekend_record_separates_method_subset_and_dataset():
    for subset in lt.GOLD_SUBSETS:
        rec = lt.gold_weekend_record(subset, pd.Series({"sessions": 45, "QLIKE A": 0.5}))
        prm = rec["params"]
        assert "method" not in prm and prm["session_subset"] == subset
        assert prm["methods"] == lt.GOLD_METHODS and prm["dataset"].startswith("Binance")
        assert set(rec) <= set(FIELDS)


def test_old_layout_is_rejected():
    old = {"method": "Tue-Fri", "model": "EWMA 0.94", "truth": "15m RV per Mon-Fri session"}   # as in T00225
    with pytest.raises(ValueError):
        lt.validate_gold_weekend_params(old)
    with pytest.raises(ValueError):
        lt.validate_gold_weekend_params(dict(lt.gold_weekend_record("Tue-Fri", pd.Series())["params"], session_subset="x"))


def test_new_record_round_trips_through_the_logger(tmp_path):
    path = tmp_path / "trials.csv"
    tid = log_trial(lt.gold_weekend_record("all sessions", pd.Series({"sessions": 226})), path)
    row = next(csv.DictReader(path.open(encoding="utf-8")))
    assert tid == "T00001" and list(row) == FIELDS
    assert json.loads(row["params"])["session_subset"] == "all sessions"


def test_historic_rows_t00223_t00225_are_kept_as_written():
    rows = {r["trial_id"]: r for r in csv.DictReader(TRIALS.open(encoding="utf-8"))}
    old = [json.loads(rows[t]["params"]) for t in ("T00223", "T00224", "T00225")]
    assert [o["method"] for o in old] == lt.GOLD_SUBSETS          # the known label error, documented, never edited
