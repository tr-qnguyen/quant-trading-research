import numpy as np
import pandas as pd
import pytest

from lab.signals import volatility as vol
from research.foundation import calculate as calc
from research.foundation import series

OUTPUT = calc.OUT / "indicators.parquet"


def synthetic(n=400, seed=7, utc_days=True):
    rng = np.random.default_rng(seed)
    ret = rng.normal(0, 0.02, n)
    idx = pd.date_range("2022-01-02", periods=n, freq="D" if utc_days else "B", tz="UTC", name="close_time")
    close = 100 * np.exp(np.cumsum(ret))
    df = pd.DataFrame({"close": close}, index=idx)
    df["ret"] = np.log(df["close"]).diff()
    return df


def values(rows, indicator, parameter):
    sel = rows[(rows.indicator == indicator) & (rows.parameter == parameter)]
    return sel.set_index("close_time")["value"]


def test_schema_and_units():
    rows = calc.calculate("BTC", synthetic())
    assert list(rows.columns) == calc.SCHEMA
    assert str(rows["close_time"].dt.tz) == "UTC" and str(rows["available_at"].dt.tz) == "UTC"
    assert set(rows.indicator) == {"roc", "z", "sigma_fc", "sigma_fc_ann", "rv"}
    assert (rows.asset == "BTC").all() and (rows.role == "target").all()


def test_roc_z_sigma_formulas_on_synthetic_data():
    df = synthetic()
    rows = calc.calculate("BTC", df)
    t = df.index[-1]
    roc = values(rows, "roc", "n=14")[t]
    assert roc == pytest.approx(df["ret"].iloc[-14:].sum())
    # sigma used by z: EWMA(0.94) of returns <= t, started from the mean of the first 30 squared returns
    r = df["ret"].dropna().to_numpy()
    v = np.mean(r[:30] ** 2)
    for x in r[30:]:
        v = 0.94 * v + 0.06 * x ** 2
    assert values(rows, "z", "n=14")[t] == pytest.approx(roc / (np.sqrt(v) * np.sqrt(14)))
    # forecast for the next day, known at close t: same recursion, next slot
    fc = values(rows, "sigma_fc", "model=EWMA94;for=close_time")
    nxt = t + pd.Timedelta(days=1)
    expected_next = vol.ewma_variance(pd.concat([df["ret"].dropna() ** 2, pd.Series([np.nan], index=[nxt])]))
    assert fc[nxt] == pytest.approx(np.sqrt(expected_next.iloc[-1]))
    rv = values(rows, "rv", "window=21")[t]
    assert rv == pytest.approx(np.sqrt(np.mean(r[-21:] ** 2)))


def test_annualisation_uses_periods_per_year():
    rows = calc.calculate("BTC", synthetic())
    d = values(rows, "sigma_fc", "model=EWMA94;for=close_time")
    a = values(rows, "sigma_fc_ann", "model=EWMA94;x sqrt(365)")
    assert np.allclose(a.dropna(), d.dropna() * np.sqrt(365))


def test_missing_data_window_rule():
    df = synthetic()
    df.iloc[-3:, df.columns.get_loc("ret")] = np.nan    # 3 of the last 14 returns missing -> 11/14 < 90 %
    rows = calc.calculate("BTC", df)
    assert np.isnan(values(rows, "roc", "n=14")[df.index[-1]])
    assert not np.isnan(values(rows, "roc", "n=130")[df.index[-1]])   # 127/130 >= 90 %
    flagged = rows[(rows.indicator == "roc") & (rows.parameter == "n=14") & rows.value.isna()]
    assert (flagged.data_quality == "insufficient_or_excluded_data").all()


def test_no_value_changes_when_later_data_is_removed():
    df = synthetic()
    full = calc.calculate("BTC", df)
    for cut in [df.index[200], df.index[333]]:
        part = calc.calculate("BTC", df[df.index < cut])
        key = ["indicator", "parameter", "close_time"]
        a = full[full.available_at < cut].set_index(key)["value"].sort_index()
        b = part[part.available_at < cut].set_index(key)["value"].sort_index()
        pd.testing.assert_series_equal(a, b)


def test_forecasts_are_known_before_the_bar_they_forecast():
    rows = calc.calculate("BTC", synthetic())
    fc = rows[rows.indicator.str.startswith("sigma_fc")].dropna(subset=["available_at"])
    assert (fc.available_at < fc.close_time).all()
    other = rows[~rows.indicator.str.startswith("sigma_fc")]
    assert (other.available_at == other.close_time).all()


def test_same_input_same_output():
    df = synthetic()
    pd.testing.assert_frame_equal(calc.calculate("BTC", df), calc.calculate("BTC", df))


@pytest.fixture(scope="module")
def saved():
    if not OUTPUT.exists():
        pytest.skip("run python -m research.foundation.calculate first")
    return pd.read_parquet(OUTPUT)


def test_saved_output_covers_all_instruments(saved):
    assert set(saved.instrument_key) == set(calc.INSTRUMENTS)
    for key in ["BTC", "NQ_FUT", "ES_FUT", "GOLD_PERP"]:
        last = saved[(saved.instrument_key == key) & saved.value.notna()]
        assert {"roc", "z", "sigma_fc", "rv"} <= set(last.indicator), key
    gold = saved[saved.instrument_key == "GOLD_PERP"]
    assert (gold.data_quality != "ok").all()          # every XAUUSDT row is flagged as opened-holdout data


@pytest.mark.parametrize("key", ["BTC", "GOLD_PERP", "GOLD_ETF", "GOLD_FUT"])
def test_saved_output_reproduces_for_ewma_instruments(saved, key):
    fresh = calc.calculate(key).sort_values(["indicator", "parameter", "close_time"]).reset_index(drop=True)
    old = saved[saved.instrument_key == key].sort_values(["indicator", "parameter", "close_time"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(fresh[calc.SCHEMA], old[calc.SCHEMA], check_dtype=False)


@pytest.mark.parametrize("key", ["NQ_FUT", "ES_FUT"])
def test_saved_gjr_forecast_matches_an_independent_last_refit(saved, key):
    """Re-fit GJR once at the last monthly refit date and filter to the end: must equal the saved forecasts."""
    r = series.LOADERS[key]()["ret"].dropna()
    months = r.index.strftime("%Y-%m")
    i = np.flatnonzero(months == months[-1])[0]
    a, b, g, _, var = vol.fit_garch_family(r.to_numpy()[:i], True, "normal")
    omega = (1 - a - b - g / 2) * var
    h, x = var, r.to_numpy()
    for t in range(i):
        h = omega + (a + g * (x[t] < 0)) * x[t] ** 2 + b * h
    expected = []
    for t in range(i, len(x)):
        expected.append(h)
        h = omega + (a + g * (x[t] < 0)) * x[t] ** 2 + b * h
    got = values(saved[saved.instrument_key == key], "sigma_fc", "model=GJR-N;for=close_time")
    assert np.allclose(got.reindex(r.index[i:]).to_numpy(), np.sqrt(expected))
