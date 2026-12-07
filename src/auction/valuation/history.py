"""Leakage-safe history, competition strength and realised season targets (U4)."""

import csv
import gzip
import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ..backtest.record import ScoringPermission
from .holdout import auction_dates, check_target_year
from .scoring import load_scoring

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
TABLE = DATA / "valuation" / "player_matches.csv.gz"
IPL = "ipl"
STRENGTH_YEARS = 3
MIN_OVERLAP_MATCHES = 5
MIN_OVERLAP_PLAYERS = 15

STAT_FIELDS = (
    "runs",
    "balls_faced",
    "fours",
    "sixes",
    "balls_bowled",
    "runs_conceded",
    "wickets",
    "bowled_lbw",
    "maidens",
    "catches",
    "stumpings",
    "run_outs_direct",
    "run_outs_indirect",
)


@dataclass(frozen=True)
class MatchRow:
    competition: str
    match_id: str
    date: date
    season: str
    cricsheet_id: str
    team: str
    runs: int = 0
    balls_faced: int = 0
    fours: int = 0
    sixes: int = 0
    dismissed: bool = False
    balls_bowled: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    bowled_lbw: int = 0
    maidens: int = 0
    catches: int = 0
    stumpings: int = 0
    run_outs_direct: int = 0
    run_outs_indirect: int = 0
    points: int = 0


@dataclass(frozen=True)
class Targets:
    year: int
    points: dict[str, int]
    excluded: int


def load_table(path: Path = TABLE, scoring=None) -> list[MatchRow]:
    """Load the committed table and score every row (KTD10: points at load time)."""
    table = scoring or load_scoring()
    rows = []
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            stats = {field: int(raw[field]) for field in STAT_FIELDS}
            rows.append(
                MatchRow(
                    competition=raw["competition"],
                    match_id=raw["match_id"],
                    date=date.fromisoformat(raw["date"]),
                    season=raw["season"],
                    cricsheet_id=raw["cricsheet_id"],
                    team=raw["team"],
                    dismissed=str(raw["dismissed"]).lower() in ("true", "1"),
                    points=table.points(raw),
                    **stats,
                )
            )
    return rows


def history(rows: list[MatchRow], year: int, dates: dict[int, date] | None = None):
    """Every row strictly before that auction's date (R5)."""
    cutoff = (dates or auction_dates())[year]
    return [row for row in rows if row.date < cutoff]


def years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def strength_factors(rows: list[MatchRow], cutoff: date) -> dict[str, float]:
    """KTD14: median IPL/competition points-per-match ratio per competition."""
    start = years_before(cutoff, STRENGTH_YEARS)
    by_key: dict[tuple[str, str], list[MatchRow]] = defaultdict(list)
    for row in rows:
        if start <= row.date < cutoff:
            by_key[(row.competition, row.cricsheet_id)].append(row)

    def per_match(comp: str, player: str) -> float | None:
        games = by_key.get((comp, player), [])
        if len(games) < MIN_OVERLAP_MATCHES:
            return None
        return sum(r.points for r in games) / len(games)

    competitions = sorted({row.competition for row in rows if row.competition != IPL})
    factors: dict[str, float] = {}
    thin = []
    for comp in competitions:
        players = {row.cricsheet_id for row in rows if row.competition == comp}
        ratios = []
        for player in players:
            comp_rate = per_match(comp, player)
            ipl_rate = per_match(IPL, player)
            if comp_rate is not None and ipl_rate is not None:
                ratios.append(ipl_rate / comp_rate)
        if len(ratios) >= MIN_OVERLAP_PLAYERS:
            factors[comp] = statistics.median(ratios)
        else:
            thin.append(comp)
    fill = statistics.median(factors.values()) if factors else 1.0
    for comp in thin:
        factors[comp] = fill
    factors[IPL] = 1.0
    return factors


def sold_player_ids(year: int, data_dir: Path = DATA) -> set[str]:
    with open(data_dir / str(year) / "sales.csv", newline="", encoding="utf-8") as f:
        return {
            row["player_id"] for row in csv.DictReader(f) if row["status"] == "SOLD"
        }


def season_targets(
    rows: list[MatchRow],
    year: int,
    links: dict[str, str | None],
    sold_ids: set[str],
    permission: ScoringPermission | None = None,
) -> Targets:
    """Realised IPL points for the KTD16 squad: appearances plus benched buys."""
    check_target_year(year, permission)
    points: dict[str, int] = defaultdict(int)
    for row in rows:
        if row.competition == IPL and row.season == str(year):
            points[row.cricsheet_id] += row.points
    excluded = 0
    for player_id in sold_ids:
        cricsheet_id = links.get(player_id)
        if not cricsheet_id:
            excluded += 1
        else:
            points.setdefault(cricsheet_id, 0)
    return Targets(year, dict(points), excluded)
