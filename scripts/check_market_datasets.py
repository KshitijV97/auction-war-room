"""Cross-check the committed 2023-2025 datasets against the official feeds' totals."""

import csv
import json
import sys
from pathlib import Path

from auction.market import population
from auction.replay_input import load_auction
from auction.rules import load_rules

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2023, 2024, 2025)
SQUAD_MAX = 25


def check_year(directory: Path) -> dict[str, bool]:
    """Named checks for one dataset directory. Floor checks run only if a floor list exists."""
    meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
    auction = load_auction(directory)
    sold = [s for s in auction.sales if s.status == "SOLD"]
    teams = auction.teams.values()
    spend = {
        code: sum(s.price for s in sold if s.buyer == code) for code in auction.teams
    }
    checks = {
        "auction type is mini or mega": meta.get("auction_type") in ("mini", "mega"),
        "floor_available is a boolean": isinstance(meta.get("floor_available"), bool),
        "no row has a data problem": not any(s.problems for s in auction.sales),
        "no team has a data problem": not any(t.problems for t in teams),
        "every sold row has a price at or above base": all(
            s.price >= s.base_price > 0 for s in sold
        ),
        "starting purse minus spend equals published final purse": all(
            t.starting_purse - spend[t.code] == t.published_final_purse for t in teams
        ),
        "starting purses are within the year's purse": all(
            0 < t.starting_purse <= load_rules(auction.year).purse_lakh for t in teams
        ),
        "retained counts are not negative": all(
            t.retained_count >= 0 and t.retained_overseas >= 0 for t in teams
        ),
        "no squad exceeds the maximum": all(
            t.retained_count + sum(1 for s in sold if s.buyer == t.code) <= SQUAD_MAX
            for t in teams
        ),
    }
    scope_problems = population.problems(
        directory, [s.player_id for s in auction.sales]
    )
    checks["P(sold) pool scope is reconciled or explicitly unknown"] = (
        "shortlist_scope" in meta and not scope_problems
    )
    for problem in scope_problems:
        print("  " + problem)
    if meta["floor_available"]:
        with open(directory / "floor.csv", newline="", encoding="utf-8") as f:
            floor = {r["player_id"] for r in csv.DictReader(f)}
        checks["every sold player is on the floor list"] = all(
            s.player_id in floor for s in sold
        )
    return checks


def main() -> int:
    ok = True
    for year in YEARS:
        print(year)
        for name, passed in check_year(ROOT / "data" / str(year)).items():
            print(("  ok   " if passed else "  FAIL ") + name)
            ok &= passed
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
