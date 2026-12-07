import pytest
from market_helpers import player, teams

from auction.market.evaluate import HoldoutError
from auction.market.predict import predict

PLAYERS = [
    player(1, 200, "Batter", True),
    player(2, 100, "Bowler", False),
    player(3, 30, "All-Rounder", False),
]


def test_all_three_predictions_come_back_per_player():
    out = predict(PLAYERS, [False] * 3, teams(10, purse=4000))
    assert [p.player_id for p in out] == ["p1", "p2", "p3"]
    for p in out:
        q10, q50, q90 = p.price_lakh
        assert q10 <= q50 <= q90
        assert sum(p.buyer.values()) == pytest.approx(1.0)


def test_player_not_confirmed_on_the_floor_has_no_p_sold():
    out = predict(PLAYERS, [True, False, False], teams(10))
    assert all(p.p_sold is None for p in out)  # no year has a floor list yet
    assert out[1].price_lakh and out[1].buyer


def test_a_2027_shaped_pool_is_accepted_with_no_year_specific_input():
    pool = [player(i, 50, "Bowler", i % 2 == 0) for i in range(5)]
    assert len(predict(pool, [False] * 5, teams(10, purse=13000))) == 5


def test_2026_as_a_training_year_is_refused():
    with pytest.raises(HoldoutError, match="R3"):
        predict(PLAYERS, [False] * 3, teams(10), train_years=(2023, 2026))
