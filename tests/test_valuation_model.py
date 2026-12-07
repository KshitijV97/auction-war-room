"""U5: the shrinkage valuation model (KTD12)."""

import math
from dataclasses import replace
from datetime import date

import pytest
from valuation_helpers import meta, player, row, season, spell

from auction.valuation.holdout import HoldoutError
from auction.valuation.model import (
    ValuationModel,
    _no_history,
    clip_matches,
    infer_overseas,
    infer_role,
    per_match_estimate,
    weighted_match_count,
)

CUT = date(2023, 12, 19)


def test_shrinkage_worked_example():
    rows = spell("p1", "ipl", 40, "2023-12-18", 50)
    estimate = per_match_estimate(rows, CUT, {"ipl": 1.0}, prior=25)
    assert estimate == pytest.approx(45.8, abs=0.4)


def test_two_matches_is_no_history_and_takes_the_prior():
    train = season(
        2023,
        {"n1": meta("All-Rounder", False, 30), "n2": meta("All-Rounder", False, 30)},
        {"n1": 100, "n2": 200},
        {"n1": 10, "n2": 10},
        [],
        cutoff=CUT,
    )
    model = ValuationModel([train])
    history = [
        row("n3", "sma", day="2023-11-01"),
        row("n3", "sma", day="2023-11-02"),
    ]
    prediction = model.predict(
        [player("n3", "All-Rounder", False, 30)], history, CUT, 2023
    )[0]
    assert prediction.no_history is True
    assert prediction.season_points[1] == pytest.approx(150)


def test_older_matches_count_less_and_sit_closer_to_the_prior():
    recent = spell("p1", "ipl", 20, "2023-12-01", 50)
    old = spell("p1", "ipl", 20, "2022-01-01", 50)
    assert weighted_match_count(recent, CUT) > weighted_match_count(old, CUT)
    assert per_match_estimate(recent, CUT, {"ipl": 1.0}, 0) > per_match_estimate(
        old, CUT, {"ipl": 1.0}, 0
    )


def test_expected_matches_are_clipped():
    assert clip_matches(-1) == 0
    assert clip_matches(20) == 16


def test_a_match_on_the_auction_date_is_not_history():
    rows = spell("p1", "ipl", 1, CUT.isoformat(), 50)
    assert weighted_match_count(rows, CUT) == 0
    assert per_match_estimate(rows, CUT, {"ipl": 1.0}, 0) == 0
    assert _no_history(rows, "p1", CUT) is True


def _prior_model():
    players = {
        "n1": meta("All-Rounder", False, 30),
        "n2": meta("All-Rounder", False, 30),
        "m1": meta("Batter"),
        "m2": meta("Batter"),
    }
    history = []
    for name in ("m1", "m2"):
        history += spell(name, "ipl", 40, "2023-04-01", 20, prefix=name)
    train = season(
        2023,
        players,
        {"n1": 0, "n2": 400, "m1": 200, "m2": 200},
        {"n1": 0, "n2": 0, "m1": 10, "m2": 10},
        history,
        cutoff=CUT,
    )
    return ValuationModel([train])


def test_no_history_prior_is_wider_than_a_matched_interval():
    model = _prior_model()
    matched = model.predict(
        [player("m3", "Batter")], spell("m3", "ipl", 40, "2023-04-01", 20), CUT, 2023
    )[0]
    unmatched = model.predict([player(None, "All-Rounder", False, 30)], [], CUT, 2023)[
        0
    ]
    matched_width = matched.season_points[2] - matched.season_points[0]
    unmatched_width = unmatched.season_points[2] - unmatched.season_points[0]
    assert unmatched.no_history is True
    assert unmatched.season_points[1] == pytest.approx(200)
    assert unmatched_width > matched_width


def test_quantiles_are_ordered_and_finite():
    model = _prior_model()
    rows = spell("m3", "ipl", 40, "2023-04-01", 20)
    predictions = model.predict([player("m3"), player("blank")], rows, CUT, 2023)
    for prediction in predictions:
        q10, q50, q90 = prediction.season_points
        assert 0 <= q10 <= q50 <= q90
        assert all(math.isfinite(value) for value in prediction.season_points)


def test_role_and_origin_are_inferred_from_history():
    stumper = replace(row("w"), stumpings=1)
    assert infer_role([stumper]) == "Wicketkeeper"
    bowler = replace(row("b"), balls_bowled=24, balls_faced=6)
    assert infer_role([bowler]) == "Bowler"
    all_rounder = replace(row("a"), balls_bowled=24, balls_faced=12)
    assert infer_role([all_rounder]) == "All-Rounder"
    batter = replace(row("x"), balls_bowled=0, balls_faced=12)
    assert infer_role([batter]) == "Batter"
    assert infer_overseas([row("x", "sma")]) is False
    assert infer_overseas([row("x", "t20s", team="India")]) is False
    assert infer_overseas([row("x", "t20s", team="Australia")]) is True


def test_training_on_2026_raises():
    train = season(
        2026,
        {"p1": meta()},
        {"p1": 10},
        {"p1": 1},
        [],
        cutoff=date(2025, 12, 16),
    )
    with pytest.raises(HoldoutError, match="R6"):
        ValuationModel([train])
