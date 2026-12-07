"""The FMV lakh-per-point rate and its interval (R11, KTD13, KTD19)."""

import csv
import math
import statistics
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .holdout import check_price_years

RateInput = tuple[float, float]  # price in lakh, predicted season points


def fit_rate(
    players: Iterable[RateInput],
    years: Iterable[int],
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


# F2 (remediation plan): a price curve that can rise faster than linearly in
# points, optionally scaled by how much money the auction has per open slot.
FORMS = ("linear", "power", "power_liquidity")
CurveInput = tuple[float, float, float]  # price in lakh, season points, liquidity


@dataclass(frozen=True)
class FmvCurve:
    """FMV = exp(a) * points ** b, times the auction's liquidity for power_liquidity."""

    form: str
    a: float
    b: float

    @classmethod
    def linear(cls, rate: float) -> "FmvCurve":
        return cls("linear", math.log(rate), 1.0)

    @property
    def needs_liquidity(self) -> bool:
        return self.form == "power_liquidity"

    def value(self, points: float, liquidity: float | None = None) -> float:
        if points <= 0:
            return 0.0
        price = math.exp(self.a) * points**self.b
        if self.needs_liquidity:
            if liquidity is None:
                raise ValueError("this FMV curve needs the auction's liquidity")
            price *= liquidity
        return price

    def interval(
        self, season_points: tuple[float, float, float], liquidity: float | None = None
    ) -> tuple[float, float, float]:
        return tuple(self.value(p, liquidity) for p in season_points)

    def to_json(self) -> dict:
        return {"form": self.form, "a": round(self.a, 6), "b": round(self.b, 6)}

    @classmethod
    def from_json(cls, payload: dict) -> "FmvCurve":
        return cls(payload["form"], float(payload["a"]), float(payload["b"]))


def fit_curve(
    form: str, players: Iterable[CurveInput], years: Iterable[int]
) -> FmvCurve:
    """Fit one form on sold players with history and positive predicted points.

    linear is the median price per point (the M2 rate). power is a median
    regression of log price on log points. power_liquidity is the same fit on
    price divided by the auction's liquidity.
    """
    check_price_years(years)
    if form not in FORMS:
        raise ValueError(f"unknown FMV form {form!r}")
    rows = [(price, points, liq) for price, points, liq in players if points > 0]
    if not rows:
        raise ValueError("no sold player with history to fit the FMV curve")
    if form == "linear":
        return FmvCurve.linear(statistics.median(p / pts for p, pts, _ in rows))
    from sklearn.linear_model import QuantileRegressor

    x = [[math.log(pts)] for _, pts, _ in rows]
    y = [
        math.log(p / liq) if form == "power_liquidity" else math.log(p)
        for p, _, liq in rows
    ]
    fit = QuantileRegressor(quantile=0.5, alpha=0.0, solver="highs").fit(x, y)
    return FmvCurve(form, float(fit.intercept_), float(fit.coef_[0]))


def log_error(curve: FmvCurve, players: Iterable[CurveInput]) -> float:
    """Median absolute log(price / FMV) over players with positive points."""
    errors = [
        abs(math.log(price / curve.value(points, liq)))
        for price, points, liq in players
        if points > 0
    ]
    if not errors:
        raise ValueError("no player to score the FMV curve on")
    return statistics.median(errors)


def choose_form(fold_errors: dict[int, dict[str, float]]) -> str:
    """The plan's fixed rule: power_liquidity, then power, must beat linear in every fold."""
    for form in ("power_liquidity", "power"):
        if fold_errors and all(
            errors[form] < errors["linear"] for errors in fold_errors.values()
        ):
            return form
    return "linear"


def auction_liquidity(year: int, data_dir: Path) -> float:
    """Lakh available per open squad slot across the league going into an auction."""
    from auction.rules import load_rules

    squad_max = load_rules(year).squad_max
    with open(data_dir / str(year) / "teams.csv", newline="", encoding="utf-8") as f:
        teams = list(csv.DictReader(f))
    purse = sum(int(t["starting_purse"]) for t in teams)
    slots = sum(squad_max - int(t["retained_count"]) for t in teams)
    if slots <= 0:
        raise ValueError(f"{year} has no open squad slots")
    return purse / slots
