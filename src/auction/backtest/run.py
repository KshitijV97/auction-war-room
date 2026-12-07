"""The one-shot 2026 run: preflight, score in memory, then write report and record.

Repository state, paths and the scorer are parameters, so tests drive the whole
flow on synthetic inputs without git or the real 2026 data.
"""

import hashlib
import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from . import record as record_module
from .record import RECORD, ROOT, is_recorded, issue_permission
from .report import render

FREEZE_TAG = "m4-freeze"
REPORT = ROOT / "reports" / "backtest-2026.md"
DECIMALS = 4
EXTRA_INPUTS = (
    "data/valuation/verdict.json",
    "data/valuation/player_matches.csv.gz",
    "data/valuation/people.csv",
    "data/valuation/id_overrides.csv",
    "data/valuation/auction_dates.json",
    "rules/fantasy_points.json",
)
INPUT_YEARS = (2023, 2024, 2025, 2026)


class PreflightError(RuntimeError):
    pass


@dataclass(frozen=True)
class RepoState:
    head: str
    clean: bool
    tag_commit: str | None


def git_state(tag: str, root: Path = ROOT) -> RepoState:
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=False
        )

    head = git("rev-parse", "HEAD").stdout.strip()
    status = git("status", "--porcelain", "--untracked-files=all").stdout.strip()
    tagged = git("rev-parse", "--verify", "-q", f"{tag}^{{commit}}")
    return RepoState(
        head, not status, tagged.stdout.strip() if tagged.returncode == 0 else None
    )


def preflight(
    record_path: Path,
    tag: str,
    repo_state: Callable[[str], RepoState],
) -> RepoState:
    """Refuse before any 2026 outcome is read."""
    if is_recorded(record_path):
        raise PreflightError(
            f"2026 is already recorded at {record_path}; the backtest runs once"
        )
    state = repo_state(tag)
    if not state.clean:
        raise PreflightError("the working tree has uncommitted changes")
    if state.tag_commit is None:
        raise PreflightError(f"freeze tag {tag} does not exist")
    if state.head != state.tag_commit:
        raise PreflightError(f"HEAD is not the commit of freeze tag {tag}")
    return state


def input_files(root: Path) -> list[Path]:
    files = [
        p
        for y in INPUT_YEARS
        for p in sorted((root / "data" / str(y)).rglob("*"))
        if p.is_file()
    ]
    files += [root / "rules" / f"{y}.json" for y in INPUT_YEARS]
    files += [root / rel for rel in EXTRA_INPUTS]
    return files


def hash_inputs(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in input_files(root)
    }


def _round(value):
    if isinstance(value, float):
        return round(value, DECIMALS)
    if isinstance(value, dict):
        return {k: _round(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round(v) for v in value]
    return value


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _real_scorer(verdict, permission, data_dir):
    from .score import score_all

    return score_all(verdict, permission, data_dir=data_dir)


def run(
    *,
    root: Path = ROOT,
    record_path: Path = RECORD,
    report_path: Path = REPORT,
    tag: str = FREEZE_TAG,
    repo_state: Callable[[str], RepoState] | None = None,
    scorer: Callable = _real_scorer,
    now: Callable[[], str] = _utc_now,
) -> tuple[Path, Path]:
    """Score 2026 once and write the report and record. Returns their paths."""
    state_of = repo_state or (lambda t: git_state(t, root))
    state = preflight(record_path, tag, state_of)
    permission = issue_permission(record_path)

    inputs = hash_inputs(root)
    verdict = json.loads(
        (root / "data" / "valuation" / "verdict.json").read_text(encoding="utf-8")
    )
    scored = scorer(verdict, permission, root / "data")

    headline = scored.pop("headline")
    record = _round(
        {
            "frozen_commit": state.head,
            "frozen_tag": tag,
            "run_at": now(),
            "inputs": inputs,
            "headline": headline,
            "metrics": scored,
        }
    )
    record_module.validate_record(record)
    text = render(record)

    report_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = report_path.with_name(report_path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(report_path)
    try:
        record_module.write_record(record, record_path)
    except BaseException:
        report_path.unlink(missing_ok=True)
        raise
    return report_path, record_path
