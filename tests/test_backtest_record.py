import json

import pytest

from auction.backtest.record import (
    RECORD,
    RecordError,
    ScoringPermission,
    is_recorded,
    issue_permission,
    read_record,
    validate_record,
    write_record,
)

FULL = {
    "frozen_commit": "abc123",
    "frozen_tag": "m4-freeze",
    "run_at": "2026-12-07T00:00:00Z",
    "inputs": {},
    "headline": {},
    "metrics": {},
}


def test_a_missing_file_is_not_recorded(tmp_path):
    assert not is_recorded(tmp_path / "2026.json")


@pytest.mark.parametrize(
    "text",
    ["", "not json", "[]", "{}", '{"frozen_commit": ""}', '{"frozen_commit": 3}'],
)
def test_a_file_without_a_frozen_commit_does_not_count(tmp_path, text):
    path = tmp_path / "2026.json"
    path.write_text(text)
    assert read_record(path) is None
    assert not is_recorded(path)


def test_a_file_with_a_frozen_commit_counts(tmp_path):
    path = tmp_path / "2026.json"
    path.write_text(json.dumps({"frozen_commit": "abc"}))
    assert is_recorded(path)


def test_write_then_read_round_trips_and_leaves_no_temp_file(tmp_path):
    path = tmp_path / "nested" / "2026.json"
    write_record(FULL, path)
    assert read_record(path) == FULL
    assert [p.name for p in path.parent.iterdir()] == ["2026.json"]


def test_write_refuses_a_record_missing_fields(tmp_path):
    path = tmp_path / "2026.json"
    with pytest.raises(RecordError, match="metrics"):
        write_record({k: v for k, v in FULL.items() if k != "metrics"}, path)
    assert not path.exists()


def test_validate_accepts_a_full_record():
    validate_record(FULL)


def test_a_permission_is_issued_when_nothing_is_recorded(tmp_path):
    assert isinstance(issue_permission(tmp_path / "2026.json"), ScoringPermission)


def test_no_permission_is_issued_once_recorded(tmp_path):
    path = tmp_path / "2026.json"
    write_record(FULL, path)
    with pytest.raises(RecordError, match="already recorded"):
        issue_permission(path)


def test_a_permission_cannot_be_built_directly():
    with pytest.raises(TypeError):
        ScoringPermission(object())


def test_the_committed_record_validates_when_present():
    if not RECORD.exists():
        pytest.skip("no 2026 record committed yet")
    validate_record(json.loads(RECORD.read_text(encoding="utf-8")))
    assert is_recorded(RECORD)


def test_a_failed_rename_leaves_no_final_file_and_no_temp_file(tmp_path, monkeypatch):
    from auction.backtest import record

    path = tmp_path / "2026.json"

    def boom(*args):
        raise OSError("disk full")

    monkeypatch.setattr(record.os, "replace", boom)
    with pytest.raises(OSError):
        write_record(FULL, path)
    assert list(tmp_path.iterdir()) == []
