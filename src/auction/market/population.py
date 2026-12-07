"""Which population a year's P(sold) is conditional on, and the shortlist gate.

A year's ``meta.json`` states its pool scope:

- ``shortlist_scope: "reconciled"`` with ``pool_is_shortlist: true``: the
  pool was checked player by player against a dated official shortlist. The
  reconciliation lives in ``shortlist_reconciliation.csv`` and its source file
  is pinned by SHA-256 in ``shortlist_source`` (its path is relative to the
  data directory). P(sold) is then P(sold | shortlisted), scored on matched
  rows only; ``excluded`` pairs (identity contested) and unmatched rows are
  not scored.
- ``shortlist_scope: "unknown"`` with ``pool_is_shortlist: false``: nobody has
  checked that the feed pool is the shortlist. P(sold) is conditional on the
  official sold-plus-unsold feed pool and no shortlist probability is given.
- no ``shortlist_scope``: the year has no pool P(sold) target (test fixtures).

A floor list, where a year has one, takes precedence over either.
"""

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

RECONCILIATION_FILE = "shortlist_reconciliation.csv"
RECONCILIATION_COLUMNS = ("player_id", "list_sr", "shortlist_name", "status", "note")
STATUSES = ("matched", "missing_from_feed", "extra_in_feed", "excluded", "ambiguous")
FEED_STATUSES = ("matched", "extra_in_feed", "excluded")  # rows naming a feed player
SCOPES = ("reconciled", "unknown")

LABELS = {
    "floor": "P(sold | brought to the floor)",
    "shortlist": "P(sold | shortlisted)",
    "feed_pool": "P(sold | feed pool)",
}
DESCRIPTIONS = {
    "floor": "Scored on players brought to the floor.",
    "shortlist": (
        "Scored on feed players matched one by one to the dated official shortlist "
        "(see each year's shortlist_reconciliation.csv). A shortlisted player who "
        "never comes up counts as unsold."
    ),
    "feed_pool": (
        "Scored on the official feed pool: every sold player plus the feed's unsold "
        "list. That pool has not been reconciled player by player with a published "
        "shortlist, so this is not P(sold | shortlisted)."
    ),
}


def label(scope: str | None, table: bool = False) -> str:
    """The conditional label; ``table`` escapes the bar for a Markdown table cell."""
    text = LABELS.get(scope, "none")
    return text.replace("|", "\\|") if table else text


@dataclass(frozen=True)
class Reconciliation:
    counts: dict[str, int]
    matched_ids: frozenset[str]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_meta(directory: Path) -> dict:
    return json.loads((directory / "meta.json").read_text(encoding="utf-8"))


def problems(directory: Path, pool_ids: list[str]) -> list[str]:
    """Why this year's pool scope is not trustworthy; empty when it is.

    ``pool_ids`` are the player ids in the committed sales.csv.
    """
    meta = read_meta(directory)
    marked = meta.get("pool_is_shortlist", False)
    scope = meta.get("shortlist_scope")
    if scope is None:
        return ["pool_is_shortlist is true without a shortlist_scope"] if marked else []
    if scope not in SCOPES:
        return [f"shortlist_scope {scope!r} is not one of {SCOPES}"]
    if scope == "unknown":
        return (
            ["pool_is_shortlist is true but shortlist_scope is unknown"]
            if marked
            else []
        )
    out = (
        []
        if marked
        else ["shortlist_scope is reconciled but pool_is_shortlist is false"]
    )
    out += _source_problems(directory, meta.get("shortlist_source"))
    path = directory / RECONCILIATION_FILE
    if not path.is_file():
        return out + [f"{RECONCILIATION_FILE} is missing"]
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != RECONCILIATION_COLUMNS:
            return out + [
                f"{RECONCILIATION_FILE} columns must be {RECONCILIATION_COLUMNS}"
            ]
        rows = list(reader)
    bad = sorted({r["status"] for r in rows} - set(STATUSES))
    if bad:
        out.append(f"unknown reconciliation statuses: {bad}")
    ambiguous = [r for r in rows if r["status"] == "ambiguous"]
    if ambiguous:
        out.append(f"{len(ambiguous)} ambiguous rows are unresolved")
    feed_rows = [r for r in rows if r["status"] in FEED_STATUSES]
    listed = [r["player_id"] for r in feed_rows]
    if sorted(listed) != sorted(pool_ids):
        missing = sorted(set(pool_ids) - set(listed))
        extra = sorted(set(listed) - set(pool_ids))
        dup = len(listed) - len(set(listed))
        out.append(
            "feed rows in the reconciliation do not equal sales.csv "
            f"(unlisted {missing[:5]}, unknown {extra[:5]}, duplicates {dup})"
        )
    if any(r["player_id"] for r in rows if r["status"] == "missing_from_feed"):
        out.append("missing_from_feed rows must leave player_id blank")
    return out


def _source_problems(directory: Path, source) -> list[str]:
    if not isinstance(source, dict):
        return ["shortlist_source is missing"]
    out = [
        f"shortlist_source.{k} is missing"
        for k in ("url", "retrieved", "path", "sha256")
        if not source.get(k)
    ]
    if out:
        return out
    path = directory.parent / source["path"]  # relative to the data directory
    if not path.is_file():
        return [f"shortlist source file {source['path']} is missing"]
    if _sha256(path) != source["sha256"]:
        return [f"shortlist source file {source['path']} does not match its sha256"]
    return []


def load(
    directory: Path, pool_ids: list[str]
) -> tuple[str | None, Reconciliation | None]:
    """The pool scope (shortlist, feed_pool or None) and, when reconciled, its rows.

    Fails rather than falling back when a year claims a shortlist it cannot back.
    """
    found = problems(directory, pool_ids)
    if found:
        raise ValueError(f"{directory}: " + "; ".join(found))
    scope = read_meta(directory).get("shortlist_scope")
    if scope is None:
        return None, None
    if scope == "unknown":
        return "feed_pool", None
    with open(directory / RECONCILIATION_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    counts = {s: sum(r["status"] == s for r in rows) for s in STATUSES}
    matched = frozenset(r["player_id"] for r in rows if r["status"] == "matched")
    return "shortlist", Reconciliation(counts, matched)


def carry_reconciliation(meta: dict, previous: dict) -> dict:
    """Keep a reconciled year's shortlist fields when a builder rewrites meta.json."""
    if previous.get("shortlist_scope") != "reconciled":
        return meta
    meta = dict(meta)
    for key in ("pool_is_shortlist", "shortlist_scope", "shortlist_source"):
        meta[key] = previous[key]
    meta["gaps"] = [g for g in meta["gaps"] if "shortlist" not in g.lower()]
    meta["gaps"] += [
        g for g in previous.get("gaps", []) if "reconciled player by player" in g
    ]
    return meta
