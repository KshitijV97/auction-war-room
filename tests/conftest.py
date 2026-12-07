import pytest

from auction.rules import load_rules_from_dict


def _entry(v):
    return {"value": v, "source": "test fixture", "source_type": "assumption"}


@pytest.fixture
def rules():
    """Fixture rule set with a fixed ladder, independent of the shipped files."""
    return load_rules_from_dict(
        {
            "year": 2026,
            "purse_lakh": _entry(12500),
            "squad_min": _entry(18),
            "squad_max": _entry(25),
            "overseas_cap": _entry(8),
            "min_base_price_lakh": _entry(30),
            "increment_tiers": _entry(
                [
                    {"lower": 0, "upper": 100, "step": 5},
                    {"lower": 100, "upper": 200, "step": 10},
                    {"lower": 200, "upper": 500, "step": 20},
                    {"lower": 500, "upper": None, "step": 25},
                ]
            ),
            "reserve_rule": _entry("min_base_price_per_open_slot"),
        }
    )


import csv
import json as _json

TEAM_CODES = ["CSK", "MI", "RCB", "KKR", "DC", "SRH", "RR", "PBKS", "LSG", "GT"]
SALE_COLS = [
    "seq",
    "player_id",
    "player_name",
    "status",
    "buyer",
    "price_lakh",
    "base_price_lakh",
    "origin",
    "role",
    "capped",
]
TEAM_COLS = [
    "team",
    "starting_purse",
    "retained_count",
    "retained_overseas",
    "published_final_purse",
]


def sale_row(
    seq,
    buyer="CSK",
    price="100",
    base="100",
    origin="indian",
    status="SOLD",
    pid=None,
    name=None,
    role="Batter",
    capped="capped",
):
    return {
        "seq": str(seq),
        "player_id": pid or f"p{seq}",
        "player_name": name or f"Player {seq}",
        "status": status,
        "buyer": buyer,
        "price_lakh": price,
        "base_price_lakh": base,
        "origin": origin,
        "role": role,
        "capped": capped,
    }


def team_row(code, purse="5000", retained="15", retained_os="3", final=""):
    return {
        "team": code,
        "starting_purse": purse,
        "retained_count": retained,
        "retained_overseas": retained_os,
        "published_final_purse": final,
    }


def _write_csv(path, cols, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def make_dataset(tmp_path):
    """Write a replay dataset directory and return its path."""

    def _make(sales, teams=None, year=2026, lot_order=True, aliases=None, meta=None):
        teams = teams if teams is not None else [team_row(c) for c in TEAM_CODES]
        aliases = (
            aliases
            if aliases is not None
            else (
                [{"alias": c, "team": c} for c in TEAM_CODES]
                + [{"alias": "Royal Challengers Bengaluru", "team": "RCB"}]
            )
        )
        m = {"year": year, "row_order_is_lot_order": lot_order, "sources": ["test"]}
        if meta is not None:
            m = meta
        (tmp_path / "meta.json").write_text(_json.dumps(m))
        _write_csv(tmp_path / "teams.csv", TEAM_COLS, teams)
        _write_csv(tmp_path / "team_aliases.csv", ["alias", "team"], aliases)
        _write_csv(tmp_path / "sales.csv", SALE_COLS, sales)
        return tmp_path

    return _make


@pytest.fixture(autouse=True)
def no_2026_record(tmp_path, monkeypatch):
    """Keep the guard tests the same before and after the real record is committed."""
    from auction.backtest import record

    monkeypatch.setattr(record, "RECORD", tmp_path / "no-record" / "2026.json")
