"""U6: the FMV lakh-per-point rate (R11, KTD13, KTD19)."""

import pytest

from auction.valuation.fmv import fit_rate, fmv_interval
from auction.valuation.holdout import HoldoutError


def test_rate_is_the_median_price_per_point():
    players = [(100, 100), (200, 100), (900, 300)]
    assert fit_rate(players, years=(2023, 2024)) == pytest.approx(2.0)


def test_players_without_history_are_excluded():
    players = [(100, 100), (200, 100), (900, 300), (10_000, 10)]
    flags = [False, False, False, True]
    assert fit_rate(players, years=(2023, 2024), no_history=flags) == pytest.approx(2.0)


def test_asking_for_2026_prices_raises_r6():
    with pytest.raises(HoldoutError, match="R6"):
        fit_rate([(100, 100)], years=(2023, 2026))


def test_interval_scales_each_point_quantile_by_the_rate():
    assert fmv_interval((10, 20, 30), 2.0) == pytest.approx((20, 40, 60))


def test_linear_curve_matches_the_m2_rate():
    from auction.valuation.fmv import fit_curve

    players = [(200.0, 100.0, 1.0), (300.0, 100.0, 1.0), (400.0, 100.0, 1.0)]
    curve = fit_curve("linear", players, years=(2023, 2024))
    assert curve.value(50.0) == pytest.approx(150.0)


def test_power_curve_recovers_an_exponent():
    from auction.valuation.fmv import fit_curve

    players = [(2.0 * pts**1.5, pts, 1.0) for pts in (10.0, 40.0, 90.0, 160.0, 250.0)]
    curve = fit_curve("power", players, years=(2023, 2024))
    assert curve.b == pytest.approx(1.5, abs=1e-6)
    assert curve.value(100.0) == pytest.approx(2000.0, rel=1e-6)


def test_liquidity_form_fits_price_per_unit_of_liquidity():
    from auction.valuation.fmv import fit_curve

    players = [
        (pts * liq, pts, liq) for pts, liq in [(10, 2), (20, 3), (30, 2), (40, 5)]
    ]
    curve = fit_curve("power_liquidity", players, years=(2023, 2024))
    assert curve.value(25.0, liquidity=4.0) == pytest.approx(100.0, rel=1e-6)


def test_choose_form_needs_a_win_in_every_fold():
    from auction.valuation.fmv import choose_form

    lose_one = {
        2023: {"linear": 1.0, "power": 0.9, "power_liquidity": 0.8},
        2024: {"linear": 1.0, "power": 0.9, "power_liquidity": 1.1},
    }
    assert choose_form(lose_one) == "power"
    tie = {2023: {"linear": 1.0, "power": 1.0, "power_liquidity": 1.0}}
    assert choose_form(tie) == "linear"


def test_fit_curve_refuses_unknown_form():
    from auction.valuation.fmv import fit_curve

    with pytest.raises(ValueError, match="unknown"):
        fit_curve("cubic", [(1.0, 1.0, 1.0)], years=(2023,))
