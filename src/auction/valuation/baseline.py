"""U5: the R15 baseline and its own quantiles (KTD19).

Three tiers, in order:

1. last IPL season's total points if the player appeared;
2. otherwise strength-adjusted career points per match times the matches
   model's expected matches;
3. otherwise the role prior's season mean.
"""

from datetime import date

from .history import IPL, MatchRow, strength_factors
from .holdout import check_training_years
from .model import (
    PlayerInput,
    PlayerMeta,
    Prediction,
    Prior,
    SeasonData,
    _features,
    _no_history,
    clip_matches,
    fit_matches_model,
    quantiles,
    weighted_mean_points,
)


class BaselineModel:
    def __init__(self, train: list[SeasonData]):
        check_training_years([season.year for season in train])
        if not train:
            raise ValueError("at least one training season is needed")
        self.train = list(train)
        self.prior = Prior(self.train)
        self.matches_model = fit_matches_model(self.train)
        self.ratios = self._fit_ratios()

    def _last_season_total(self, rows: list[MatchRow], year: int) -> float | None:
        last = [
            row
            for row in rows
            if row.competition == IPL and row.season == str(year - 1)
        ]
        if not last:
            return None
        return float(sum(row.points for row in last))

    def _matches(
        self, history_rows, cid: str | None, meta: PlayerMeta, cutoff: date, year: int
    ) -> float:
        return clip_matches(
            float(
                self.matches_model.predict(
                    [_features(history_rows, cid, meta, cutoff, year)]
                )[0]
            )
        )

    def _points(
        self,
        rows: list[MatchRow],
        player: PlayerMeta,
        cutoff: date,
        year: int,
        factors: dict[str, float],
        matches: float,
    ) -> float:
        total = self._last_season_total(rows, year)
        if total is not None:
            return total
        if rows:
            return weighted_mean_points(rows, cutoff, factors) * matches
        prior = self.prior.lookup(player.role, player.overseas, player.base_price)
        return prior.season_mean

    def _fit_ratios(self) -> tuple[float, float, float]:
        ratios = []
        for season in self.train:
            factors = strength_factors(season.history, season.cutoff)
            for cid, meta in season.players.items():
                rows = [row for row in season.history if row.cricsheet_id == cid]
                matches = self._matches(
                    season.history, cid, meta, season.cutoff, season.year
                )
                points = self._points(
                    rows, meta, season.cutoff, season.year, factors, matches
                )
                ratios.append(season.targets.get(cid, 0) / max(points, 1.0))
        return quantiles(ratios) if ratios else (1.0, 1.0, 1.0)

    def predict(
        self,
        players: list[PlayerInput],
        history_rows: list[MatchRow],
        cutoff: date,
        year: int,
    ) -> list[Prediction]:
        factors = strength_factors(history_rows, cutoff)
        by_player: dict[str, list[MatchRow]] = {}
        for row in history_rows:
            by_player.setdefault(row.cricsheet_id, []).append(row)

        predictions = []
        for player in players:
            rows = by_player.get(player.cricsheet_id, []) if player.cricsheet_id else []
            meta = PlayerMeta(player.role, player.overseas, player.base_price)
            matches = self._matches(
                history_rows, player.cricsheet_id, meta, cutoff, year
            )
            points = self._points(rows, meta, cutoff, year, factors, matches)
            q10, q50, q90 = (points * ratio for ratio in self.ratios)
            q10, q50, q90 = sorted((max(0.0, q10), max(0.0, q50), max(0.0, q90)))
            rate = points / matches if matches else 0.0
            predictions.append(
                Prediction(
                    player.cricsheet_id,
                    matches,
                    rate,
                    (q10, q50, q90),
                    _no_history(rows, player.cricsheet_id, cutoff),
                    player.role,
                    player.overseas,
                )
            )
        return predictions


class HybridModel(BaselineModel):
    """Remediation F4's one candidate: the baseline's per-match rate times expected matches.

    Where the baseline would serve last IPL season's total, the hybrid serves
    that season's points per appearance times the matches model's estimate.
    The other two tiers are the baseline's, which already use expected matches.
    """

    def _points(self, rows, player, cutoff, year, factors, matches):
        last = [
            row
            for row in rows
            if row.competition == IPL and row.season == str(year - 1)
        ]
        if last:
            return sum(row.points for row in last) / len(last) * matches
        return super()._points(rows, player, cutoff, year, factors, matches)


def make_model(kind: str, train: list[SeasonData]):
    """The valuation predictor for a source name: model, hybrid or baseline."""
    from .model import ValuationModel

    if kind == "model":
        return ValuationModel(train)
    if kind == "hybrid":
        return HybridModel(train)
    if kind == "baseline":
        return BaselineModel(train)
    raise ValueError(f"unknown valuation source {kind!r}")
