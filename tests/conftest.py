import pytest

from auction.rules import load_rules_from_dict


def _entry(v):
    return {"value": v, "source": "test fixture", "source_type": "assumption"}


@pytest.fixture
def rules():
    """Fixture rule set with a fixed ladder, independent of the shipped files."""
    return load_rules_from_dict({
        "year": 2026,
        "purse_lakh": _entry(12500),
        "squad_min": _entry(18),
        "squad_max": _entry(25),
        "overseas_cap": _entry(8),
        "min_base_price_lakh": _entry(30),
        "increment_tiers": _entry([
            {"lower": 0, "upper": 100, "step": 5},
            {"lower": 100, "upper": 200, "step": 10},
            {"lower": 200, "upper": 500, "step": 20},
            {"lower": 500, "upper": None, "step": 25},
        ]),
        "reserve_rule": _entry("min_base_price_per_open_slot"),
    })
