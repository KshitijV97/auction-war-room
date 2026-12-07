"""The evidence table is written out by hand in more than one place; keep the copies equal.

The table separates the frozen 2026 test from current verdicts and from what is
served for 2027 (pre-M5 gate P0-4). It appears in the README and in the learning
page source, and in a reworded form on the site's project page (gh-pages,
``project.html#what-has-been-tested``), which this test cannot see.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADER = "| Component | Frozen 2026 test (`m4-freeze`, scored once) |"
COPIES = ("README.md", "docs/learning-pathway.md")


def _table(path: str) -> list[str]:
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(HEADER)]
    assert len(starts) == 1, f"{path}: expected one evidence table, found {len(starts)}"
    rows = []
    for line in lines[starts[0] :]:
        if not line.startswith("|"):
            break
        rows.append(line)
    return rows


def test_the_evidence_table_copies_match():
    readme, pathway = (_table(p) for p in COPIES)
    assert readme == pathway, (
        "The evidence table differs between README.md and docs/learning-pathway.md. "
        "Make them match, regenerate learn.html, and update the same table on the "
        "site's project page (gh-pages project.html, #what-has-been-tested)."
    )
