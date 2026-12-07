"""U5: the R15 baseline and its own quantiles (KTD19)."""

from datetime import date

import pytest
from valuation_helpers import meta, player, row, season, spell

from auction.valuation.baseline import BaselineModel
from auction.valuation.holdout import HoldoutError

CUT = date(2023, 12, 19)


def test_last_season_total_is_tier_one():
    history = spell("p1", "ipl", 10, "2022-04-01", 30, prefix="last")
    train = season(
        2023,
        {"p1": meta()},
        {"p1": 300},
        {"p1": 10},
        history,
        cutoff=CUT,
    )
    model = BaselineModel([train])
    prediction = model.predict([player("p1")], history, CUT, 2023)[0]
    assert prediction.season_points[1] == pytest.approx(300)


def test_no_last_season_uses_strength_adjusted_rate_and_role_matches():
    history = spell("t", "sma", 10, "2022-06-01", 50)
    train = season(
        2023,
        {"t": meta()},
        {"t": 500},
        {"t": 10},
        history,
        cutoff=CUT,
    )
    model = BaselineModel([train])
    prediction = model.predict([player("t")], history, CUT, 2023)[0]
    assert prediction.season_points[1] == pytest.approx(500)


def test_player_without_history_falls_back_to_the_role_prior():
    history = spell("t", "sma", 10, "2022-06-01", 50)
    train = season(
        2023,
        {"t": meta()},
        {"t": 500},
        {"t": 10},
        history,
        cutoff=CUT,
    )
    model = BaselineModel([train])
    prediction = model.predict([player("q")], history, CUT, 2023)[0]
    assert prediction.season_points[1] == pytest.approx(500)
    assert prediction.no_history is True


def test_a_matched_player_is_not_flagged_no_history():
    history = spell("t", "sma", 10, "2022-06-01", 50)
    train = season(
        2023,
        {"t": meta()},
        {"t": 500},
        {"t": 10},
        history,
        cutoff=CUT,
    )
    model = BaselineModel([train])
    prediction = model.predict([player("t")], history, CUT, 2023)[0]
    assert prediction.no_history is False


def test_baseline_quantiles_are_ordered():
    history = spell("p1", "ipl", 10, "2022-04-01", 30)
    train = season(
        2023,
        {"p1": meta()},
        {"p1": 300},
        {"p1": 10},
        history,
        cutoff=CUT,
    )
    model = BaselineModel([train])
    prediction = model.predict([player("p1")], history, CUT, 2023)[0]
    q10, q50, q90 = prediction.season_points
    assert 0 <= q10 <= q50 <= q90


def test_baseline_training_on_2026_raises():
    train = season(
        2026,
        {"p1": meta()},
        {"p1": 10},
        {"p1": 10},
        [row("p1", day="2025-04-01")],
        cutoff=date(2025, 12, 16),
    )
    with pytest.raises(HoldoutError, match="R6"):
        BaselineModel([train])
