import json

import pytest
from backtest_helpers import at_tag, make_root, scored

from auction.backtest.record import read_record
from auction.backtest.run import PreflightError, RepoState, hash_inputs, run


@pytest.fixture
def setup(tmp_path):
    root = make_root(tmp_path / "repo")
    return {
        "root": root,
        "record_path": tmp_path / "out" / "2026.json",
        "report_path": tmp_path / "out" / "backtest-2026.md",
        "now": lambda: "2026-12-07T00:00:00Z",
    }


def fake_scorer(verdict, permission, data_dir):
    return scored()


def test_a_run_writes_both_files_and_the_record_names_the_commit_and_tag(setup):
    report, record = run(repo_state=at_tag("abc123"), scorer=fake_scorer, **setup)
    assert report.read_text().startswith("# 2026 backtest")
    data = read_record(record)
    assert data["frozen_commit"] == "abc123"
    assert data["frozen_tag"] == "m4-freeze"
    assert data["run_at"] == "2026-12-07T00:00:00Z"
    assert data["metrics"]["price"]["rows"] == 7
    assert data["headline"]["season_points"] == "baseline"
    assert not list(record.parent.glob("*.tmp"))


def test_a_second_run_refuses_and_leaves_the_record_untouched(setup):
    _, record = run(repo_state=at_tag(), scorer=fake_scorer, **setup)
    before = record.read_bytes()
    calls = []

    def spy(verdict, permission, data_dir):
        calls.append(1)
        return scored()

    with pytest.raises(PreflightError, match="already recorded"):
        run(repo_state=at_tag(), scorer=spy, **setup)
    assert record.read_bytes() == before
    assert calls == []


@pytest.mark.parametrize(
    "state, message",
    [
        (RepoState("abc", False, "abc"), "uncommitted"),
        (RepoState("abc", True, "def"), "HEAD is not"),
        (RepoState("abc", True, None), "does not exist"),
    ],
)
def test_a_dirty_tree_or_wrong_head_refuses_before_any_2026_read(setup, state, message):
    calls = []

    def spy(verdict, permission, data_dir):
        calls.append(1)
        return scored()

    with pytest.raises(PreflightError, match=message):
        run(repo_state=lambda tag: state, scorer=spy, **setup)
    assert calls == []
    assert not setup["record_path"].exists()
    assert not setup["report_path"].exists()


def test_a_failure_after_scoring_starts_leaves_no_record_and_no_report(setup):
    def boom(verdict, permission, data_dir):
        raise RuntimeError("scoring failed midway")

    with pytest.raises(RuntimeError, match="midway"):
        run(repo_state=at_tag(), scorer=boom, **setup)
    assert not setup["record_path"].exists()
    assert not setup["report_path"].exists()


def test_the_scorer_gets_a_permission_only_the_runner_issues(setup):
    seen = {}

    def spy(verdict, permission, data_dir):
        seen["permission"] = permission
        seen["data_dir"] = data_dir
        seen["verdict"] = verdict
        return scored()

    run(repo_state=at_tag(), scorer=spy, **setup)
    assert type(seen["permission"]).__name__ == "ScoringPermission"
    assert seen["data_dir"] == setup["root"] / "data"
    assert seen["verdict"]["verdict"] == "not usable"


def test_input_hashes_change_when_one_input_file_changes(setup):
    before = hash_inputs(setup["root"])
    (setup["root"] / "data" / "2024" / "sales.csv").write_text("changed")
    after = hash_inputs(setup["root"])
    changed = {k for k in before if before[k] != after[k]}
    assert changed == {"data/2024/sales.csv"}


def test_the_record_hashes_every_named_input(setup):
    _, record = run(repo_state=at_tag(), scorer=fake_scorer, **setup)
    inputs = json.loads(record.read_text())["inputs"]
    for expected in (
        "data/2026/sales.csv",
        "rules/2026.json",
        "rules/fantasy_points.json",
        "data/valuation/verdict.json",
        "data/valuation/auction_dates.json",
    ):
        assert expected in inputs


def test_standard_output_carries_no_metric_values(setup, capsys):
    run(repo_state=at_tag(), scorer=fake_scorer, **setup)
    assert capsys.readouterr().out == ""
