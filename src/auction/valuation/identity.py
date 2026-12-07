"""Link auction-pool players to Cricsheet ids (R2, KTD11).

Register-key check (2026-12-06, ``data/2024/sales.csv`` against the Cricsheet
register): 0 of that auction's 332 registered ``player_id`` values equal
``key_bcci``; 63 equal ``key_pulse`` as strings, but every pair inspected is a
different person (for example ``Mitchell Starc`` -> ``MC Juneja``), because
``key_pulse`` is a small integer namespace that collides with the feed's ids.
Neither key is therefore used. KTD11's "try the register key first" step is
skipped on evidence, and identity relies on names plus the override file.

Cricsheet's register stores scorecard names (``BA Stokes``), while the feed
stores full names (``Ben Stokes``). Matching is:

1. an exact normalised full name, unique among people active in the two years
   before the auction;
2. otherwise the surname plus the first initial, unique among the same people
   and unique within the year's pool (``Ben Stokes`` -> ``BA Stokes``), with a
   Cricsheet id used at most once per pool;
3. otherwise the hand-checked override file, which wins over both.

A name shared by two active people stays unmatched. Measured sold-player match
rates are 79% (2023), 65% (2024), 69% (2025) and 55% (2026); unmatched players
get the R10 prior instead of a guessed link.

The auction date is an input rather than imported from U4 so this module stays
free of the auction-date table (U3 approach step 3).
"""

import csv
import gzip
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
PEOPLE = DATA / "valuation" / "people.csv"
TABLE = DATA / "valuation" / "player_matches.csv.gz"
OVERRIDES = DATA / "valuation" / "id_overrides.csv"
ACTIVITY_YEARS = 2


@dataclass(frozen=True)
class Person:
    name: str


@dataclass(frozen=True)
class PoolPlayer:
    player_id: str
    name: str
    role: str = "Batter"
    overseas: bool = False
    base_price: int | None = None


@dataclass(frozen=True)
class Link:
    year: int | None
    player_id: str
    name: str
    cricsheet_id: str | None


@dataclass(frozen=True)
class MatchReport:
    year: int | None
    links: tuple[Link, ...]

    @property
    def matched(self) -> dict[str, str]:
        return {
            link.player_id: link.cricsheet_id
            for link in self.links
            if link.cricsheet_id
        }

    @property
    def unmatched(self) -> tuple[Link, ...]:
        return tuple(link for link in self.links if not link.cricsheet_id)

    @property
    def rate(self) -> float:
        if not self.links:
            return 0.0
        return len(self.matched) / len(self.links)


def norm(name: str) -> str:
    """Same normalisation as the M3 builder: strip accents, keep letters only."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def _tokens(name: str) -> list[str]:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", " ", s).split()


def surname_key(name: str) -> str:
    tokens = _tokens(name)
    return "".join(tokens[1:]) if len(tokens) > 1 else "".join(tokens)


def first_initial(name: str) -> str:
    tokens = _tokens(name)
    return tokens[0][0] if tokens else ""


def match_players(
    players: list[PoolPlayer],
    people: dict[str, Person],
    active_ids: set[str],
    overrides: dict[str, str],
    year: int | None = None,
) -> MatchReport:
    """Match on exact name, then a pool-unique surname and first initial.

    Overrides win. The loose tier only fires when exactly one pool player uses
    the key and that Cricsheet id is not already claimed by an exact match or
    override, so two different feed players can never share one id.
    """
    by_name: dict[str, list[str]] = {}
    by_surname: dict[tuple[str, str], list[str]] = {}
    for cricsheet_id, person in people.items():
        if cricsheet_id not in active_ids:
            continue
        by_name.setdefault(norm(person.name), []).append(cricsheet_id)
        by_surname.setdefault(
            (surname_key(person.name), first_initial(person.name)), []
        ).append(cricsheet_id)

    resolved = []
    for player in players:
        cricsheet_id = overrides.get(player.player_id)
        kind = "override"
        if cricsheet_id is None:
            exact = by_name.get(norm(player.name), [])
            if len(exact) == 1:
                cricsheet_id, kind = exact[0], "exact"
            else:
                kind = "ambiguous" if exact else "none"
        resolved.append([player, cricsheet_id, kind])

    used = {cid for _, cid, _ in resolved if cid}
    groups: dict[tuple[str, str], list[int]] = {}
    for index, (player, _, kind) in enumerate(resolved):
        if kind == "none":
            key = (surname_key(player.name), first_initial(player.name))
            groups.setdefault(key, []).append(index)
    for key, indexes in groups.items():
        candidates = by_surname.get(key, [])
        if len(indexes) == 1 and len(candidates) == 1 and candidates[0] not in used:
            resolved[indexes[0]][1] = candidates[0]
            used.add(candidates[0])

    links = [
        Link(year, player.player_id, player.name, cricsheet_id)
        for player, cricsheet_id, _ in resolved
    ]
    return MatchReport(year, tuple(links))


def load_people(path: Path = PEOPLE) -> dict[str, Person]:
    with open(path, newline="", encoding="utf-8") as f:
        return {row["identifier"]: Person(row["name"]) for row in csv.DictReader(f)}


def load_overrides(path: Path = OVERRIDES) -> dict[str, str]:
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {row["player_id"]: row["cricsheet_id"] for row in csv.DictReader(f)}


def load_pool(year: int, data_dir: Path = DATA) -> list[PoolPlayer]:
    with open(data_dir / str(year) / "sales.csv", newline="", encoding="utf-8") as f:
        return [
            PoolPlayer(
                row["player_id"],
                row["player_name"],
                row["role"],
                row["origin"] == "overseas",
                int(row["base_price_lakh"]) if row["base_price_lakh"] else None,
            )
            for row in csv.DictReader(f)
        ]


def years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def active_ids(table: Path = TABLE, start: date | None = None, end: date | None = None):
    found: set[str] = set()
    with gzip.open(table, "rt", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            day = date.fromisoformat(row["date"])
            if start is not None and day < start:
                continue
            if end is not None and day >= end:
                continue
            found.add(row["cricsheet_id"])
    return found


def link_year(
    year: int,
    auction_date: date,
    people_path: Path = PEOPLE,
    table_path: Path = TABLE,
    overrides_path: Path = OVERRIDES,
    pool: list[PoolPlayer] | None = None,
    data_dir: Path = DATA,
) -> MatchReport:
    """Link one auction's pool, using activity in the two years before its date."""
    players = pool if pool is not None else load_pool(year, data_dir)
    return match_players(
        players,
        load_people(people_path),
        active_ids(
            table_path, years_before(auction_date, ACTIVITY_YEARS), auction_date
        ),
        load_overrides(overrides_path),
        year,
    )
