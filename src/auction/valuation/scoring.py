"""Fantasy points from one player-match row, using the pinned scoring table (R7, KTD15)."""

import json
from dataclasses import dataclass
from pathlib import Path

RULES_DIR = Path(__file__).resolve().parents[3] / "rules"
TABLE = RULES_DIR / "fantasy_points.json"

# Every key the scoring functions read; a missing one is an error naming it.
REQUIRED = {
    "appearance": None,
    "batting": (
        "run",
        "four",
        "six",
        "milestone_30",
        "milestone_50",
        "milestone_100",
        "duck",
    ),
    "bowling": (
        "wicket",
        "bowled_lbw",
        "three_wickets",
        "four_wickets",
        "five_wickets",
        "maiden",
    ),
    "fielding": (
        "catch",
        "three_catches",
        "stumping",
        "run_out_direct",
        "run_out_indirect",
    ),
    "economy": ("min_balls", "rules"),
    "strike_rate": ("min_balls", "rules"),
}


class ScoringError(ValueError):
    pass


@dataclass(frozen=True)
class Scoring:
    table: dict

    def _rule_points(self, rules: list[dict], value: float) -> int:
        for rule in rules:
            if "lt" in rule and value < rule["lt"]:
                return int(rule["points"])
            if "lte" in rule and value <= rule["lte"]:
                return int(rule["points"])
            if "gt" in rule and value > rule["gt"]:
                return int(rule["points"])
            if "gte" in rule and value >= rule["gte"]:
                return int(rule["points"])
        return 0

    def points(self, row) -> int:
        table = self.table
        bat, bowl, field = table["batting"], table["bowling"], table["fielding"]
        runs = int(row["runs"])
        balls_faced = int(row["balls_faced"])
        dismissed = str(row["dismissed"]).lower() in ("true", "1")
        balls_bowled = int(row["balls_bowled"])
        wickets = int(row["wickets"])
        catches = int(row["catches"])

        total = int(table["appearance"])
        total += runs * bat["run"] + int(row["fours"]) * bat["four"]
        total += int(row["sixes"]) * bat["six"]
        if runs >= 100:
            total += bat["milestone_100"]
        elif runs >= 50:
            total += bat["milestone_50"]
        elif runs >= 30:
            total += bat["milestone_30"]
        if dismissed and runs == 0:
            total += bat["duck"]

        total += wickets * bowl["wicket"] + int(row["bowled_lbw"]) * bowl["bowled_lbw"]
        if wickets >= 5:
            total += bowl["five_wickets"]
        elif wickets >= 4:
            total += bowl["four_wickets"]
        elif wickets >= 3:
            total += bowl["three_wickets"]
        total += int(row["maidens"]) * bowl["maiden"]

        total += catches * field["catch"]
        if catches >= 3:
            total += field["three_catches"]
        total += int(row["stumpings"]) * field["stumping"]
        total += int(row["run_outs_direct"]) * field["run_out_direct"]
        total += int(row["run_outs_indirect"]) * field["run_out_indirect"]

        economy = table["economy"]
        if balls_bowled >= int(economy["min_balls"]):
            rate = int(row["runs_conceded"]) * 6 / balls_bowled
            total += self._rule_points(economy["rules"], rate)
        strike = table["strike_rate"]
        if balls_faced >= int(strike["min_balls"]):
            rate = runs * 100 / balls_faced
            total += self._rule_points(strike["rules"], rate)
        return total


def _validate(data: dict) -> None:
    for key, subkeys in REQUIRED.items():
        if key not in data:
            raise ScoringError(f"scoring table is missing {key}")
        if subkeys is None:
            continue
        for subkey in subkeys:
            if subkey not in data[key]:
                raise ScoringError(f"scoring table is missing {subkey}")
        if key in ("economy", "strike_rate"):
            for rule in data[key]["rules"]:
                if not any(op in rule for op in ("lt", "lte", "gt", "gte")):
                    raise ScoringError(f"{key}: rule has no comparison")


def load_scoring(path: Path = TABLE) -> Scoring:
    data = json.loads(path.read_text(encoding="utf-8"))
    _validate(data)
    return Scoring(data)
