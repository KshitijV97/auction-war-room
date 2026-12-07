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


def _has_commit(raw: dict) -> bool:
    commit = raw.get("frozen_commit")
    return isinstance(commit, str) and bool(commit.strip())


def read_record(path: Path | None = None) -> dict | None:
    """The parsed record, or None when the file is absent or does not count.

    ``path`` defaults to the module's ``RECORD`` at call time, so tests can point
    it elsewhere.
    """
    path = RECORD if path is None else path
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict) or not _has_commit(raw):
        return None
    return raw


def is_recorded(path: Path | None = None) -> bool:
    return read_record(path) is not None


def validate_record(record: dict) -> None:
    """Raise unless the record carries every field the run writes."""
    missing = [f for f in REQUIRED_FIELDS if f not in record]
    if missing:
        raise RecordError(f"record is missing {', '.join(missing)}")
    if not _has_commit(record):
        raise RecordError("record has no frozen commit")


def write_atomic(text: str, path: Path) -> None:
    """Write by temp file and rename, so a crash leaves no half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_record(record: dict, path: Path | None = None) -> None:
    validate_record(record)
    write_atomic(
        json.dumps(record, indent=2, sort_keys=True) + "\n",
        RECORD if path is None else path,
    )


_ISSUE = object()


class ScoringPermission:
    """Lets the runner read 2026 realised points before the record exists.

    Only ``issue_permission`` can build one, and it refuses once a record
    exists.
    """

    def __init__(self, token: object):
        if token is not _ISSUE:
            raise TypeError("a ScoringPermission is issued by issue_permission")


def issue_permission(record_path: Path | None = None) -> ScoringPermission:
    record_path = RECORD if record_path is None else record_path
    if is_recorded(record_path):
        raise RecordError(
            f"2026 is already recorded at {record_path}; no scoring permission is issued"
        )
    return ScoringPermission(_ISSUE)
