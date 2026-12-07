import random

import pytest
from market_helpers import player, year

from auction.market.evaluate import run_folds
from auction.market.sold import SoldBaseline, SoldModel, evaluability, score


def floor_year(y, floor=True, n=60, seed=0):
    """Higher base price sells less often."""
    rnd = random.Random(seed + y)
    rows = []
    for i in range(n):
        base = rnd.choice((20, 50, 100, 200))
        sold = rnd.random() < {20: 0.9, 50: 0.7, 100: 0.4, 200: 0.15}[base]
        rows.append(
            (player(f"{y}-{i}", base), sold, base if sold else None, "T0", True)
        )
    return year(y, rows, floor=floor)


def test_higher_base_price_lowers_probability():
    model = SoldModel([floor_year(2023), floor_year(2024)])
    low, high = model.probabilities([player(1, 20), player(2, 200)], [True, True])
    assert high < low


def test_probabilities_are_between_zero_and_one():
    model = SoldModel([floor_year(2023)])
    ps = model.probabilities(
        [player(i, b) for i, b in enumerate((20, 50, 100, 200))], [True] * 4
    )
    assert all(0 <= p <= 1 for p in ps)


def test_player_not_on_floor_gets_no_probability():
    model = SoldModel([floor_year(2023)])
    base = SoldBaseline([floor_year(2023)])
    assert model.probabilities([player(1), player(2)], [True, False])[1] is None
    assert base.probabilities([player(1), player(2)], [False, True])[0] is None


def test_year_without_floor_list_is_not_used_for_fitting():
    only_floor_less = floor_year(2023, floor=False)
    with pytest.raises(ValueError, match="at least 30"):
        SoldModel([only_floor_less])


def test_evaluability_levels():
    d = {y: floor_year(y) for y in (2023, 2024, 2025)}
    assert evaluability(d, (2023, 2024, 2025)) == "verdict"
    d[2023] = floor_year(2023, floor=False)
    assert evaluability(d, (2023, 2024, 2025)) == "diagnostic"
    d[2025] = floor_year(2025, floor=False)
    assert evaluability(d, (2023, 2024, 2025)) == "not_evaluable"


def test_diagnostic_run_scores_only_years_with_floor_lists():
    d = {
        2023: floor_year(2023, floor=False),
        2024: floor_year(2024),
        2025: floor_year(2025),
    }
    results = run_folds((2023, 2024, 2025), d, SoldModel, SoldBaseline, score, True)
    assert {r.test_year for r in results} == {2024, 2025}
    assert all(r.n > 0 for r in results)
    assert "log_loss" in results[0].model and "brier" in results[0].baseline


def pool_year(y, scope, n=60, seed=0, matched=None):
    """No floor list; P(sold) conditions on a reconciled shortlist or the feed pool."""
    from dataclasses import replace

    floored = floor_year(y, floor=False, n=n, seed=seed)
    examples = tuple(replace(e, on_floor=None) for e in floored.examples)
    ids = None
    if scope == "shortlist":
        keep = examples[: matched if matched is not None else n]
        ids = frozenset(e.player.player_id for e in keep)
    return replace(floored, examples=examples, pool_scope=scope, shortlist_ids=ids)


def test_feed_pool_years_condition_on_the_whole_pool():
    data = {y: pool_year(y, "feed_pool") for y in (2023, 2024, 2025)}
    assert evaluability(data, (2023, 2024, 2025)) == "verdict"
    n, _ = score(SoldBaseline([data[2023]]), data[2024])
    assert n == len(data[2024].examples)


def test_reconciled_shortlist_years_score_matched_rows_only():
    data = {y: pool_year(y, "shortlist", matched=45) for y in (2023, 2024)}
    n, _ = score(SoldBaseline([data[2023]]), data[2024])
    assert n == 45


def test_a_year_with_no_floor_list_and_no_pool_scope_is_left_out():
    data = {2023: pool_year(2023, "feed_pool"), 2024: floor_year(2024, floor=False)}
    assert evaluability(data, (2023, 2024)) == "not_evaluable"


def test_scopes_are_never_mixed_and_the_most_specific_wins():
    from auction.market.sold import scope, usable_years

    data = {
        2023: floor_year(2023),
        2024: pool_year(2024, "shortlist"),
        2025: pool_year(2025, "feed_pool"),
    }
    assert usable_years(data, (2023, 2024, 2025)) == (2023,)
    assert usable_years(data, (2024, 2025)) == (2024,)
    assert scope(data, (2025,)) == "feed_pool"
