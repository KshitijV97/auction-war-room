"""Hand-built valuation rows and seasons for the model and history tests."""

from datetime import date

from auction.valuation.history import MatchRow
from auction.valuation.model import PlayerInput, PlayerMeta, Prediction, SeasonData

ZERO_STATS = {
    "runs": 0,
    "balls_faced": 0,
    "fours": 0,
    "sixes": 0,
    "dismissed": False,
    "balls_bowled": 0,
    "runs_conceded": 0,
    "wickets": 0,
    "bowled_lbw": 0,
    "maidens": 0,
    "catches": 0,
    "stumpings": 0,
    "run_outs_direct": 0,
    "run_outs_indirect": 0,
}


def row(
    cricsheet_id,
    competition="ipl",
    day="2023-04-01",
    points=10,
    match_id=None,
    season=None,
    team="T",
):
    day_value = date.fromisoformat(day)
    return MatchRow(
        competition=competition,
        match_id=match_id or f"{competition}-{cricsheet_id}-{day}",
        date=day_value,
        season=season or str(day_value.year),
        cricsheet_id=cricsheet_id,
        team=team,
        points=points,
        **ZERO_STATS,
    )


def spell(cricsheet_id, competition, n, day, points, prefix=""):
    """n matches for one player in one competition, all on the same day."""
    return [
        row(
            cricsheet_id,
            competition,
            day,
            points,
            match_id=f"{prefix}{competition}-{cricsheet_id}-{i}",
        )
        for i in range(n)
    ]


def meta(role="Batter", overseas=False, base=None):
    return PlayerMeta(role, overseas, base)


def season(
    year,
    players,
    targets,
    appearances,
    history,
    cutoff=None,
    year_for_rows=None,
):
    cutoff = cutoff or date(year - 1, 12, 19)
    return SeasonData(
        year,
        cutoff,
        tuple(history),
        dict(targets),
        dict(appearances),
        dict(players),
    )


def player(cricsheet_id, role="Batter", overseas=False, base=None):
    return PlayerInput(cricsheet_id, role, overseas, base)


def prediction(cricsheet_id, matches=0.0, rate=0.0, points=0.0, q=None):
    q = q if q is not None else (points, points, points)
    return Prediction(cricsheet_id, matches, rate, q, False, "Batter", False)
