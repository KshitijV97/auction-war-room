"""Build data/valuation/player_matches.csv.gz from the raw Cricsheet zips.

Raw zips live in data/raw/cricsheet/ (git-ignored) and are downloaded only after
the user approves each file (R4). The committed table holds raw counting stats,
not fantasy points, so the scoring table can change without a rebuild (KTD10).

Run with:
    uv run python scripts/build_valuation_data.py
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import zipfile
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "cricsheet"
OUT = ROOT / "data" / "valuation"
HISTORY_START = date(2020, 1, 1)
MAX_COMPRESSED_MB = 25
DOWNLOAD_DATE = "2026-12-06"
NAMES_DOWNLOAD_DATE = "2026-12-07"

# R1 competition codes and their download names (R21 cuts leagues by removing codes here).
COMPETITIONS = (
    "ipl",
    "t20s",
    "sma",
    "bbl",
    "psl",
    "cpl",
    "sat",
    "ilt",
    "hnd",
    "ntb",
    "mlc",
)
COMPETITION_NAMES = {
    "ipl": "Indian Premier League",
    "t20s": "Men's T20 Internationals",
    "sma": "Syed Mushtaq Ali Trophy",
    "bbl": "Big Bash League",
    "psl": "Pakistan Super League",
    "cpl": "Caribbean Premier League",
    "sat": "SA20",
    "ilt": "International League T20",
    "hnd": "The Hundred",
    "ntb": "Vitality Blast",
    "mlc": "Major League Cricket",
}
URL = "https://cricsheet.org/downloads/{code}_male_json.zip"
PEOPLE_URL = "https://cricsheet.org/register/people.csv"
NAMES_URL = "https://cricsheet.org/register/names.csv"
ATTRIBUTION = (
    "Cricsheet (https://cricsheet.org/), licensed under ODC-By 1.0 "
    "(https://opendatacommons.org/licenses/odbl/)."
)

COLUMNS = [
    "competition",
    "match_id",
    "date",
    "season",
    "cricsheet_id",
    "team",
    "runs",
    "balls_faced",
    "fours",
    "sixes",
    "dismissed",
    "balls_bowled",
    "runs_conceded",
    "wickets",
    "bowled_lbw",
    "maidens",
    "catches",
    "stumpings",
    "run_outs_direct",
    "run_outs_indirect",
]
# Wickets the bowler is credited with. Run outs, retired out and obstructing the
# field are not (the plan's "excluding run outs" is implemented as the standard set).
BOWLER_WICKETS = {
    "bowled",
    "caught",
    "lbw",
    "stumped",
    "hit wicket",
    "caught and bowled",
}


class BuildError(ValueError):
    pass


@dataclass
class Stats:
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


@dataclass(frozen=True)
class PlayerMatch:
    competition: str
    match_id: str
    date: str
    season: str
    cricsheet_id: str
    team: str
    runs: int
    balls_faced: int
    fours: int
    sixes: int
    dismissed: bool
    balls_bowled: int
    runs_conceded: int
    wickets: int
    bowled_lbw: int
    maidens: int
    catches: int
    stumpings: int
    run_outs_direct: int
    run_outs_indirect: int


def match_date(match: dict) -> date | None:
    dates = match.get("info", {}).get("dates") or []
    if not dates:
        return None
    try:
        return date.fromisoformat(dates[0])
    except ValueError:
        return None


def _extra(delivery: dict, key: str) -> int:
    return int(delivery.get("extras", {}).get(key, 0))


def _legal(delivery: dict) -> bool:
    return _extra(delivery, "wides") == 0 and _extra(delivery, "noballs") == 0


def _new_stats(stats: dict[str, Stats], name: str) -> Stats:
    return stats.setdefault(name, Stats())


def _fielding(
    stats: dict[str, Stats], wicket: dict, bowler: str, listed: set[str]
) -> None:
    kind = wicket["kind"]
    fielders = [
        f["name"] for f in wicket.get("fielders", []) if f.get("name") in listed
    ]
    if kind == "caught":
        if fielders:
            _new_stats(stats, fielders[0]).catches += 1
    elif kind == "caught and bowled":
        _new_stats(stats, bowler).catches += 1
    elif kind == "stumped":
        if fielders:
            _new_stats(stats, fielders[0]).stumpings += 1
    elif kind == "run out":
        if len(fielders) == 1:
            _new_stats(stats, fielders[0]).run_outs_direct += 1
        elif len(fielders) >= 2:
            _new_stats(stats, fielders[0]).run_outs_direct += 1
            for fielder in fielders[1:]:
                _new_stats(stats, fielder).run_outs_indirect += 1


def _wicket(
    stats: dict[str, Stats], wicket: dict, bowler: str, listed: set[str]
) -> None:
    player_out = wicket.get("player_out")
    kind = wicket["kind"]
    if player_out and kind != "retired hurt":
        _new_stats(stats, player_out).dismissed = True
    if kind in BOWLER_WICKETS:
        mine = _new_stats(stats, bowler)
        mine.wickets += 1
        if kind in ("bowled", "lbw"):
            mine.bowled_lbw += 1
    _fielding(stats, wicket, bowler, listed)


def _bowl_over(stats: dict[str, Stats], deliveries: list[dict], balls_per_over: int):
    if not deliveries:
        return
    bowlers = {d["bowler"] for d in deliveries}
    for delivery in deliveries:
        bowler = _new_stats(stats, delivery["bowler"])
        if _legal(delivery):
            bowler.balls_bowled += 1
        bowler.runs_conceded += (
            int(delivery["runs"]["total"])
            - _extra(delivery, "byes")
            - _extra(delivery, "legbyes")
        )
    if len(bowlers) == 1:
        bowler = _new_stats(stats, next(iter(bowlers)))
        legal = sum(1 for d in deliveries if _legal(d))
        conceded = sum(
            int(d["runs"]["total"]) - _extra(d, "byes") - _extra(d, "legbyes")
            for d in deliveries
        )
        if legal >= balls_per_over and conceded == 0:
            bowler.maidens += 1


def parse_match(match: dict, match_id: str, competition: str) -> list[PlayerMatch]:
    """One row per player named in the match, with the raw counting stats."""
    info = match.get("info", {})
    day = match_date(match)
    if day is None or day < HISTORY_START:
        return []
    season = str(info.get("season", ""))
    balls_per_over = int(info.get("balls_per_over", 6))
    registry = info.get("registry", {}).get("people", {})
    stats: dict[str, Stats] = {}
    team_of: dict[str, str] = {}
    for team, players in (info.get("players") or {}).items():
        for name in players:
            _new_stats(stats, name)
            team_of[name] = team
            if name not in registry:
                raise BuildError(f"{match_id}: {name} has no registry id")
    listed = set(team_of)

    for innings in match.get("innings", []):
        for over in innings.get("overs", []):
            deliveries = over.get("deliveries", [])
            _bowl_over(stats, deliveries, balls_per_over)
            for delivery in deliveries:
                batter = delivery["batter"]
                mine = _new_stats(stats, batter)
                if _extra(delivery, "wides") == 0:
                    mine.balls_faced += 1
                runs = int(delivery["runs"]["batter"])
                mine.runs += runs
                if runs == 4:
                    mine.fours += 1
                elif runs == 6:
                    mine.sixes += 1
                for wicket in delivery.get("wickets", []):
                    _wicket(stats, wicket, delivery["bowler"], listed)

    rows = []
    for name, mine in stats.items():
        if name not in team_of:
            # A substitute fielder outside the players list: no appearance row.
            continue
        values = asdict(mine)
        rows.append(
            PlayerMatch(
                competition,
                match_id,
                day.isoformat(),
                season,
                registry[name],
                team_of[name],
                **values,
            )
        )
    return rows


def parse_archive(path: Path, competition: str) -> tuple[list[PlayerMatch], int]:
    """Parse one competition zip. Returns rows and the number of matches kept."""
    rows: list[PlayerMatch] = []
    kept = 0
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".json"):
                continue
            match = json.loads(archive.read(name))
            parsed = parse_match(match, Path(name).stem, competition)
            if parsed:
                kept += 1
                rows.extend(parsed)
    return rows, kept


def table_bytes(rows: list[PlayerMatch]) -> bytes:
    """CSV bytes, sorted and gzipped with mtime 0 so repeated builds match."""
    ordered = sorted(rows, key=lambda r: (r.date, r.match_id, r.cricsheet_id))
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(asdict(row) for row in ordered)
    raw = text.getvalue().encode("utf-8")
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as gz:
        gz.write(raw)
    return buffer.getvalue()


def write_table(rows: list[PlayerMatch], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(table_bytes(rows))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def people_subset(table: Path, people: Path, out: Path) -> int:
    ids = set()
    with gzip.open(table, "rt", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ids.add(row["cricsheet_id"])
    with open(people, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = [r for r in reader if r["identifier"] in ids]
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def names_subset(people: Path, names: Path, out: Path) -> int:
    """Keep the alternate names of people in the committed people subset."""
    with open(people, newline="", encoding="utf-8") as f:
        ids = {r["identifier"] for r in csv.DictReader(f)}
    with open(names, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = [r for r in reader if r["identifier"] in ids]
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def add_names(raw: Path = RAW, out: Path = OUT) -> int:
    """Write the names subset and record its source in sources.json."""
    kept = names_subset(out / "people.csv", raw / "names.csv", out / "names.csv")
    path = out / "sources.json"
    sources = json.loads(path.read_text(encoding="utf-8"))
    sources["names"] = {
        "url": NAMES_URL,
        "sha256": sha256(raw / "names.csv"),
        "downloaded": NAMES_DOWNLOAD_DATE,
        "rows": kept,
    }
    path.write_text(
        json.dumps(sources, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"names subset: {kept} rows")
    return kept


def build(raw: Path = RAW, out: Path = OUT) -> dict[str, int]:
    rows_by_code: dict[str, list[PlayerMatch]] = {}
    matches_by_code: dict[str, int] = {}
    # Project the compressed size from the first competition before building all.
    first = COMPETITIONS[0]
    rows_by_code[first], matches_by_code[first] = parse_archive(
        raw / f"{first}_male_json.zip", first
    )
    first_size = len(table_bytes(rows_by_code[first]))

    def matches_in(code: str) -> int:
        with zipfile.ZipFile(raw / f"{code}_male_json.zip") as archive:
            return sum(1 for n in archive.namelist() if n.endswith(".json"))

    projected = (
        first_size * sum(matches_in(c) for c in COMPETITIONS) / matches_in(first)
    )
    print(
        f"projection: {first} compresses to {first_size / 1e6:.2f} MB; "
        f"a rough total is {projected / 1e6:.2f} MB"
    )
    if projected > MAX_COMPRESSED_MB * 1e6:
        raise SystemExit(
            f"the derived table projects to {projected / 1e6:.1f} MB, over the "
            f"{MAX_COMPRESSED_MB} MB limit; stop and ask the user"
        )
    for code in COMPETITIONS[1:]:
        rows_by_code[code], matches_by_code[code] = parse_archive(
            raw / f"{code}_male_json.zip", code
        )
    rows = [row for code in COMPETITIONS for row in rows_by_code[code]]
    out.mkdir(parents=True, exist_ok=True)
    write_table(rows, out / "player_matches.csv.gz")
    size = (out / "player_matches.csv.gz").stat().st_size
    print(f"table: {len(rows)} rows, {size / 1e6:.2f} MB")

    competitions = {
        code: {
            "name": COMPETITION_NAMES[code],
            "url": URL.format(code=code),
            "sha256": sha256(raw / f"{code}_male_json.zip"),
            "matches": matches_by_code[code],
            "rows": len(rows_by_code[code]),
        }
        for code in COMPETITIONS
    }
    sources = {
        "licence": {
            "name": "ODC-By 1.0",
            "url": "https://opendatacommons.org/licenses/odbl/",
            "attribution": ATTRIBUTION,
        },
        "downloaded": DOWNLOAD_DATE,
        "competitions": competitions,
        "people": {
            "url": PEOPLE_URL,
            "sha256": sha256(raw / "people.csv"),
            "rows": 0,
        },
    }
    kept = people_subset(
        out / "player_matches.csv.gz", raw / "people.csv", out / "people.csv"
    )
    sources["people"]["rows"] = kept
    (out / "sources.json").write_text(
        json.dumps(sources, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"people subset: {kept} rows")
    add_names(raw, out)
    return {"rows": len(rows), "bytes": size}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument(
        "--names-only",
        action="store_true",
        help="refresh only the alternate-names subset from raw/names.csv",
    )
    args = parser.parse_args(argv)
    if args.names_only:
        add_names(args.raw, args.out)
    else:
        build(args.raw, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
