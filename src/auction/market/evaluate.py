"""Leave-one-auction-out evaluation that cannot touch the 2026 hold-out (R3)."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..backtest.record import is_recorded
from .features import MarketYear

HELD_OUT_YEAR = 2026
DIAGNOSTIC_YEARS = frozenset(
    {2025}
)  # the mega auction: a diagnostic, not a verdict fold
VERDICT_YEARS = (2023, 2024)


class HoldoutError(ValueError):
    pass


@dataclass(frozen=True)
class Fold:
    test_year: int
    train_years: tuple[int, ...]
    diagnostic: bool


@dataclass(frozen=True)
class FoldResult:
    test_year: int
    train_years: tuple[int, ...]
    diagnostic: bool
    n: int  # rows scored in the test year
    model: dict[str, float]
    baseline: dict[str, float]


def check_training_years(
    years: tuple[int, ...], record_path: Path | None = None
) -> None:
    """Fitting may use 2026 only once the backtest has recorded it."""
    if HELD_OUT_YEAR in years and not is_recorded(record_path):
        raise HoldoutError(
            f"{HELD_OUT_YEAR} is held out for M4 and cannot be used for fitting or scoring (R3)"
        )


def check_fold_years(years: tuple[int, ...]) -> None:
    """An evaluation fold never tests on 2026, recorded or not."""
    if HELD_OUT_YEAR in years:
        raise HoldoutError(
            f"{HELD_OUT_YEAR} was scored once by the backtest and cannot be an evaluation fold (R3)"
        )


def make_folds(years: tuple[int, ...]) -> list[Fold]:
    check_fold_years(years)
    return [
        Fold(y, tuple(t for t in years if t != y), y in DIAGNOSTIC_YEARS) for y in years
    ]


def run_folds(
    years: tuple[int, ...],
    data: dict[int, MarketYear],
    fit_model: Callable[[list[MarketYear]], object],
    fit_baseline: Callable[[list[MarketYear]], object],
    score: Callable[[object, MarketYear], tuple[int, dict[str, float]]],
    requires_floor: bool = False,
) -> list[FoldResult]:
    """Score a model and its baseline on identical folds.

    With requires_floor, only years P(sold) can be scored on (a floor list, else
    a shortlist, never mixed) are kept, on both the training and the test sides.
    """
    if requires_floor:
        from .sold import usable_years

        years = usable_years(data, years)
    results = []
    for fold in make_folds(years):
        train = [data[y] for y in fold.train_years]
        test = data[fold.test_year]
        n, model_scores = score(fit_model(train), test)
        _, baseline_scores = score(fit_baseline(train), test)
        results.append(
            FoldResult(
                fold.test_year,
                fold.train_years,
                fold.diagnostic,
                n,
                model_scores,
                baseline_scores,
            )
        )
    return results


def beats_baseline(
    results: list[FoldResult], metric: str, lower_is_better: bool = True
) -> bool | None:
    """True or False once both verdict folds exist; None when either is missing."""
    by_year = {r.test_year: r for r in results}
    if any(y not in by_year for y in VERDICT_YEARS):
        return None
    sign = 1 if lower_is_better else -1
    return all(
        sign * by_year[y].model[metric] < sign * by_year[y].baseline[metric]
        for y in VERDICT_YEARS
    )
