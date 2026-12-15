"""Data contract (SPEC section 3) on the REAL Parquet files in data/processed. Skipped if data is not downloaded."""
import pandas as pd
import pytest

from lab.data.store import PROCESSED

FILES = sorted(PROCESSED.glob("*.parquet"))
INDEX_NAME = {"funding": "funding_time", "oi_5m": "create_time", "QQQ_1d": "close_time", "NDX_1d": "close_time", "SPX_1d": "close_time", "EURUSD_1d": "close_time"}


@pytest.mark.skipif(not FILES, reason="no data yet — run python -m lab.data.download")
@pytest.mark.parametrize("path", FILES, ids=[p.stem for p in FILES])
def test_processed_file_meets_contract(path):
    df = pd.read_parquet(path)  # read directly (not via load) to also check the holdout part
    expected = next((v for k, v in INDEX_NAME.items() if k in path.stem), "open_time")
    assert df.index.name == expected
    assert str(df.index.tz) == "UTC"
    assert df.index.is_monotonic_increasing and df.index.is_unique
    numeric = df.drop(columns=["us_session"], errors="ignore")
    assert (numeric.dtypes == "float64").all()
    if "_mark_" in path.stem:
        assert "volume" not in df.columns
