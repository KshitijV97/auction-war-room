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
