"""Download and parse Binance USDⓈ-M futures data: data.binance.vision (history files) + public API."""
import hashlib
import io
import json
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

VISION = "https://data.binance.vision/data/futures/um"
FAPI = "https://fapi.binance.com"
OHLC = ["open", "high", "low", "close"]


def _get(url):
    """Fetch bytes from a URL; return None on 404 (file does not exist)."""
    req = urllib.request.Request(url, headers={"User-Agent": "quant-research-downloader"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def _to_utc(values):
    """Epoch -> UTC Timestamp. Binance uses milliseconds; newer files may use microseconds (values > 1e14)."""
    v = np.asarray(values, dtype="int64")
    return pd.to_datetime(np.where(v > 10**14, v // 1000, v), unit="ms", utc=True)


def vision_url(kind, symbol, interval, period, freq="monthly"):
    """kind: 'klines' | 'markPriceKlines' | 'fundingRate'; period: '2024-06' (monthly) or '2024-06-01' (daily)."""
    if kind == "fundingRate":
        return f"{VISION}/{freq}/fundingRate/{symbol}/{symbol}-fundingRate-{period}.zip"
    return f"{VISION}/{freq}/{kind}/{symbol}/{interval}/{symbol}-{interval}-{period}.zip"


def download_raw(url, raw_dir):
    """Save the original file under raw_dir (mirroring the URL path). Never overwrites.

    Return the file path, or None if the file is not on the server.
    """
    dest = Path(raw_dir) / url.split("/data/", 1)[1]
    if dest.exists():
        return dest
    data = _get(url)
    if data is None:
        return None
    checksum = _get(url + ".CHECKSUM")
    if checksum is None:
        raise RuntimeError(f"Missing CHECKSUM file for {url}")
    if hashlib.sha256(data).hexdigest() != checksum.decode().split()[0]:
        raise ValueError(f"SHA256 checksum mismatch: {url} — file not saved")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")  # write then rename: never leave a partial file behind
    tmp.write_bytes(data)
    tmp.replace(dest)
    return dest


def _read_zip_csv(path, first_col):
    """Read the CSV inside a zip. Old Binance files have no header row, newer ones do."""
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0])
    has_header = raw.lstrip().startswith(first_col.encode())
    return pd.read_csv(io.BytesIO(raw), header=0 if has_header else None)


def _klines_frame(rows, has_volume):
    """rows: table whose first 6 columns are open_time, open, high, low, close, volume."""
    cols = OHLC + (["volume"] if has_volume else [])
    out = pd.DataFrame(rows.iloc[:, 1:1 + len(cols)].to_numpy(dtype="float64"), columns=cols)
    if has_volume and rows.shape[1] > 9:  # column 9 = taker buy base volume (order-flow research)
        out["taker_buy_volume"] = rows.iloc[:, 9].to_numpy(dtype="float64")
    out.index = pd.DatetimeIndex(_to_utc(rows.iloc[:, 0]), name="open_time")
    return out


def parse_klines(path, has_volume=True):
    """Kline zip file -> DataFrame indexed by open_time (UTC), float64. Mark price: has_volume=False."""
    return _klines_frame(_read_zip_csv(path, "open_time"), has_volume)


def parse_funding_vision(path):
    """Funding zip file (columns calc_time, funding_interval_hours, last_funding_rate) -> indexed by funding_time."""
    df = _read_zip_csv(path, "calc_time")
    out = pd.DataFrame({"rate": df.iloc[:, 2].astype("float64").to_numpy(),
                        "interval_hours": df.iloc[:, 1].astype("float64").to_numpy()})
    out.index = pd.DatetimeIndex(_to_utc(df.iloc[:, 0]), name="funding_time")
    return out


def _api_json(path, params, raw_dir, suffix=""):
    """Call the API and save the verbatim response under raw_dir before use. Reuse the file if the same params exist."""
    name = path.strip("/").replace("/", "_") + "".join(f"_{k}={v}" for k, v in params.items()) + suffix + ".json"
    dest = Path(raw_dir) / name
    if not dest.exists():
        data = _get(f"{FAPI}{path}?{urllib.parse.urlencode(params)}")
        if data is None:
            raise RuntimeError(f"API returned 404: {path}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return json.loads(dest.read_bytes())


def _ms(ts):
    return round(pd.Timestamp(ts).timestamp() * 1000)


def fetch_klines_api(symbol, interval, start, end, price_type, raw_dir):
    """Klines in [start, end) via the API. price_type: 'last' | 'mark'. Same format as parse_klines."""
    path = "/fapi/v1/klines" if price_type == "last" else "/fapi/v1/markPriceKlines"
    rows, t, end_ms = [], _ms(start), _ms(end) - 1
    while t <= end_ms:
        page = _api_json(path, {"symbol": symbol, "interval": interval, "startTime": t,
                                "endTime": end_ms, "limit": 1500}, raw_dir)
        if not page:
            break
        rows += page
        t = page[-1][0] + 1
    return _klines_frame(pd.DataFrame([r[:10] for r in rows] or None, columns=range(10)), price_type == "last")


def fetch_funding_api(symbol, start, end, raw_dir):
    """Funding history in [start, end) via the API -> indexed by funding_time, columns rate, mark_price.

    The API leaves markPrice empty on old rows -> keep NaN, never fill.
    """
    rows, t, end_ms = [], _ms(start), _ms(end) - 1
    while t <= end_ms:
        page = _api_json("/fapi/v1/fundingRate", {"symbol": symbol, "startTime": t,
                                                  "endTime": end_ms, "limit": 1000}, raw_dir)
        if not page:
            break
        rows += page
        t = page[-1]["fundingTime"] + 1
    df = pd.DataFrame(rows, columns=["fundingTime", "fundingRate", "markPrice"])
    out = pd.DataFrame({"rate": df["fundingRate"].astype("float64").to_numpy(),
                        "mark_price": df["markPrice"].replace("", np.nan).astype("float64").to_numpy()})
    out.index = pd.DatetimeIndex(_to_utc(df["fundingTime"]), name="funding_time")
    return out


def fetch_funding_info(raw_dir, snapshot_date):
    """Current fundingInfo snapshot (no history). Only lists symbols whose interval differs from the default."""
    rows = _api_json("/fapi/v1/fundingInfo", {}, raw_dir, suffix=f"_{snapshot_date}")
    return pd.DataFrame(rows).set_index("symbol")[["fundingIntervalHours"]].rename(
        columns={"fundingIntervalHours": "interval_hours"})
