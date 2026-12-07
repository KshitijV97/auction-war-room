"""U4: auction cutoffs, the 2026 guard, strength factors and season targets."""

from datetime import date

import pytest
from valuation_helpers import row, spell

from auction.valuation.history import (
    history,
    season_targets,
    strength_factors,
)
from auction.valuation.holdout import HoldoutError, auction_date


def test_history_stops_strictly_before_the_auction_date():
    rows = [
        row("p1", "sma", day="2023-12-18"),
        row("p2", "sma", day="2024-01-10"),
        row("p3", "ipl", day="2023-12-19"),
    ]
    kept = history(rows, 2024)
    assert [r.cricsheet_id for r in kept] == ["p1"]


def test_auction_dates_are_recorded():
    assert auction_date(2023) == date(2022, 12, 23)
    assert auction_date(2024) == date(2023, 12, 19)
    assert auction_date(2025) == date(2024, 11, 24)  # the mega auction's first day
    assert auction_date(2026) == date(2025, 12, 16)
    assert auction_date(2027) == date(2026, 12, 16)


def test_scored_set_includes_benched_buyers_and_excludes_unsold():
    rows = [
        row("app", day="2024-04-01", points=30, season="2024"),
        row("app", day="2024-04-02", points=20, season="2024"),
    ]
    links = {"b_app": "app", "b_bench": "bench", "b_unlinked": None}
    sold = {"b_app", "b_bench", "b_unlinked"}
    targets = season_targets(rows, 2024, links, sold)
    assert targets.points == {"app": 50, "bench": 0}
    assert targets.excluded == 1
    assert "unsold" not in targets.points


def test_2026_targets_raise_the_holdout_error():
    with pytest.raises(HoldoutError, match="R6"):
        season_targets([row("p1")], 2026, {}, set())


def _factor_rows():
    rows = []
    for i in range(20):
        pid = f"a{i}"
        rows += spell(pid, "ipl", 5, "2022-05-01", 10, prefix="a")
        rows += spell(pid, "sma", 5, "2022-06-01", 20, prefix="a")
    for i in range(10):
        pid = f"b{i}"
        rows += spell(pid, "ipl", 5, "2022-05-01", 10, prefix="b")
        rows += spell(pid, "bbl", 5, "2022-07-01", 40, prefix="b")
    return rows


def test_strength_factor_is_the_median_overlap_ratio():
    cutoff = auction_date(2024)
    factors = strength_factors(history(_factor_rows(), 2024), cutoff)
    assert factors["ipl"] == 1.0
    assert factors["sma"] == pytest.approx(0.5)


def test_thin_competition_takes_the_median_of_other_factors():
    cutoff = auction_date(2024)
    factors = strength_factors(history(_factor_rows(), 2024), cutoff)
    assert factors["bbl"] == pytest.approx(0.5)  # 10 overlaps, so not its own 0.25


def test_factors_ignore_matches_after_the_cutoff():
    cutoff = auction_date(2024)
    before = strength_factors(history(_factor_rows(), 2024), cutoff)
    extra = row("a0", "sma", day="2024-01-10", points=100)
    after = strength_factors(history(_factor_rows() + [extra], 2024), cutoff)
    assert before == after
