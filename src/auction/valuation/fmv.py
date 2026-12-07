"""The FMV lakh-per-point rate and its interval (R11, KTD13, KTD19)."""

import statistics
from collections.abc import Iterable

from .holdout import check_price_years

RateInput = tuple[float, float]  # price in lakh, predicted season points


def fit_rate(
    players: Iterable[RateInput],
    years: Iterable[int] = (),
    no_history: Iterable[bool] | None = None,
) -> float:
    """Median price per predicted season point over sold players with history.

    ``years`` names the auctions the prices come from, so a 2026 price is
    refused even when a caller passes it directly.
    """
    check_price_years(years)
    flags = list(no_history) if no_history is not None else None
    ratios = []
    for index, (price, points) in enumerate(players):
        if flags is not None and flags[index]:
            continue
        if points <= 0:
            continue
        ratios.append(price / points)
    if not ratios:
        raise ValueError("no sold player with history to fit the FMV rate")
    return statistics.median(ratios)


def fmv_interval(
    season_points: tuple[float, float, float], rate: float
) -> tuple[float, float, float]:
    return tuple(rate * points for points in season_points)
