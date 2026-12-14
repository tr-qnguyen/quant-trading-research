"""H1-R data readiness: fetch BTCUSDT USD-M history before 2021 (plus overlap months for cross-checks).

Sources (both free, no authentication):
- data.binance.vision monthly files 2020-01 -> 2021-02 (klines 1d/15m, markPriceKlines 1d/15m, fundingRate),
  each checked against the official .CHECKSUM (SHA256) by lab.data.binance.download_raw (never overwrites).
- fapi.binance.com REST: klines / markPriceKlines 1d and 15m, fundingRate, 2019-09-01 -> 2021-03-01 (the months
  before the first archive file and an overlap with the archive), plus exchangeInfo for the contract identity.
Raw files go to data/raw/h1r_pre2021/ (new folder; existing raw data untouched). Every file is listed in
manifest.jsonl with URL, UTC download time, size and SHA256. Normalised data is NOT written here.
Run: python -m research.h1r.fetch
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from lab.data import binance as bn

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "h1r_pre2021"
MONTHS = [f"{y}-{m:02d}" for y in (2020, 2021) for m in range(1, 13) if (y, m) <= (2021, 2)]
API_START, API_END = "2019-09-01", "2021-03-01"


def record(path, url, manifest):
    data = Path(path).read_bytes()
    manifest.append({"path": str(Path(path).relative_to(ROOT)), "url": url, "bytes": len(data),
                     "sha256": hashlib.sha256(data).hexdigest(), "utc": datetime.now(timezone.utc).isoformat()})


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    manifest, missing = [], []
    vision_raw = RAW / "vision"
    for kind, intervals in (("klines", ("1d", "15m")), ("markPriceKlines", ("1d", "15m")), ("fundingRate", (None,))):
        for iv in intervals:
            for m in MONTHS:
                url = bn.vision_url(kind, "BTCUSDT", iv, m)
                p = bn.download_raw(url, vision_raw)          # SHA256 vs official CHECKSUM, else raises
                if p is None:
                    missing.append(url)
                else:
                    record(p, url, manifest)
    api_raw = RAW / "api"
    before = set(api_raw.glob("*.json")) if api_raw.exists() else set()
    for iv in ("1d", "15m"):
        for pt in ("last", "mark"):
            bn.fetch_klines_api("BTCUSDT", iv, API_START, API_END, pt, api_raw)
    bn.fetch_funding_api("BTCUSDT", API_START, API_END, api_raw)
    bn._api_json("/fapi/v1/exchangeInfo", {}, api_raw, suffix=f"_{datetime.now(timezone.utc):%Y-%m-%d}")
    for p in sorted(set(api_raw.glob("*.json")) - before):
        record(p, "https://fapi.binance.com (endpoint and query parameters encoded in the file name)", manifest)
    with (RAW / "manifest.jsonl").open("a", encoding="utf-8") as f:
        for row in manifest:
            f.write(json.dumps(row) + "\n")
        f.write(json.dumps({"run_utc": datetime.now(timezone.utc).isoformat(), "missing_on_server": missing}) + "\n")
    print(len(manifest), "files recorded;", len(missing), "missing:", missing)


def save_checksums():
    """Keep the official .CHECKSUM next to each archive zip (new files only), so the SHA256 check can be repeated
    offline. Run: python -m research.h1r.fetch --checksums"""
    manifest, bad = [], []
    for z in sorted((RAW / "vision").rglob("*.zip")):
        dest = z.with_name(z.name + ".CHECKSUM")
        url = "https://data.binance.vision/data/" + z.relative_to(RAW / "vision").as_posix() + ".CHECKSUM"
        if not dest.exists():
            body = bn._get(url)
            if body is None:
                bad.append(f"no CHECKSUM: {url}")
                continue
            dest.write_bytes(body)
            record(dest, url, manifest)
        if dest.read_text().split()[0] != hashlib.sha256(z.read_bytes()).hexdigest():
            bad.append(f"mismatch: {z.name}")
    with (RAW / "manifest.jsonl").open("a", encoding="utf-8") as f:
        for row in manifest:
            f.write(json.dumps(row) + "\n")
        f.write(json.dumps({"run_utc": datetime.now(timezone.utc).isoformat(), "checksum_problems": bad}) + "\n")
    print(len(manifest), "CHECKSUM files saved;", "problems:", bad)


if __name__ == "__main__":
    import sys
    save_checksums() if "--checksums" in sys.argv else main()
