"""Cross-check the committed valuation table against its sources manifest (R4, R17)."""

import csv
import gzip
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "valuation"
TABLE = DATA / "player_matches.csv.gz"
SOURCES = DATA / "sources.json"
EARLIEST = date(2020, 1, 1)
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def load_sources(path: Path = SOURCES) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def scan_table(path: Path = TABLE) -> tuple[set[str], date, int]:
    competitions: set[str] = set()
    earliest = None
    rows = 0
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows += 1
            competitions.add(row["competition"])
            day = date.fromisoformat(row["date"])
            earliest = day if earliest is None else min(earliest, day)
    return competitions, earliest, rows


def check(sources: dict | None = None, scan=None) -> dict[str, bool]:
    sources = load_sources() if sources is None else sources
    competitions, earliest, _ = scan_table() if scan is None else scan
    listed = sources.get("competitions", {})
    return {
        "every listed competition has table rows": set(listed) <= competitions,
        "the table has no unlisted competition": competitions <= set(listed),
        "no row is dated before 2020-01-01": earliest >= EARLIEST,
        "every source records a SHA-256": bool(listed)
        and all(SHA256.match(entry.get("sha256", "")) for entry in listed.values()),
    }


def main() -> int:
    ok = True
    for name, passed in check().items():
        print(("  ok   " if passed else "  FAIL ") + name)
        ok &= passed
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
