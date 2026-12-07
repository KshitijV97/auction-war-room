"""One call that values an auction pool (R12, KTD19, KTD20)."""

import json
from dataclasses import dataclass
from pathlib import Path

from .baseline import BaselineModel
from .evaluate import VERDICT_SEASONS
from .fmv import fmv_interval
from .history import DATA, history, load_table, sold_player_ids
from .holdout import auction_date
from .identity import (
    OVERRIDES,
    PEOPLE,
    TABLE,
    PoolPlayer,
    active_ids,
    link_year,
    load_overrides,
    load_people,
    load_pool,
    match_players,
    years_before,
)
from .model import PlayerInput, SeasonData, ValuationModel, build_season

VERDICT = DATA / "valuation" / "verdict.json"


@dataclass(frozen=True)
class Entry:
    player_id: str
    name: str
    cricsheet_id: str | None
    role: str
    overseas: bool
    base_price: int | None


@dataclass(frozen=True)
class ValueRow:
    player_id: str
    name: str
    cricsheet_id: str | None
    expected_matches: float
    points_per_match: float
    season_points: tuple[float, float, float]
    fmv_lakh: tuple[float, float, float]
    no_history: bool
    source: str


def train_years_for(year: int) -> tuple[int, ...]:
    """KTD20: leave out a past pool's own season, fit on all three otherwise."""
    if year in VERDICT_SEASONS:
        return tuple(other for other in VERDICT_SEASONS if other != year)
    return VERDICT_SEASONS


def choose(verdict: dict) -> tuple[str, float]:
    """U7/KTD19: read the committed verdict and its single rate.

    One rate is fitted on the 2023 and 2024 mini auctions and served for every
    pool, so a past pool's FMV uses that same global rate.
    """
    source = "model" if verdict.get("verdict") == "usable" else "baseline"
    return source, float(verdict["fmv_rate"][source])


def value_entries(
    entries: list[Entry],
    train: list[SeasonData],
    history_rows,
    cutoff,
    year: int,
    source: str,
    rate: float,
) -> list[ValueRow]:
    model = ValuationModel(train) if source == "model" else BaselineModel(train)
    predictions = model.predict(
        [
            PlayerInput(e.cricsheet_id, e.role, e.overseas, e.base_price)
            for e in entries
        ],
        history_rows,
        cutoff,
        year,
    )
    return [
        ValueRow(
            entry.player_id,
            entry.name,
            prediction.cricsheet_id,
            prediction.expected_matches,
            prediction.points_per_match,
            prediction.season_points,
            fmv_interval(prediction.season_points, rate),
            prediction.no_history,
            source,
        )
        for entry, prediction in zip(entries, predictions)
    ]


def _entries(pool: list[PoolPlayer], links) -> list[Entry]:
    return [
        Entry(
            link.player_id,
            link.name,
            link.cricsheet_id,
            p.role,
            p.overseas,
            p.base_price,
        )
        for link, p in zip(links.links, pool)
    ]


def _link(
    pool: list[PoolPlayer],
    cutoff,
    table_path: Path,
    people_path: Path,
    overrides_path: Path,
):
    return match_players(
        pool,
        load_people(people_path),
        active_ids(table_path, years_before(cutoff, 2), cutoff),
        load_overrides(overrides_path),
    )


def value_pool(
    year: int,
    players: list[PoolPlayer] | None = None,
    *,
    verdict: dict | None = None,
    verdict_path: Path = VERDICT,
    rows=None,
    train: list[SeasonData] | None = None,
    history_rows=None,
    data_dir: Path = DATA,
    table_path: Path = TABLE,
    people_path: Path = PEOPLE,
    overrides_path: Path = OVERRIDES,
) -> list[ValueRow]:
    """Value every player in a pool, cutting history at that auction's date.

    ``players`` carries the pool directly, so a 2027 call needs no
    ``data/2027``. The committed verdict picks the model or its baseline.
    """
    verdict = (
        verdict
        if verdict is not None
        else json.loads(verdict_path.read_text(encoding="utf-8"))
    )
    source, rate = choose(verdict)
    cutoff = auction_date(year)
    rows = load_table() if rows is None else rows
    if train is None:
        train = []
        for training_year in train_years_for(year):
            link = link_year(
                training_year, auction_date(training_year), data_dir=data_dir
            )
            train.append(
                build_season(
                    training_year,
                    rows,
                    link.matched,
                    sold_player_ids(training_year, data_dir),
                    data_dir,
                )
            )
    if history_rows is None:
        history_rows = history(rows, year)
    pool = players if players is not None else load_pool(year, data_dir)
    entries = _entries(
        pool, _link(pool, cutoff, table_path, people_path, overrides_path)
    )
    return value_entries(entries, train, history_rows, cutoff, year, source, rate)
