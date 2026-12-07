"""One call for M5: price quantiles, P(sold) and buyer probabilities."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import price as price_models
from .buyer import BuyerModel
from .evaluate import beats_baseline, check_training_years, run_folds
from .features import DATA, PlayerRow, TeamRow, load_market_year
from .sold import SoldBaseline, SoldModel, evaluability
from .sold import score as sold_score

DEFAULT_TRAIN_YEARS = (2023, 2024, 2025)
VERDICT_DATA_YEARS = (2023, 2024, 2025)  # the years the market report's folds use
PRICE_CANDIDATES = (price_models.HurdlePrice, price_models.PriceModel)


@lru_cache
def chosen_price(data_dir: Path = DATA) -> type:
    """The first candidate that beats the baseline on pinball in both verdict folds.

    Falls back to the baseline when none does, or when the verdict folds are
    not all on disk.
    """
    years = tuple(y for y in VERDICT_DATA_YEARS if (data_dir / str(y)).is_dir())
    data = {y: load_market_year(y, data_dir) for y in years}
    for candidate in PRICE_CANDIDATES:
        results = run_folds(
            years, data, candidate, price_models.PriceBaseline, price_models.score
        )
        if beats_baseline(results, "pinball"):
            return candidate
    return price_models.PriceBaseline


@lru_cache
def chosen_sold(data_dir: Path = DATA) -> type:
    """SoldModel when it beats the sale-rate baseline on log loss in both verdict
    folds, else the baseline. Like price, the served predictor follows its verdict."""
    years = tuple(y for y in VERDICT_DATA_YEARS if (data_dir / str(y)).is_dir())
    data = {y: load_market_year(y, data_dir) for y in years}
    if evaluability(data, years) != "verdict":
        return SoldBaseline
    results = run_folds(years, data, SoldModel, SoldBaseline, sold_score, True)
    return SoldModel if beats_baseline(results, "log_loss") else SoldBaseline


@dataclass(frozen=True)
class Prediction:
    player_id: str
    price_lakh: tuple[float, float, float]  # q10, q50, q90, given the player sells
    p_sold: float | None  # None unless in scope and P(sold) is evaluable
    buyer: dict[str, float]  # team -> probability, given the player sells


def predict(
    players: list[PlayerRow],
    on_floor: list[bool],
    teams: tuple[TeamRow, ...],
    train_years: tuple[int, ...] = DEFAULT_TRAIN_YEARS,
    data_dir: Path = DATA,
    record_path: Path | None = None,
) -> list[Prediction]:
    """Fit from the committed datasets and predict. Refuses 2026 as a training year until it is recorded (R3).

    ``on_floor`` marks the players P(sold) is wanted for. With the committed
    datasets P(sold) is P(sold | shortlisted), so pass True for every
    shortlisted player.
    """
    check_training_years(train_years, record_path)
    data = {y: load_market_year(y, data_dir) for y in train_years}
    train = list(data.values())
    price = chosen_price(data_dir)(train).price_quantiles(players)
    buyer = BuyerModel(train)
    if evaluability(data, train_years) == "not_evaluable":
        p_sold = [None] * len(players)
    else:
        p_sold = chosen_sold(data_dir)(train).probabilities(players, on_floor)
    return [
        Prediction(
            p.player_id,
            tuple(float(v) for v in price[i]),
            p_sold[i],
            buyer.probabilities(p, teams),
        )
        for i, p in enumerate(players)
    ]
