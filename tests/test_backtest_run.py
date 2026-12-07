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


def test_a_failed_record_write_removes_the_report_too(setup, monkeypatch):
    from auction.backtest import run as run_module

    def boom(record, path=None):
        raise OSError("disk full")

    monkeypatch.setattr(run_module.record_module, "write_record", boom)
    with pytest.raises(OSError):
        run(repo_state=at_tag(), scorer=fake_scorer, **setup)
    assert not setup["report_path"].exists()
    assert not setup["record_path"].exists()


def test_the_cli_prints_only_the_two_paths(monkeypatch, capsys, tmp_path):
    from pathlib import Path

    from auction import __main__ as cli
    from auction.backtest import run as run_module

    paths = (Path("a/report.md"), Path("b/2026.json"))
    monkeypatch.setattr(run_module, "run", lambda: paths)
    assert cli.main(["backtest"]) == 0
    assert capsys.readouterr().out.split() == ["a/report.md", "b/2026.json"]


def test_the_cli_refusal_exits_non_zero_with_nothing_on_stdout(monkeypatch, capsys):
    from auction import __main__ as cli
    from auction.backtest import run as run_module

    def refuse():
        raise PreflightError("the working tree has uncommitted changes")

    monkeypatch.setattr(run_module, "run", refuse)
    assert cli.main(["backtest"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "backtest refused" in captured.err


def test_git_state_reads_a_real_repo(tmp_path):
    import subprocess

    from auction.backtest.run import git_state

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    git("init", "-q")
    (tmp_path / "f.txt").write_text("1")
    git("add", ".")
    git("commit", "-q", "-m", "one")
    assert git_state("m4-freeze", tmp_path).tag_commit is None
    git("tag", "-a", "m4-freeze", "-m", "freeze")
    state = git_state("m4-freeze", tmp_path)
    assert state.clean and state.head == state.tag_commit
    (tmp_path / "f.txt").write_text("2")
    assert not git_state("m4-freeze", tmp_path).clean
    git("checkout", "-q", "--", "f.txt")
    (tmp_path / "new.txt").write_text("x")
    assert not git_state("m4-freeze", tmp_path).clean  # untracked counts as dirty
    (tmp_path / "new.txt").unlink()
    (tmp_path / "f.txt").write_text("3")
    git("commit", "-q", "-am", "two")
    state = git_state("m4-freeze", tmp_path)
    assert state.head != state.tag_commit
