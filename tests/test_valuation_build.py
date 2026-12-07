"""U1: Cricsheet ingest into the committed per-player per-match table."""

import csv
import gzip
import importlib.util
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures" / "cricsheet"

_spec = importlib.util.spec_from_file_location(
    "build_valuation_data", ROOT / "scripts" / "build_valuation_data.py"
)
builder = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(builder)


def _match(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _rows(name):
    rows = builder.parse_match(_match(name), Path(name).stem, "ipl")
    return {row.cricsheet_id: row for row in rows}


def _fixture_zip(tmp_path, names=None):
    names = names or ["2024_runouts.json", "2019-12-31.json", "2020-01-01.json"]
    path = tmp_path / "ipl_male_json.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            archive.write(FIXTURES / name, name)
    return path


def test_batter_and_catch():
    rows = _rows("2024_runouts.json")
    alice = rows["a0000001"]
    assert (alice.runs, alice.balls_faced, alice.fours, alice.sixes) == (4, 2, 1, 0)
    assert alice.dismissed is True
    assert rows["e0000005"].catches == 1


def test_wide_and_bye():
    rows = _rows("2024_runouts.json")
    eve = rows["e0000005"]  # the bowler
    bob = rows["b0000002"]  # the batter
    assert eve.balls_bowled == 5  # the wide is not a legal ball
    assert eve.runs_conceded == 1  # the wide counts, the bye does not
    assert bob.balls_faced == 5  # a wide is not faced, a bye is


def test_run_outs():
    rows = _rows("2024_runouts.json")
    assert rows["c0000003"].run_outs_direct == 1  # first of two fielders
    assert rows["z0000006"].run_outs_indirect == 1  # second of two fielders
    assert rows["b0000002"].run_outs_direct == 1  # lone fielder
    assert rows["z0000006"].run_outs_direct == 0


def test_player_with_no_action_gets_a_zero_row():
    zoe = _rows("2024_runouts.json")["z0000006"]
    assert zoe.runs == 0 and zoe.balls_faced == 0 and zoe.balls_bowled == 0
    assert zoe.dismissed is False


def test_date_window_drops_2019_and_keeps_2020(tmp_path):
    rows, kept = builder.parse_archive(_fixture_zip(tmp_path), "ipl")
    assert {row.match_id for row in rows} == {"2020-01-01", "2024_runouts"}
    assert kept == 2
    assert all(row.date >= "2020-01-01" for row in rows)


def test_build_is_byte_reproducible(tmp_path):
    archive = _fixture_zip(tmp_path)
    first, _ = builder.parse_archive(archive, "ipl")
    second, _ = builder.parse_archive(archive, "ipl")
    assert builder.table_bytes(first) == builder.table_bytes(second)


def test_gzip_header_has_no_timestamp(tmp_path):
    archive = _fixture_zip(tmp_path)
    rows, _ = builder.parse_archive(archive, "ipl")
    data = builder.table_bytes(rows)
    assert data[4:8] == b"\x00\x00\x00\x00"


def test_maiden_needs_six_legal_balls_and_no_runs():
    rows = _rows("2024_runouts.json")
    assert rows["f0000007"].maidens == 1  # Frank: six dots
    assert rows["e0000005"].maidens == 0  # Eve: a wide and a bye in the over


def test_committed_table_matches_sources():
    table = ROOT / "data" / "valuation" / "player_matches.csv.gz"
    sources = json.loads(
        (ROOT / "data" / "valuation" / "sources.json").read_text(encoding="utf-8")
    )
    counts = {code: 0 for code in sources["competitions"]}
    with gzip.open(table, "rt", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            assert row["competition"] in counts
            assert row["date"] >= "2020-01-01"
            counts[row["competition"]] += 1
    assert counts == {
        code: entry["rows"] for code, entry in sources["competitions"].items()
    }
    assert all(count > 0 for count in counts.values())
