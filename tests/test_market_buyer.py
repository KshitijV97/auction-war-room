import pytest
from market_helpers import player, teams, year

from auction.market.buyer import BuyerModel, UniformBuyer, eligible, score
from auction.market.features import TeamRow


def pool(purses=(5000, 5000, 100, 5000), slots=(6, 6, 6, 0), os_slots=(3, 0, 3, 3)):
    return tuple(
        TeamRow(f"T{i}", purses[i], slots[i], os_slots[i]) for i in range(len(purses))
    )


def test_team_without_purse_gets_zero():
    probs = UniformBuyer().probabilities(player(1, base=200), pool())
    assert "T2" not in probs


def test_team_without_overseas_slot_gets_zero_for_overseas_player():
    probs = UniformBuyer().probabilities(player(1, overseas=True), pool())
    assert "T1" not in probs
    assert "T1" in UniformBuyer().probabilities(player(2, overseas=False), pool())


def test_team_without_a_slot_is_not_eligible():
    assert not eligible(player(1), pool()[3])


def test_probabilities_sum_to_one_and_baseline_is_uniform():
    t = teams(5)
    uniform = UniformBuyer().probabilities(player(1), t)
    assert sum(uniform.values()) == pytest.approx(1.0)
    assert len(set(uniform.values())) == 1
    rows = [(player(i), True, 100, f"T{i % 5}", True) for i in range(40)]
    model = BuyerModel([year(2023, rows, team_rows=t)])
    assert sum(model.probabilities(player(99), t).values()) == pytest.approx(1.0)


def test_no_eligible_team_returns_empty_without_dividing_by_zero():
    broke = tuple(TeamRow(f"T{i}", 10, 5, 3) for i in range(3))
    assert UniformBuyer().probabilities(player(1, base=200), broke) == {}
    rows = [(player(i), True, 100, "T0", True) for i in range(40)]
    assert (
        BuyerModel([year(2023, rows)]).probabilities(player(1, base=200), broke) == {}
    )


def test_model_learns_that_richer_teams_buy():
    t = tuple(TeamRow(f"T{i}", 1000 * (i + 1), 6, 3) for i in range(4))
    rows = [(player(i), True, 100, "T3" if i % 4 else "T2", True) for i in range(60)]
    model = BuyerModel([year(2023, rows, team_rows=t)])
    probs = model.probabilities(player(1), t)
    assert probs["T3"] > probs["T0"]
    n, scores = score(model, year(2024, rows, team_rows=t))
    _, base = score(UniformBuyer(), year(2024, rows, team_rows=t))
    assert n == 60 and scores["log_loss"] < base["log_loss"]
