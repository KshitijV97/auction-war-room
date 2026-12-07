"""The 2026 record: the single fact that moves the 2026 guards.

Both guard modules ask ``is_recorded``. A record counts only when it parses and
names the commit the run was frozen at, so a stray or partial file never opens
the guards.
"""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RECORD = ROOT / "data" / "backtest" / "2026.json"

REQUIRED_FIELDS = (
    "frozen_commit",
    "frozen_tag",
    "run_at",
    "inputs",
    "headline",
    "metrics",
)


class RecordError(ValueError):
    pass


def read_record(path: Path = RECORD) -> dict | None:
    """The parsed record, or None when the file is absent or does not count."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    commit = raw.get("frozen_commit")
    if not isinstance(commit, str) or not commit.strip():
        return None
    return raw


def is_recorded(path: Path = RECORD) -> bool:
    return read_record(path) is not None


def validate_record(record: dict) -> None:
    """Raise unless the record carries every field the run writes."""
    missing = [f for f in REQUIRED_FIELDS if f not in record]
    if missing:
        raise RecordError(f"record is missing {', '.join(missing)}")
    if not isinstance(record["frozen_commit"], str) or not record["frozen_commit"]:
        raise RecordError("record has no frozen commit")


def write_record(record: dict, path: Path = RECORD) -> None:
    """Write by temp file and rename, so a crash leaves no half record."""
    validate_record(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(tmp, path)


_ISSUE = object()


class ScoringPermission:
    """Lets the runner read 2026 realised points before the record exists.

    Only ``issue_permission`` can build one, and it refuses once a record
    exists.
    """

    def __init__(self, token: object):
        if token is not _ISSUE:
            raise TypeError("a ScoringPermission is issued by issue_permission")


def issue_permission(record_path: Path = RECORD) -> ScoringPermission:
    if is_recorded(record_path):
        raise RecordError(
            f"2026 is already recorded at {record_path}; no scoring permission is issued"
        )
    return ScoringPermission(_ISSUE)
