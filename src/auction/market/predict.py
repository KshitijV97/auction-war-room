"""One call for M5: price quantiles, P(sold) and buyer probabilities."""

from dataclasses import dataclass
from pathlib import Path

from ..backtest.record import RECORD
from .buyer import BuyerModel
from .evaluate import check_training_years
from .features import DATA, PlayerRow, TeamRow, load_market_year
from .price import PriceModel
from .sold import SoldModel, evaluability

DEFAULT_TRAIN_YEARS = (2023, 2024, 2025)


@dataclass(frozen=True)
class Prediction:
    player_id: str
    price_lakh: tuple[float, float, float]  # q10, q50, q90, given the player sells
    p_sold: float | None  # None unless on the floor and P(sold) is evaluable
    buyer: dict[str, float]  # team -> probability, given the player sells


def predict(
    players: list[PlayerRow],
    on_floor: list[bool],
    teams: tuple[TeamRow, ...],
    train_years: tuple[int, ...] = DEFAULT_TRAIN_YEARS,
    data_dir: Path = DATA,
    record_path: Path = RECORD,
) -> list[Prediction]:
    """Fit from the committed datasets and predict. Refuses 2026 as a training year until it is recorded (R3)."""
    check_training_years(train_years, record_path)
    data = {y: load_market_year(y, data_dir) for y in train_years}
    train = list(data.values())
    price = PriceModel(train).price_quantiles(players)
    buyer = BuyerModel(train)
    if evaluability(data, train_years) == "not_evaluable":
        p_sold = [None] * len(players)
    else:
        p_sold = SoldModel(train).probabilities(players, on_floor)
    return [
        Prediction(
            p.player_id,
            tuple(float(v) for v in price[i]),
            p_sold[i],
            buyer.probabilities(p, teams),
        )
        for i, p in enumerate(players)
    ]
