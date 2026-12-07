"""Cross-check the committed 2026 dataset against known auction totals."""

import sys
from pathlib import Path

from auction.market import population
from auction.replay_input import load_auction

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    directory = ROOT / "data" / "2026"
    auction = load_auction(directory)
    meta = population.read_meta(directory)
    scope_problems = population.problems(
        directory, [s.player_id for s in auction.sales]
    )
    for problem in scope_problems:
        print("  " + problem)
    sold = [s for s in auction.sales if s.status == "SOLD"]
    starting_total = sum(t.starting_purse for t in auction.teams.values())
    squads = {
        code: team.retained_count + sum(1 for s in sold if s.buyer == code)
        for code, team in auction.teams.items()
    }
    checks = {
        "77 sold rows": len(sold) == 77,
        "29 overseas sold": sum(s.origin == "overseas" for s in sold) == 29,
        "38 uncapped sold": sum(s.capped == "uncapped" for s in sold) == 38,
        "starting purses total 237.55 Cr": starting_total == 23755,
        "ten teams": len(auction.teams) == 10,
        "every squad ends at 25": all(n == 25 for n in squads.values()),
        "no row has a data problem": not any(s.problems for s in auction.sales),
        "P(sold) pool scope is reconciled or explicitly unknown": "shortlist_scope"
        in meta
        and not scope_problems,
    }
    for name, ok in checks.items():
        print(("ok   " if ok else "FAIL ") + name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
