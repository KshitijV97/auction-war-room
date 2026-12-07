"""Build data/<year> replay inputs for the 2023-2025 auctions from data/raw/<year>.

Everything comes from the official iplt20.com feeds (sold, unsold, teams). The
Wikipedia personnel-changes pages are used only to compare capped status.

Needs the optional ingest group:
    uv run --extra ingest python scripts/build_market_datasets.py
"""

import csv
import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

from auction.market.population import carry_reconciliation

ROOT = Path(__file__).resolve().parents[1]

AUCTION_TYPE = {2023: "mini", 2024: "mini", 2025: "mega"}
# Lowest base-price slab per year (rules/<year>.json), used where the feed gives 0.
MIN_BASE_LAKH = {2023: 20, 2024: 20, 2025: 30}
# Index of the sold-players table on each Wikipedia page, found by inspection.
WIKI_SOLD_TABLES = {2023: [5], 2024: [24], 2025: list(range(19, 37))}

TEAMS = {
    "Chennai Super Kings": "CSK",
    "Delhi Capitals": "DC",
    "Gujarat Titans": "GT",
    "Kolkata Knight Riders": "KKR",
    "Lucknow Super Giants": "LSG",
    "Mumbai Indians": "MI",
    "Punjab Kings": "PBKS",
    "Rajasthan Royals": "RR",
    "Royal Challengers Bengaluru": "RCB",
    "Royal Challengers Bangalore": "RCB",
    "Sunrisers Hyderabad": "SRH",
}
COLUMNS = [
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


SHORTLIST_NOTE = {
    2023: "The pool (sold plus the unsold feed, 402 players) is close in size to the published auction shortlist of 405, but no player-by-player reconciliation exists. shortlist_scope is unknown, so P(sold) is P(sold | feed pool), not P(sold | shortlisted).",
    2024: "The pool (sold plus the unsold feed, 332 players) is close in size to the published auction shortlist of 333, but no player-by-player reconciliation exists. shortlist_scope is unknown, so P(sold) is P(sold | feed pool), not P(sold | shortlisted).",
    2025: "The pool (sold plus the unsold feed, 575 players) is close in size to the published auction shortlist of 574 (577 with late additions), but no player-by-player reconciliation exists. shortlist_scope is unknown, so P(sold) is P(sold | feed pool), not P(sold | shortlisted).",
}


def lakh(crore: float) -> int:
    return round(crore * 100)


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def load(year: int, name: str) -> dict:
    path = ROOT / "data" / "raw" / str(year) / f"iplt20_api_{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))["data"]


def row(year: int, seq: int, p: dict, status: str) -> dict:
    sold = status == "SOLD"
    return {
        "seq": seq,
        "player_id": p["id"],
        "player_name": p["displayName"],
        "status": status,
        "buyer": p["soldTeam"]["shortName"] if sold else "",
        "price_lakh": lakh(p["winningBid"]) if sold else "",
        "base_price_lakh": lakh(p["basePrice"]) or MIN_BASE_LAKH[year],
        "origin": "overseas" if p["isOverseas"] else "indian",
        "role": p["role"],
        "capped": "capped" if p["capped"] else "uncapped",
    }


def wiki_capped(year: int) -> dict[str, str]:
    tables = pd.read_html(
        ROOT / "data" / "raw" / str(year) / "wikipedia_personnel_changes.html"
    )
    out = {}
    for i in WIKI_SOLD_TABLES[year]:
        t = tables[i]
        t.columns = [c[0] if isinstance(c, tuple) else c for c in t.columns]
        cap = next(
            (c for c in t.columns if "apped" in str(c) or str(c) == "Category"), None
        )
        for _, r in t.iterrows():
            if cap and isinstance(r[cap], str):
                out[norm(str(r["Name"]).replace("†", ""))] = (
                    "capped" if r[cap].strip().lower() == "capped" else "uncapped"
                )
    return out


def build(year: int) -> dict:
    out = ROOT / "data" / str(year)
    out.mkdir(parents=True, exist_ok=True)
    sold = load(year, "sold")["players"]
    unsold = load(year, "unsold")["players"]
    teams = load(year, "teams")["teams"]

    rows = [row(year, i, p, "SOLD") for i, p in enumerate(sold, start=1)]
    rows += [row(year, 1000 + i, p, "UNSOLD") for i, p in enumerate(unsold)]
    with open(out / "sales.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)

    with open(out / "teams.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "team",
                "starting_purse",
                "retained_count",
                "retained_overseas",
                "published_final_purse",
            ]
        )
        for t in teams:
            code = t["shortName"]
            mine = [p for p in sold if p["soldTeam"]["shortName"] == code]
            spend = sum(lakh(p["winningBid"]) for p in mine)
            final = lakh(t["purseRemaining"])
            w.writerow(
                [
                    code,
                    final + spend,  # purse going into the auction
                    t["totalPlayers"] - len(mine),
                    t["overseas"] - sum(p["isOverseas"] for p in mine),
                    final,
                ]
            )

    with open(out / "team_aliases.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["alias", "team"])
        for t in teams:
            w.writerow([t["shortName"], t["shortName"]])
            w.writerow([t["name"], t["shortName"]])
        for name, code in TEAMS.items():
            w.writerow([name, code])

    meta = {
        "year": year,
        "auction_type": AUCTION_TYPE[year],
        "floor_available": False,
        "capped_reliable": False,
        "pool_is_shortlist": False,
        "shortlist_scope": "unknown",
        "row_order_is_lot_order": False,
        "sources": [
            f"sales (sold): iplt20.com /api/bff/auction/{year}/sold (official); seq is feed order, not lot order",
            f"sales (unsold): iplt20.com /api/bff/auction/{year}/unsold (official); the whole registered pool not sold, not only players brought to the floor; seq is synthetic (1000+)",
            f"teams: iplt20.com /api/bff/auction/{year}/teams (official). starting_purse = purseRemaining + the team's auction spend; retained_count = totalPlayers - players bought; retained_overseas = overseas - overseas bought; published_final_purse = purseRemaining",
        ],
        "gaps": [
            "No floor list: the Wikipedia pages list sold players only and the feed's unsold list is the whole registered pool.",
            "No true lot order available.",
            "Feed capped status disagrees with the Wikipedia table for some players in both directions, so it is not a reliable auction-date value (see findings.md).",
            "A feed row with basePrice 0 (2023 Shivam Singh) takes the year's lowest base-price slab.",
            SHORTLIST_NOTE[year],
        ],
    }
    meta_path = out / "meta.json"
    previous = (
        json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    )
    meta = carry_reconciliation(meta, previous)  # see build_shortlist_reconciliation.py
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return {"sold": len(sold), "unsold": len(unsold)}


def capped_report(year: int) -> str:
    wiki = wiki_capped(year)
    sold = load(year, "sold")["players"]
    both = [(p, wiki.get(norm(p["displayName"]))) for p in sold]
    matched = [(p, w) for p, w in both if w]
    agree = sum(("capped" if p["capped"] else "uncapped") == w for p, w in matched)
    return f"{year}: wiki capped matched {len(matched)}/{len(sold)}, agree {agree}"


def main() -> None:
    for year in AUCTION_TYPE:
        print(year, build(year), capped_report(year))


if __name__ == "__main__":
    main()
