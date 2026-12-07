"""U6: fold evaluation, components and the R14 verdict (KTD3, KTD19)."""

import pytest
from valuation_helpers import prediction

from auction.valuation.evaluate import (
    component_scores,
    decide_verdict,
    spearman,
)


def test_model_that_loses_one_season_is_not_usable():
    folds = [(0.5, 0.4), (0.3, 0.35), (0.6, 0.5)]
    assert decide_verdict(folds) == "not usable"


def test_model_that_wins_every_season_is_usable():
    folds = [(0.5, 0.4), (0.4, 0.35), (0.6, 0.5)]
    assert decide_verdict(folds) == "usable"


def test_a_tie_does_not_beat_the_baseline():
    folds = [(0.5, 0.5), (0.6, 0.4), (0.6, 0.5)]
    assert decide_verdict(folds) == "not usable"


def test_spearman_is_one_for_a_rising_pair_and_minus_one_for_a_falling_pair():
    assert spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)
    assert spearman([1, 2, 3], [30, 20, 10]) == pytest.approx(-1.0)


def test_constant_input_does_not_produce_nan():
    assert spearman([1, 1, 1], [1, 2, 3]) == 0.0


def _scores(predictions):
    return component_scores(
        predictions,
        targets={"a": 100, "b": 40, "bench": 0},
        appearances={"a": 10, "b": 10, "bench": 0},
        last_season={"a": 5, "b": 5, "bench": 0},
    )


def test_component_scores_report_per_match_and_matches_with_naive_counterparts():
    scores = _scores(
        [
            prediction("a", matches=10, rate=10, points=100),
            prediction("b", matches=10, rate=4, points=40),
            prediction("bench", matches=0, rate=0, points=0),
        ]
    )
    assert set(scores) >= {
        "per_match_spearman",
        "matches_mae",
        "baseline_matches_mae",
        "players",
        "appeared",
    }
    assert scores["players"] == 3
    assert scores["appeared"] == 2


def test_per_match_score_ignores_players_with_no_appearances():
    base = [
        prediction("a", matches=10, rate=10, points=100),
        prediction("b", matches=10, rate=4, points=40),
    ]
    noisy_bench = prediction("bench", matches=0, rate=999, points=0)
    assert _scores(base)["per_match_spearman"] == pytest.approx(
        _scores([*base, noisy_bench])["per_match_spearman"]
    )
