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
from .baseline import BaselineModel, HybridModel, make_model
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
    hybrid_spearman: float = 0.0


def spearman(x: list[float], y: list[float]) -> float:
    if len(x) < 2 or len(set(x)) < 2 or len(set(y)) < 2:
        return 0.0
    rho, _ = spearmanr(x, y)
    value = float(rho)
    return value if math.isfinite(value) else 0.0


def decide_served(verdict: str, hybrid_folds: list[tuple[float, float]]) -> str:
    """F4: the model if usable, else the hybrid if it beats the baseline in every fold."""
    if verdict == "usable":
        return "model"
    if decide_verdict(hybrid_folds) == "usable":
        return "hybrid"
    return "baseline"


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
    model = make_model(kind, train)
    players = [
        PlayerInput(cid, meta.role, meta.overseas, meta.base_price)
        for cid, meta in test.players.items()
    ]
    predictions = model.predict(players, test.history, test.cutoff, target_year)
    return test, links, {p.cricsheet_id: p for p in predictions}


def _sales(year: int, data_dir) -> list[dict]:
    with open(data_dir / str(year) / "sales.csv", newline="", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f) if row["status"] == "SOLD"]


def sale_pairs(
    rows: list[MatchRow],
    year: int,
    kind: str = "model",
    data_dir=DATA,
) -> list[tuple[float, float, bool]]:
    """(price, predicted median season points, no-history) for each linked sold player.

    Points come from a fit that leaves the auction's own season out (KTD20).
    """
    _, links, by_id = _predict(rows, year, VERDICT_SEASONS, data_dir, kind)
    pairs = []
    for sale in _sales(year, data_dir):
        prediction = by_id.get(links.matched.get(sale["player_id"]))
        if prediction is None:
            continue
        pairs.append(
            (
                float(sale["price_lakh"]),
                prediction.season_points[1],
                prediction.no_history,
            )
        )
    return pairs


def auction_rate(
    rows: list[MatchRow] | None = None,
    years: tuple[int, ...] = (2023, 2024),
    kind: str = "model",
    data_dir=DATA,
) -> float:
    """KTD13's median price per predicted point, pre-auction per fold."""
    from .fmv import fit_rate

    rows = load_table() if rows is None else rows
    pairs = [p for year in years for p in sale_pairs(rows, year, kind, data_dir)]
    return fit_rate(
        [(price, points) for price, points, _ in pairs],
        years=years,
        no_history=[flag for _, _, flag in pairs],
    )


FMV_FOLDS = {2023: (2024,), 2024: (2023,)}  # test year -> fit years (F2)
FMV_DIAGNOSTIC = (2025, (2023, 2024))
FMV_SERVED_YEARS = (2023, 2024, 2026)  # the mini auctions; 2026 is recorded


@dataclass(frozen=True)
class FmvSelection:
    folds: dict[int, dict[str, float]]  # test year -> form -> median abs log error
    diagnostic: dict[str, float]
    form: str
    curve: "object"  # FmvCurve fitted on FMV_SERVED_YEARS


def select_fmv_curve(
    rows: list[MatchRow] | None = None, kind: str = "baseline", data_dir=DATA
) -> FmvSelection:
    """Score each FMV form on the F2 folds, pick by the fixed rule, fit it for serving."""
    from .fmv import FORMS, auction_liquidity, choose_form, fit_curve, log_error

    rows = load_table() if rows is None else rows
    years = sorted(
        {*FMV_FOLDS, *FMV_SERVED_YEARS, FMV_DIAGNOSTIC[0]}
        | {y for fit in FMV_FOLDS.values() for y in fit}
    )
    inputs = {}
    for year in years:
        liquidity = auction_liquidity(year, data_dir)
        inputs[year] = [
            (price, points, liquidity)
            for price, points, no_history in sale_pairs(rows, year, kind, data_dir)
            if not no_history
        ]

    def score(test: int, fit_years) -> dict[str, float]:
        train = [row for y in fit_years for row in inputs[y]]
        return {
            form: log_error(fit_curve(form, train, fit_years), inputs[test])
            for form in FORMS
        }

    folds = {test: score(test, fit) for test, fit in FMV_FOLDS.items()}
    diagnostic = score(*FMV_DIAGNOSTIC)
    form = choose_form(folds)
    served = fit_curve(
        form,
        [row for y in FMV_SERVED_YEARS for row in inputs[y]],
        FMV_SERVED_YEARS,
    )
    return FmvSelection(folds, diagnostic, form, served)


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
        hybrid_predictions = HybridModel(train).predict(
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
                spearman([p.season_points[1] for p in hybrid_predictions], realised),
            )
        )
    return scores
