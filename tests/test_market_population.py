"""The shortlist gate: a year may claim P(sold | shortlisted) only with a reconciliation."""

import csv
import hashlib
import json
from pathlib import Path

import pytest
from market_helpers import copy_year

from auction.market import population
from auction.market.features import load_market_year
from auction.replay_input import load_auction

ROOT = Path(__file__).parent.parent
YEARS = (2023, 2024, 2025, 2026)


def _copy(tmp_path, year=2024):
    dest = tmp_path / str(year)
    copy_year(year, tmp_path)
    return dest


def _meta(directory, **fields):
    path = directory / "meta.json"
    meta = json.loads(path.read_text())
    meta.update(fields)
    path.write_text(json.dumps(meta))


def _ids(directory):
    return [s.player_id for s in load_auction(directory).sales]


def _reconcile(directory, rows, source=b"official shortlist"):
    (directory.parent / "shortlist.pdf").write_bytes(source)
    _meta(
        directory,
        pool_is_shortlist=True,
        shortlist_scope="reconciled",
        shortlist_source={
            "url": "https://example.test/shortlist.pdf",
            "retrieved": "2026-12-07",
            "path": "shortlist.pdf",
            "sha256": hashlib.sha256(source).hexdigest(),
        },
    )
    with open(directory / population.RECONCILIATION_FILE, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(population.RECONCILIATION_COLUMNS)
        w.writerows(rows)


@pytest.mark.parametrize("year", YEARS)
def test_every_committed_year_has_an_explicit_scope_and_no_problems(year):
    directory = ROOT / "data" / str(year)
    assert population.read_meta(directory)["shortlist_scope"] in population.SCOPES
    assert population.problems(directory, _ids(directory)) == []


@pytest.mark.parametrize("year", YEARS)
def test_committed_years_are_reconciled_shortlists(year):
    assert (
        population.read_meta(ROOT / "data" / str(year))["shortlist_scope"]
        == "reconciled"
    )
    assert load_market_year(year).p_sold_scope == "shortlist"


def test_an_unknown_scope_conditions_on_the_feed_pool(tmp_path):
    d = _copy(tmp_path)
    _meta(d, pool_is_shortlist=False, shortlist_scope="unknown")
    year = load_market_year(2024, tmp_path)
    assert year.p_sold_scope == "feed_pool"
    assert len(year.p_sold_rows()) == len(year.examples)


def test_claiming_a_shortlist_without_a_reconciliation_fails(tmp_path):
    d = _copy(tmp_path)
    _meta(d, pool_is_shortlist=True, shortlist_scope="unknown")
    assert population.problems(d, _ids(d))
    with pytest.raises(ValueError, match="shortlist_scope is unknown"):
        load_market_year(2024, tmp_path)


def test_claiming_a_shortlist_without_a_scope_fails(tmp_path):
    d = _copy(tmp_path)
    meta = json.loads((d / "meta.json").read_text())
    meta.pop("shortlist_scope")
    meta["pool_is_shortlist"] = True
    (d / "meta.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="without a shortlist_scope"):
        load_market_year(2024, tmp_path)


def test_a_reconciled_year_scores_matched_rows_only(tmp_path):
    d = _copy(tmp_path)
    ids = _ids(d)
    rows = [(i, n, f"name {i}", "matched", "") for n, i in enumerate(ids[:-3])]
    rows += [(i, "", "", "extra_in_feed", "not on the shortlist") for i in ids[-3:-1]]
    rows += [(ids[-1], "900", "Same Name", "excluded", "identity contested")]
    rows += [("", "901", "Withdrawn Player", "missing_from_feed", "withdrew")]
    _reconcile(d, rows)
    assert population.problems(d, ids) == []
    year = load_market_year(2024, tmp_path)
    assert year.p_sold_scope == "shortlist"
    assert len(year.p_sold_rows()) == len(ids) - 3
    _, rec = population.load(d, ids)
    assert rec.counts == {
        "matched": len(ids) - 3,
        "missing_from_feed": 1,
        "extra_in_feed": 2,
        "excluded": 1,
        "ambiguous": 0,
    }


def test_ambiguous_unlisted_or_tampered_reconciliations_fail(tmp_path):
    d = _copy(tmp_path)
    ids = _ids(d)
    rows = [(i, "", f"name {i}", "matched", "") for i in ids]
    rows[0] = ("", "1", "two candidates", "ambiguous", "")
    _reconcile(d, rows)
    assert any("ambiguous" in p for p in population.problems(d, ids))

    _reconcile(d, [(i, "", f"name {i}", "matched", "") for i in ids[1:]])
    assert any("do not equal sales.csv" in p for p in population.problems(d, ids))

    _reconcile(d, [(i, "", f"name {i}", "matched", "") for i in ids])
    (tmp_path / "shortlist.pdf").write_bytes(b"edited later")
    assert any("sha256" in p for p in population.problems(d, ids))
