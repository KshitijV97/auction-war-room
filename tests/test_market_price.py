import math

import pytest
from market_helpers import multiplier_year, player, year

from auction.market.price import (
    MIN_ROWS,
    HurdlePrice,
    PriceBaseline,
    PriceModel,
    score,
)


def test_median_recovers_a_known_multiplier():
    model = PriceModel([multiplier_year(2023)])
    q = model.log_ratios([player(1, 100), player(2, 50, "Bowler", True)])
    assert q[:, 1] == pytest.approx(math.log(2.0), abs=0.05)


def test_quantiles_are_ordered_and_never_below_base():
    rows = [
        (player(i, b), True, int(b * r), "T0", True)
        for i, (b, r) in enumerate(
            [(20, 1.0), (20, 3.0), (50, 1.2), (100, 2.5), (200, 1.0), (200, 4.0)] * 8
        )
    ]
    model = PriceModel([year(2023, rows)])
    players = [player(i, b) for i, b in enumerate((20, 50, 100, 200))]
    lakh = model.price_quantiles(players)
    assert (lakh[:, 0] <= lakh[:, 1]).all() and (lakh[:, 1] <= lakh[:, 2]).all()
    assert (lakh >= [[p.base_price] for p in players]).all()


def test_baseline_gives_players_in_a_band_the_same_quantiles():
    baseline = PriceBaseline([multiplier_year(2023)])
    a, b = baseline.log_ratios(
        [player(1, 100, "Batter"), player(2, 120, "Bowler", True)]
    )
    assert list(a) == list(b)


def test_fit_on_too_few_rows_fails_and_one_auction_succeeds():
    small = multiplier_year(2023, n=MIN_ROWS - 1)
    with pytest.raises(ValueError, match="at least 30"):
        PriceModel([small])
    with pytest.raises(ValueError, match="at least 30"):
        PriceBaseline([small])
    PriceModel([multiplier_year(2023, n=70)])


def test_score_reports_row_count_pinball_and_coverage():
    train = multiplier_year(2023)
    test = multiplier_year(2024, n=25)
    n, scores = score(PriceModel([train]), test)
    assert n == 25
    assert scores["coverage_80"] == pytest.approx(1.0)
    assert scores["pinball"] < 0.05


def _mixed_year(y, at_base_share, n=60):
    """Bands 30 and 200 lakh; a share sells at base, the rest at 3x."""
    rows = []
    for i in range(n):
        base = 30 if i % 2 else 200
        price = base if i < at_base_share * n else base * 3
        rows.append((player(f"{y}-{i}", base), True, price, "T0", True))
    return year(y, rows)


def test_hurdle_median_sits_at_base_when_most_sell_at_base():
    model = HurdlePrice([_mixed_year(2023, 0.7)])
    q = model.log_ratios([player(1, 30), player(2, 200)])
    assert (q[:, 0] == 0).all() and (q[:, 1] == 0).all()
    assert q[:, 2] == pytest.approx(math.log(3.0))


def test_hurdle_median_rises_above_base_when_most_go_above():
    model = HurdlePrice([_mixed_year(2023, 0.2)])
    q = model.log_ratios([player(1, 30)])
    assert q[0, 0] == 0
    assert q[0, 1] == pytest.approx(math.log(3.0))


def test_hurdle_with_everyone_above_base_uses_the_multiple():
    model = HurdlePrice([multiplier_year(2023)])
    q = model.log_ratios([player(1, 100), player(2, 20)])
    assert q == pytest.approx(math.log(2.0))


def test_hurdle_quantiles_are_ordered_and_never_below_base():
    model = HurdlePrice([_mixed_year(2023, 0.5)])
    players = [
        player(i, b, "Bowler", i % 2 == 0) for i, b in enumerate((20, 50, 100, 200))
    ]
    lakh = model.price_quantiles(players)
    assert (lakh[:, 0] <= lakh[:, 1]).all() and (lakh[:, 1] <= lakh[:, 2]).all()
    assert (lakh >= [[p.base_price] for p in players]).all()


def test_hurdle_refuses_too_few_rows():
    with pytest.raises(ValueError, match="at least 30"):
        HurdlePrice([multiplier_year(2023, n=MIN_ROWS - 1)])
