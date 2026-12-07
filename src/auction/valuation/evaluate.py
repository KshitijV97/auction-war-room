"""Leave-one-season-out evaluation, components and the R14 verdict (U6).

The verdict mirrors ``auction.market.evaluate``: the model is usable only when
it beats the baseline's Spearman in every held-out season, and a tie does not
count as beating it (KTD3, KTD19).
"""

import csv
import math
from collections import Counter
from dataclasses import dataclass
from statistics import mean

from scipy.stats import spearmanr

from ..backtest.record import ScoringPermission
from .baseline import BaselineModel
from .history import DATA, IPL, MatchRow, load_table, sold_player_ids
from .holdout import auction_date, check_fold_years
from .identity import link_year
from .model import PlayerInput, ValuationModel, build_season

VERDICT_SEASONS = (2023, 2024, 2025)


@dataclass(frozen=True)
class SeasonScore:
    year: int
    players: int
    model_spearman: float
    baseline_spearman: float
    per_match_spearman: float
    matches_mae: float
    baseline_matches_mae: float
    prior_share: float


def spearman(x: list[float], y: list[float]) -> float:
    if len(x) < 2 or len(set(x)) < 2 or len(set(y)) < 2:
        return 0.0
    rho, _ = spearmanr(x, y)
    value = float(rho)
    return value if math.isfinite(value) else 0.0


def decide_verdict(folds: list[tuple[float, float]]) -> str:
    """``usable`` only when the model beats the baseline in every fold."""
    if not folds:
        return "not usable"
    return (
        "usable" if all(model > baseline for model, baseline in folds) else "not usable"
    )


def component_scores(
    predictions,
    targets: dict[str, int],
    appearances: dict[str, int],
    last_season: dict[str, int],
) -> dict[str, float]:
    """R16 components: per-match rank quality and matches error."""
    by_id = {p.cricsheet_id: p for p in predictions if p.cricsheet_id}
    scored = [cid for cid in targets if cid in by_id]
    appeared = [cid for cid in scored if appearances.get(cid, 0) > 0]
    return {
        "per_match_spearman": spearman(
            [by_id[cid].points_per_match for cid in appeared],
            [targets[cid] / appearances[cid] for cid in appeared],
        ),
        "matches_mae": mean(
            abs(by_id[cid].expected_matches - appearances.get(cid, 0)) for cid in scored
        )
        if scored
        else 0.0,
        "baseline_matches_mae": mean(
            abs(last_season.get(cid, 0) - appearances.get(cid, 0)) for cid in scored
        )
        if scored
        else 0.0,
        "players": len(scored),
        "appeared": len(appeared),
    }


def last_season_appearances(history_rows: list[MatchRow], year: int) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for row in history_rows:
        if row.competition == IPL and row.season == str(year - 1):
            counts[row.cricsheet_id] += 1
    return dict(counts)


def _season(
    year: int,
    rows: list[MatchRow],
    data_dir,
    permission: ScoringPermission | None = None,
):
    links = link_year(year, auction_date(year), data_dir=data_dir)
    season = build_season(
        year,
        rows,
        links.matched,
        sold_player_ids(year, data_dir),
        data_dir,
        permission,
    )
    return season, links


def _predict(
    rows: list[MatchRow],
    target_year: int,
    years: tuple[int, ...],
    data_dir,
    kind: str,
    permission: ScoringPermission | None = None,
):
    test, links = _season(target_year, rows, data_dir, permission)
    train = [_season(year, rows, data_dir)[0] for year in years if year != target_year]
    model = ValuationModel(train) if kind == "model" else BaselineModel(train)
    players = [
        PlayerInput(cid, meta.role, meta.overseas, meta.base_price)
        for cid, meta in test.players.items()
    ]
    predictions = model.predict(players, test.history, test.cutoff, target_year)
    return test, links, {p.cricsheet_id: p for p in predictions}


def _sales(year: int, data_dir) -> list[dict]:
    with open(data_dir / str(year) / "sales.csv", newline="", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f) if row["status"] == "SOLD"]


def auction_rate(
    rows: list[MatchRow] | None = None,
    years: tuple[int, ...] = (2023, 2024),
    kind: str = "model",
    data_dir=DATA,
) -> float:
    """KTD13's median price per predicted point, pre-auction per fold."""
    from .fmv import fit_rate

    rows = load_table() if rows is None else rows
    pairs, flags = [], []
    for year in years:
        _, links, by_id = _predict(rows, year, VERDICT_SEASONS, data_dir, kind)
        for sale in _sales(year, data_dir):
            prediction = by_id.get(links.matched.get(sale["player_id"]))
            if prediction is None:
                continue
            pairs.append((float(sale["price_lakh"]), prediction.season_points[1]))
            flags.append(prediction.no_history)
    return fit_rate(pairs, years=years, no_history=flags)


def run_folds(
    rows: list[MatchRow] | None = None,
    years: tuple[int, ...] = VERDICT_SEASONS,
    data_dir=DATA,
) -> list[SeasonScore]:
    check_fold_years(years)
    rows = load_table() if rows is None else rows
    seasons = {}
    for year in years:
        links = link_year(year, auction_date(year), data_dir=data_dir)
        seasons[year] = build_season(
            year, rows, links.matched, sold_player_ids(year, data_dir), data_dir
        )

    scores = []
    for year in years:
        train = [seasons[other] for other in years if other != year]
        test = seasons[year]
        players = [
            PlayerInput(cid, meta.role, meta.overseas, meta.base_price)
            for cid, meta in test.players.items()
        ]
        model_predictions = ValuationModel(train).predict(
            players, test.history, test.cutoff, year
        )
        baseline_predictions = BaselineModel(train).predict(
            players, test.history, test.cutoff, year
        )
        realised = [test.targets[cid] for cid in test.players]
        components = component_scores(
            model_predictions,
            test.targets,
            test.appearances,
            last_season_appearances(test.history, year),
        )
        scores.append(
            SeasonScore(
                year,
                components["players"],
                spearman([p.season_points[1] for p in model_predictions], realised),
                spearman([p.season_points[1] for p in baseline_predictions], realised),
                components["per_match_spearman"],
                components["matches_mae"],
                components["baseline_matches_mae"],
                mean(1.0 if p.no_history else 0.0 for p in model_predictions)
                if model_predictions
                else 0.0,
            )
        )
    return scores
