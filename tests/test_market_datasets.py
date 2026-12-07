import csv
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from auction.replay_input import load_auction
from auction.rules import RuleError, load_rules, load_rules_from_dict

ROOT = Path(__file__).parent.parent
YEARS = (2023, 2024, 2025)

_spec = importlib.util.spec_from_file_location(
    "check_market_datasets", ROOT / "scripts" / "check_market_datasets.py"
)
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


@pytest.mark.parametrize("year", YEARS)
def test_dataset_loads_with_no_data_problems(year):
    auction = load_auction(ROOT / "data" / str(year))
    assert not any(s.problems for s in auction.sales)
    assert len(auction.teams) == 10


@pytest.mark.parametrize("year", YEARS)
def test_all_checks_pass_for_committed_year(year):
    results = checker.check_year(ROOT / "data" / str(year))
    assert all(results.values()), [k for k, v in results.items() if not v]


def test_auction_types():
    types = {
        y: json.loads((ROOT / "data" / str(y) / "meta.json").read_text())[
            "auction_type"
        ]
        for y in YEARS
    }
    assert types == {2023: "mini", 2024: "mini", 2025: "mega"}


def _copy(tmp_path, year=2024):
    dest = tmp_path / str(year)
    shutil.copytree(ROOT / "data" / str(year), dest)
    return dest


def _set_meta(directory, **fields):
    path = directory / "meta.json"
    meta = json.loads(path.read_text())
    meta.update(fields)
    path.write_text(json.dumps(meta))


def test_year_without_floor_list_loads_and_skips_floor_check(tmp_path):
    d = _copy(tmp_path)
    _set_meta(d, floor_available=False)
    results = checker.check_year(d)
    assert "every sold player is on the floor list" not in results
    assert all(results.values())


def test_sold_player_missing_from_floor_list_fails(tmp_path):
    d = _copy(tmp_path)
    _set_meta(d, floor_available=True)
    sales = list(csv.DictReader((d / "sales.csv").read_text().splitlines()))
    unsold = [r for r in sales if r["status"] == "UNSOLD"][:50]
    with open(d / "floor.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["player_id"])
        w.writeheader()
        w.writerows({"player_id": r["player_id"]} for r in unsold)
    results = checker.check_year(d)
    assert results["every sold player is on the floor list"] is False


def test_purse_mismatch_fails(tmp_path):
    d = _copy(tmp_path)
    rows = list(csv.DictReader((d / "teams.csv").read_text().splitlines()))
    rows[0]["published_final_purse"] = str(int(rows[0]["published_final_purse"]) + 5)
    with open(d / "teams.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    results = checker.check_year(d)
    assert results["starting purse minus spend equals published final purse"] is False


@pytest.mark.parametrize("year", YEARS)
def test_rule_files_load_with_a_source_per_value(year):
    rules = load_rules(year)
    assert all(s.source for s in rules.sources.values())


def test_rule_value_without_source_is_refused():
    d = json.loads((ROOT / "rules" / "2024.json").read_text())
    del d["purse_lakh"]["source"]
    with pytest.raises(RuleError, match="purse_lakh"):
        load_rules_from_dict(d)
