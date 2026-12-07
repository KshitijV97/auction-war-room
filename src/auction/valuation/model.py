"""Shrinkage valuation model: points per match, matches, season points (U5, KTD12)."""

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.linear_model import LinearRegression

from auction.market.price import band

from ..backtest.record import ScoringPermission
from .history import (
    DATA,
    IPL,
    MatchRow,
    history,
    season_targets,
    strength_factors,
    years_before,
)
from .holdout import auction_date, check_training_years

HALF_LIFE_DAYS = 365
SHRINK_K = 8
MAX_MATCHES = 16
RECENT_DAYS = 365
NO_HISTORY_MATCHES = 3
NO_HISTORY_YEARS = 3
TAUS = (0.1, 0.5, 0.9)
ROLES = ("All-Rounder", "Batter", "Bowler", "Wicketkeeper")


@dataclass(frozen=True)
class PlayerMeta:
    role: str
    overseas: bool
    base_price: int | None = None


@dataclass(frozen=True)
class PlayerInput:
    cricsheet_id: str | None
    role: str
    overseas: bool
    base_price: int | None = None


@dataclass(frozen=True)
class SeasonData:
    year: int
    cutoff: date
    history: tuple[MatchRow, ...]
    targets: dict[str, int]  # realised season points
    appearances: dict[str, int]  # realised IPL matches
    players: dict[str, PlayerMeta]  # the scored set


@dataclass(frozen=True)
class Prediction:
    cricsheet_id: str | None
    expected_matches: float
    points_per_match: float
    season_points: tuple[float, float, float]  # q10, q50, q90
    no_history: bool
    role: str
    overseas: bool


@dataclass(frozen=True)
class PriorStats:
    season_mean: float
    rate_mean: float
    q10: float
    q90: float
    n: int


def quantiles(values: list[float]) -> tuple[float, float, float]:
    if not values:
        return (0.0, 0.0, 0.0)
    return tuple(float(v) for v in np.quantile(values, TAUS))


def _stats(values: list[tuple[float, int]]) -> PriorStats:
    if not values:
        return PriorStats(0.0, 0.0, 0.0, 0.0, 0)
    points = [p for p, _ in values]
    rates = [p / a for p, a in values if a > 0]
    q10, _, q90 = quantiles(points)
    return PriorStats(
        float(np.mean(points)),
        float(np.mean(rates)) if rates else float(np.mean(points)),
        q10,
        q90,
        len(values),
    )


class Prior:
    """R10 role priors from newcomers in the training seasons."""

    def __init__(self, train: list[SeasonData]):
        grouped: dict[tuple, list[tuple[float, int]]] = defaultdict(list)
        for season in train:
            for cid, meta in season.players.items():
                if _has_ipl_before(season.history, cid):
                    continue
                if cid not in season.targets:
                    continue
                key = (
                    meta.role,
                    meta.overseas,
                    band(meta.base_price) if meta.base_price is not None else None,
                )
                grouped[key].append(
                    (float(season.targets[cid]), season.appearances.get(cid, 0))
                )
        self.by_full = {key: _stats(values) for key, values in grouped.items()}
        by_role_origin: dict[tuple, list] = defaultdict(list)
        by_role: dict[str, list] = defaultdict(list)
        everything: list = []
        for (role, overseas, _), values in grouped.items():
            by_role_origin[(role, overseas)].extend(values)
            by_role[role].extend(values)
            everything.extend(values)
        self.by_role_origin = {
            key: _stats(values) for key, values in by_role_origin.items()
        }
        self.by_role = {key: _stats(values) for key, values in by_role.items()}
        self.overall = _stats(everything)

    def lookup(self, role: str, overseas: bool, base_price: int | None) -> PriorStats:
        if base_price is not None:
            full = self.by_full.get((role, overseas, band(base_price)))
            if full is not None:
                return full
        ro = self.by_role_origin.get((role, overseas))
        if ro is not None:
            return ro
        return self.by_role.get(role, self.overall)


def _has_ipl_before(history_rows, cid: str) -> bool:
    return any(r.competition == IPL and r.cricsheet_id == cid for r in history_rows)


def recency_weight(days: int) -> float:
    return 0.5 ** (days / HALF_LIFE_DAYS)


def weighted_match_count(
    rows: list[MatchRow], cutoff: date, days: int | None = None
) -> float:
    total = 0.0
    for row in rows:
        if row.date >= cutoff:
            continue
        age = (cutoff - row.date).days
        if days is not None and age > days:
            continue
        total += recency_weight(age)
    return total


def weighted_mean_points(
    rows: list[MatchRow], cutoff: date, factors: dict[str, float]
) -> float:
    weighted = 0.0
    weights = 0.0
    for row in rows:
        if row.date >= cutoff:
            continue
        age = (cutoff - row.date).days
        weight = recency_weight(age)
        weighted += weight * row.points * factors.get(row.competition, 1.0)
        weights += weight
    return weighted / weights if weights else 0.0


def per_match_estimate(
    rows: list[MatchRow],
    cutoff: date,
    factors: dict[str, float],
    prior: float,
    k: int = SHRINK_K,
) -> float:
    mean = weighted_mean_points(rows, cutoff, factors)
    n = weighted_match_count(rows, cutoff)
    return (n * mean + k * prior) / (n + k)


def clip_matches(value: float) -> float:
    return min(MAX_MATCHES, max(0.0, value))


def _no_history(rows: list[MatchRow], cid: str | None, cutoff: date) -> bool:
    if cid is None:
        return True
    start = years_before(cutoff, NO_HISTORY_YEARS)
    recent = sum(1 for row in rows if start <= row.date < cutoff)
    return recent < NO_HISTORY_MATCHES


def infer_role(rows: list[MatchRow]) -> str:
    if any(row.stumpings for row in rows):
        return "Wicketkeeper"
    if not rows:
        return "Batter"
    bowled = sum(row.balls_bowled for row in rows) / len(rows)
    faced = sum(row.balls_faced for row in rows) / len(rows)
    if bowled >= 12 and faced < 10:
        return "Bowler"
    if bowled >= 12 and faced >= 10:
        return "All-Rounder"
    return "Batter"


def infer_overseas(rows: list[MatchRow]) -> bool:
    indian = any(
        row.competition == "sma" or (row.competition == "t20s" and row.team == "India")
        for row in rows
    )
    return not indian


def _last_season_share(history_rows, cid: str, year: int) -> float:
    season_rows = [
        r for r in history_rows if r.competition == IPL and r.season == str(year)
    ]
    matches = len({r.match_id for r in season_rows})
    if not matches:
        return 0.0
    appearances = sum(1 for r in season_rows if r.cricsheet_id == cid)
    return appearances / matches


def _features(
    history_rows, cid: str, meta: PlayerMeta, cutoff: date, year: int
) -> list[float]:
    rows = [r for r in history_rows if r.cricsheet_id == cid]
    return [
        _last_season_share(history_rows, cid, year - 1),
        weighted_match_count(rows, cutoff, RECENT_DAYS),
        float(meta.overseas),
        *[float(meta.role == role) for role in ROLES],
    ]


def fit_matches_model(train: list["SeasonData"]) -> LinearRegression:
    """The shared expected-matches regression (U5 approach step 1)."""
    x, y = [], []
    for season in train:
        for cid, meta in season.players.items():
            x.append(_features(season.history, cid, meta, season.cutoff, season.year))
            y.append(season.appearances.get(cid, 0))
    return LinearRegression().fit(np.array(x), np.array(y))


class ValuationModel:
    def __init__(self, train: list[SeasonData]):
        check_training_years([season.year for season in train])
        if not train:
            raise ValueError("at least one training season is needed")
        self.train = list(train)
        self.prior = Prior(self.train)
        self.matches_model = fit_matches_model(self.train)
        self.ratios = self._fit_ratios()

    def _fit_ratios(self) -> tuple[float, float, float]:
        ratios = []
        for season in self.train:
            factors = strength_factors(season.history, season.cutoff)
            by_player: dict[str, list[MatchRow]] = defaultdict(list)
            for row in season.history:
                by_player[row.cricsheet_id].append(row)
            for cid, meta in season.players.items():
                rows = by_player.get(cid, [])
                if _no_history(rows, cid, season.cutoff):
                    continue
                prior = self.prior.lookup(meta.role, meta.overseas, meta.base_price)
                points = per_match_estimate(
                    rows, season.cutoff, factors, prior.rate_mean
                )
                matches = clip_matches(
                    float(
                        self.matches_model.predict(
                            [
                                _features(
                                    season.history,
                                    cid,
                                    meta,
                                    season.cutoff,
                                    season.year,
                                )
                            ]
                        )[0]
                    )
                )
                predicted = max(points * matches, 1.0)
                ratios.append(season.targets.get(cid, 0) / predicted)
        return quantiles(ratios) if ratios else (1.0, 1.0, 1.0)

    def predict(
        self,
        players: list[PlayerInput],
        history_rows: list[MatchRow],
        cutoff: date,
        year: int,
    ) -> list[Prediction]:
        factors = strength_factors(history_rows, cutoff)
        by_player: dict[str, list[MatchRow]] = defaultdict(list)
        for row in history_rows:
            by_player[row.cricsheet_id].append(row)

        predictions = []
        for player in players:
            rows = by_player.get(player.cricsheet_id, []) if player.cricsheet_id else []
            no_history = _no_history(rows, player.cricsheet_id, cutoff)
            prior = self.prior.lookup(player.role, player.overseas, player.base_price)
            matches = clip_matches(
                float(
                    self.matches_model.predict(
                        [
                            _features(
                                history_rows,
                                player.cricsheet_id,
                                PlayerMeta(
                                    player.role, player.overseas, player.base_price
                                ),
                                cutoff,
                                year,
                            )
                        ]
                    )[0]
                )
            )
            if no_history:
                points = prior.rate_mean
                q10 = min(prior.q10, prior.season_mean)
                q50 = prior.season_mean
                q90 = max(prior.q90, prior.season_mean)
            else:
                points = per_match_estimate(rows, cutoff, factors, prior.rate_mean)
                estimate = points * matches
                q10 = max(0.0, estimate * self.ratios[0])
                q50 = estimate * self.ratios[1]
                q90 = estimate * self.ratios[2]
                q10, q50, q90 = sorted((q10, q50, q90))
            predictions.append(
                Prediction(
                    player.cricsheet_id,
                    matches,
                    points,
                    (q10, q50, q90),
                    no_history,
                    player.role,
                    player.overseas,
                )
            )
        return predictions


def _sales_rows(year: int, data_dir: Path = DATA) -> list[dict]:
    with open(data_dir / str(year) / "sales.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build_season(
    year: int,
    rows: list[MatchRow],
    links: dict[str, str | None],
    sold_ids: set[str],
    data_dir: Path = DATA,
    permission: ScoringPermission | None = None,
) -> SeasonData:
    """Build one target season: cut history, realised targets, scored metadata."""
    cutoff = auction_date(year)
    hist = history(rows, year)
    targets = season_targets(rows, year, links, sold_ids, permission)
    appearances: Counter[str] = Counter()
    for row in rows:
        if row.competition == IPL and row.season == str(year):
            appearances[row.cricsheet_id] += 1

    by_link: dict[str, dict] = {}
    for sale in _sales_rows(year, data_dir):
        cid = links.get(sale["player_id"])
        if cid:
            by_link.setdefault(cid, sale)

    players = {}
    for cid in targets.points:
        sale = by_link.get(cid)
        if sale is not None:
            players[cid] = PlayerMeta(
                sale["role"],
                sale["origin"] == "overseas",
                int(sale["base_price_lakh"]) if sale["base_price_lakh"] else None,
            )
        else:
            rows_for = [r for r in hist if r.cricsheet_id == cid]
            players[cid] = PlayerMeta(
                infer_role(rows_for), infer_overseas(rows_for), None
            )
    return SeasonData(
        year,
        cutoff,
        tuple(hist),
        dict(targets.points),
        dict(appearances),
        players,
    )
