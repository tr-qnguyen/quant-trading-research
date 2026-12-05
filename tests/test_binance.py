import hashlib
import zipfile

import numpy as np
import pandas as pd
import pytest

from lab.data import binance

ROW_2021 = "1609459200000,28948.19,29055.00,28706.00,29015.00,8037.588,1609462799999,232164597.07,65942,3983.8,115131176.7,0"
HEADER = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore"


def make_zip(tmp_path, text, name="x.zip"):
    p = tmp_path / name
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("x.csv", text)
    return p


def test_vision_url():
    assert binance.vision_url("klines", "BTCUSDT", "1h", "2024-06") == \
        "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2024-06.zip"
    assert binance.vision_url("markPriceKlines", "BTCUSDT", "4h", "2026-12-01", "daily") == \
        "https://data.binance.vision/data/futures/um/daily/markPriceKlines/BTCUSDT/4h/BTCUSDT-4h-2026-12-01.zip"
    assert binance.vision_url("fundingRate", "BTCUSDT", None, "2021-01") == \
        "https://data.binance.vision/data/futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-2021-01.zip"


@pytest.mark.parametrize("text", [ROW_2021 + "\n", HEADER + "\n" + ROW_2021 + "\n"], ids=["no_header", "header"])
def test_parse_klines_with_and_without_header(tmp_path, text):
    df = binance.parse_klines(make_zip(tmp_path, text))
    assert list(df.columns) == ["open", "high", "low", "close", "volume", "taker_buy_volume"]
    assert df.iloc[0]["taker_buy_volume"] == 3983.8
    assert df.index.name == "open_time"
    assert df.index[0] == pd.Timestamp("2021-01-01 00:00", tz="UTC")
    assert (df.dtypes == "float64").all()
    assert df.iloc[0]["close"] == 29015.0


def test_parse_klines_microseconds(tmp_path):
    text = "1609459200000000,1,2,0.5,1.5,10,1609462799999999,0,0,0,0,0\n"
    assert binance.parse_klines(make_zip(tmp_path, text)).index[0] == pd.Timestamp("2021-01-01", tz="UTC")


def test_parse_mark_price_has_no_volume(tmp_path):
    df = binance.parse_klines(make_zip(tmp_path, HEADER + "\n" + ROW_2021 + "\n"), has_volume=False)
    assert list(df.columns) == ["open", "high", "low", "close"]


def test_parse_funding_vision(tmp_path):
    text = "calc_time,funding_interval_hours,last_funding_rate\n1609459200002,8,0.00022753\n1609488000006,8,-0.0001\n"
    df = binance.parse_funding_vision(make_zip(tmp_path, text))
    assert df.index.name == "funding_time"
    assert df.index[1] == pd.Timestamp("2021-01-01 08:00:00.006", tz="UTC")
    assert df["rate"].tolist() == [0.00022753, -0.0001]
    assert df["interval_hours"].tolist() == [8.0, 8.0]


URL = "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2024-06.zip"


def fake_server(files):
    calls = []

    def get(url):
        calls.append(url)
        return files.get(url)
    return get, calls


def test_download_raw_saves_and_never_redownloads(tmp_path, monkeypatch):
    data = b"zipbytes"
    get, calls = fake_server({URL: data, URL + ".CHECKSUM": f"{hashlib.sha256(data).hexdigest()}  f.zip".encode()})
    monkeypatch.setattr(binance, "_get", get)
    path = binance.download_raw(URL, tmp_path)
    assert path.read_bytes() == data
    assert path == tmp_path / "futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2024-06.zip"
    n = len(calls)
    path.write_bytes(b"do not touch")  # file exists -> no re-download, no overwrite
    assert binance.download_raw(URL, tmp_path) == path
    assert len(calls) == n and path.read_bytes() == b"do not touch"


def test_download_raw_bad_checksum_saves_nothing(tmp_path, monkeypatch):
    get, _ = fake_server({URL: b"zipbytes", URL + ".CHECKSUM": b"deadbeef  f.zip"})
    monkeypatch.setattr(binance, "_get", get)
    with pytest.raises(ValueError):
        binance.download_raw(URL, tmp_path)
    assert not any(tmp_path.rglob("*.zip*"))


def test_download_raw_missing_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(binance, "_get", fake_server({})[0])
    assert binance.download_raw(URL, tmp_path) is None


def test_fetch_funding_api_empty_mark_price_is_nan(tmp_path, monkeypatch):
    page = [{"symbol": "BTCUSDT", "fundingTime": 1609459200002, "fundingRate": "0.0002", "markPrice": ""},
            {"symbol": "BTCUSDT", "fundingTime": 1609488000006, "fundingRate": "0.0003", "markPrice": "29000.5"}]
    monkeypatch.setattr(binance, "_api_json", lambda path, params, raw_dir: page if params["startTime"] < 1609488000006 else [])
    df = binance.fetch_funding_api("BTCUSDT", "2021-01-01", "2021-01-02", tmp_path)
    assert len(df) == 2
    assert np.isnan(df["mark_price"].iloc[0]) and df["mark_price"].iloc[1] == 29000.5
