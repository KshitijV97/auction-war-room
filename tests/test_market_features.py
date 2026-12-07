import dataclasses
import json
import shutil
from pathlib import Path

from auction.market.features import (
    Outcome,
    PlayerRow,
    TeamRow,
    capped_usable,
    load_market_year,
)

ROOT = Path(__file__).parent.parent


def test_player_row_has_no_outcome_fields():
    fields = {f.name for f in dataclasses.fields(PlayerRow)}
    assert not fields & {"price", "buyer", "status", "sold"}
    assert {f.name for f in dataclasses.fields(Outcome)} == {"sold", "price", "buyer"}


def test_team_row_comes_from_pre_auction_state_not_final_purse():
    year = load_market_year(2024)
    teams = {t.team: t for t in year.teams}
    raw = {
        r.split(",")[0]: r.split(",")
        for r in (ROOT / "data/2024/teams.csv").read_text().splitlines()[1:]
    }
    csk = raw["CSK"]
    assert teams["CSK"].purse == int(csk[1])
    assert teams["CSK"].purse != int(csk[4])
    assert teams["CSK"].open_slots == 25 - int(csk[2])
    assert teams["CSK"].open_overseas_slots == 8 - int(csk[3])


def test_unreliable_capped_year_has_no_capped_field():
    year = load_market_year(2023)
    assert year.capped_reliable is False
    assert all(e.player.capped is None for e in year.examples)
    assert capped_usable([year]) is False


def test_reliable_capped_year_keeps_the_field(tmp_path):
    d = tmp_path / "2024"
    shutil.copytree(ROOT / "data/2024", d)
    meta = json.loads((d / "meta.json").read_text())
    meta["capped_reliable"] = True
    (d / "meta.json").write_text(json.dumps(meta))
    year = load_market_year(2024, data_dir=tmp_path)
    assert all(e.player.capped is not None for e in year.examples)


def test_impact_score_is_present_empty_and_isolated():
    team = TeamRow("CSK", 1000, 5, 2)
    assert team.impact_score is None
    changed = dataclasses.replace(team, impact_score=0.7)
    assert dataclasses.replace(changed, impact_score=None) == team


def test_year_flags_and_floor():
    mega = load_market_year(2025)
    assert mega.mega and not mega.floor_available
    assert all(e.on_floor is None for e in mega.examples)
    assert len(mega.sold()) == 182


def test_floor_list_marks_sold_and_listed_unsold_players_on_the_floor(tmp_path):
    d = tmp_path / "2024"
    shutil.copytree(ROOT / "data/2024", d)
    meta = json.loads((d / "meta.json").read_text())
    meta["floor_available"] = True
    (d / "meta.json").write_text(json.dumps(meta))
    unsold = [
        line.split(",")[1]
        for line in (d / "sales.csv").read_text().splitlines()[1:]
        if ",UNSOLD," in line
    ]
    listed = unsold[:3]
    (d / "floor.csv").write_text("player_id\n" + "\n".join(listed) + "\n")
    year = load_market_year(2024, data_dir=tmp_path)
    on_floor = {e.player.player_id: e.on_floor for e in year.examples}
    assert all(e.on_floor for e in year.sold())
    assert all(on_floor[p] for p in listed)
    assert not any(on_floor[p] for p in unsold[3:])
