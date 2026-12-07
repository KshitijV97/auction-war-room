import copy
import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from auction.rules import RuleError, load_rules, load_rules_from_dict

RULES_DIR = Path(__file__).parent.parent / "rules"


def base_dict():
    return json.loads((RULES_DIR / "2026.json").read_text())


def test_load_2026_and_2027_purses():
    assert load_rules(2026).purse_lakh == 12500
    assert load_rules(2027).purse_lakh == 13000


def test_missing_source_names_field():
    d = base_dict()
    del d["overseas_cap"]["source"]
    with pytest.raises(RuleError, match="overseas_cap"):
        load_rules_from_dict(d)


def test_spec_entry_without_url_loads():
    d = base_dict()
    d["reserve_rule"]["source"] = "spec.md §4"
    d["reserve_rule"]["source_type"] = "spec"
    assert load_rules_from_dict(d).reserve_rule == "min_base_price_per_open_slot"


def test_unknown_source_type_rejected():
    d = base_dict()
    d["squad_max"]["source_type"] = "rumour"
    with pytest.raises(RuleError, match="squad_max"):
        load_rules_from_dict(d)


@pytest.mark.parametrize("bad_lower", [5, 110])
def test_tier_gap_or_overlap_fails(bad_lower):
    d = base_dict()
    d["increment_tiers"]["value"][1]["lower"] = bad_lower
    with pytest.raises(RuleError, match="increment_tiers"):
        load_rules_from_dict(d)


def test_unsupported_year():
    with pytest.raises(RuleError, match="2028"):
        load_rules(2028)


def test_every_shipped_value_has_source_type_and_reserve_is_spec():
    for year in (2026, 2027):
        rs = load_rules(year)
        assert set(rs.sources) >= {
            "purse_lakh",
            "squad_min",
            "squad_max",
            "overseas_cap",
            "min_base_price_lakh",
            "increment_tiers",
            "reserve_rule",
        }
        assert all(s.source and s.source_type for s in rs.sources.values())
        assert rs.sources["reserve_rule"].source_type == "spec"


def test_ruleset_is_immutable():
    rs = load_rules(2026)
    with pytest.raises(FrozenInstanceError):
        rs.purse_lakh = 1
    assert copy.deepcopy(rs) == rs


@pytest.mark.parametrize(
    "price,step", [(99, 5), (100, 10), (199, 10), (200, 20), (500, 20), (1000, 20)]
)
def test_shipped_ladder_steps(price, step):
    assert load_rules(2026).step_at(price) == step


def test_shipped_ladder_reaches_prices_across_five_crore():
    from auction.checks import reachable

    rs = load_rules(2026)
    assert reachable(200, 2520, rs) and reachable(30, 1420, rs)
    assert not reachable(200, 2525, rs)


def test_a_missing_rules_directory_is_named(tmp_path):
    missing = tmp_path / "no_rules"
    with pytest.raises(RuleError, match="rules directory not found"):
        load_rules(2027, rules_dir=missing)


def test_rules_load_from_an_override_directory(tmp_path):
    (tmp_path / "2027.json").write_text(
        (Path(__file__).resolve().parents[1] / "rules" / "2027.json").read_text()
    )
    assert load_rules(2027, rules_dir=tmp_path).year == 2027
