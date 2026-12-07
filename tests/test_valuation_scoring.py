"""U2: fantasy points from the pinned scoring table (R7, KTD15)."""

import json
from pathlib import Path

import pytest

from auction.valuation.scoring import ScoringError, load_scoring

TABLE = Path(__file__).parent.parent / "rules" / "fantasy_points.json"


def row(**overrides):
    values = {
        "runs": 0,
        "balls_faced": 0,
        "fours": 0,
        "sixes": 0,
        "dismissed": "False",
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
    values.update(overrides)
    return values


@pytest.fixture(scope="module")
def scoring():
    return load_scoring()


def test_batting_example(scoring):
    assert scoring.points(row(runs=52, balls_faced=30, fours=5, sixes=2)) == 79


def test_duck_example(scoring):
    assert scoring.points(row(runs=0, balls_faced=3, dismissed="True")) == 2


def test_bowling_example(scoring):
    wickets = row(balls_bowled=24, runs_conceded=24, wickets=3, bowled_lbw=1)
    assert scoring.points(wickets) == 93


def test_short_spell_gets_no_economy_points(scoring):
    assert scoring.points(row(balls_bowled=6, runs_conceded=20)) == 4


def test_three_catches_example(scoring):
    assert scoring.points(row(catches=3)) == 32


def test_missing_key_names_the_key(tmp_path):
    data = json.loads(TABLE.read_text())
    del data["batting"]["six"]
    path = tmp_path / "scoring.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ScoringError, match="six"):
        load_scoring(path)


def test_table_carries_source_and_date(scoring):
    data = json.loads(TABLE.read_text())
    assert data["source"]
    assert data["date"]
