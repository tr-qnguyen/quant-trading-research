"""Preregistered files must not change after registration (research/journal/prereg_registry.csv is append-only:
a new version is a new file with its own row, never an edit of a registered one)."""
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "research" / "journal" / "prereg_registry.csv"


def test_every_registered_file_still_has_its_registered_hash():
    rows = list(csv.DictReader(REGISTRY.open(encoding="utf-8")))
    assert rows
    for r in rows:
        got = hashlib.sha256((ROOT / r["file"]).read_bytes()).hexdigest()
        assert got == r["sha256"], f"{r['file']} changed after registration on {r['utc']}: declare a new version instead"
