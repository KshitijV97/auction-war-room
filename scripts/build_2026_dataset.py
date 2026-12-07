"""Build data/2026 replay inputs from the raw sources in data/raw/2026.

Needs the optional ingest group:  uv run --extra ingest python scripts/build_2026_dataset.py
"""

import csv
import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

from auction.market.population import carry_reconciliation

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "2026"
OUT = ROOT / "data" / "2026"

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
    "Sunrisers Hyderabad": "SRH",
}


# iplt20.com spelling -> Wikipedia spelling, for the six names that differ.
NAME_FIXES = {
    "Auqib Dar": "Auqib Nabi",
    "Lungisani Ngidi": "Lungi Ngidi",
    "Aman Rao Perala": "Aman Rao",
    "Prithviraj Yarra": "Prithviraj",
    "Pravin Dubey": "Praveen Dubey",
    "Sahil Parakh": "Sahil Parekh",
}


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def lakh(crore: float) -> int:
    return round(crore * 100)


def load(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))["data"]


def wikipedia_serials() -> dict[str, int]:
    """Player name -> serial number from the sold-player tables (auction-list order)."""
    serials = {}
    for t in pd.read_html(RAW / "wikipedia_personnel_changes.html"):
        cols = [str(c) for c in t.columns]
        if cols[:2] == ["No.", "Name"] and any("Auctioned price" in c for c in cols):
            for _, r in t.iterrows():
                serials[norm(str(r["Name"]))] = int(r["No."])
    return serials


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sold = load("iplt20_api_sold.json")["players"]
    unsold = load("iplt20_api_unsold.json")["players"]
    final = {t["shortName"]: t for t in load("iplt20_api_teams.json")["teams"]}
    serials = wikipedia_serials()

    # Wisden pre-auction purse (crore) and open slots.
    wt = pd.read_html(RAW / "wisden_auction_explainer.html")
    purses = {TEAMS[r[0]]: float(r[1]) for r in wt[0].iloc[1:].itertuples(index=False)}
    slots = {
        TEAMS[r[0]]: (int(r[1]), int(r[2]))
        for r in wt[1].iloc[1:].itertuples(index=False)
    }

    sold_rows, missing = [], []
    for p in sold:
        serial = serials.get(norm(NAME_FIXES.get(p["displayName"], p["displayName"])))
        if serial is None:
            missing.append(p["displayName"])
        sold_rows.append((serial, p))
    if missing:
        raise SystemExit(f"no Wikipedia serial for: {missing}")
    sold_rows.sort(key=lambda sp: sp[0])

    rows = []
    for serial, p in sold_rows:
        rows.append(
            {
                "seq": serial,
                "player_id": p["id"],
                "player_name": p["displayName"],
                "status": "SOLD",
                "buyer": p["soldTeam"]["shortName"],
                "price_lakh": lakh(p["winningBid"]),
                "base_price_lakh": lakh(p["basePrice"]),
                "origin": "overseas" if p["isOverseas"] else "indian",
                "role": p["role"],
                "capped": "capped" if p["capped"] else "uncapped",
            }
        )
    base_seq = 1000  # unsold pool has no lot order; placed after all sold rows
    for i, p in enumerate(unsold):
        rows.append(
            {
                "seq": base_seq + i,
                "player_id": p["id"],
                "player_name": p["displayName"],
                "status": "UNSOLD",
                "buyer": "",
                "price_lakh": "",
                "base_price_lakh": lakh(p["basePrice"]),
                "origin": "overseas" if p["isOverseas"] else "indian",
                "role": p["role"],
                "capped": "capped" if p["capped"] else "uncapped",
            }
        )
    cols = [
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
    with open(OUT / "sales.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    with open(OUT / "teams.csv", "w", newline="", encoding="utf-8") as f:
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
        for code in TEAMS.values():
            total_slots, os_slots = slots[code]
            w.writerow(
                [
                    code,
                    lakh(purses[code]),
                    25 - total_slots,
                    8 - os_slots,
                    lakh(final[code]["purseRemaining"]),
                ]
            )

    with open(OUT / "team_aliases.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["alias", "team"])
        for name, code in TEAMS.items():
            w.writerow([code, code])
            w.writerow([name, code])

    meta = {
        "year": 2026,
        "row_order_is_lot_order": False,
        "pool_is_shortlist": False,
        "shortlist_scope": "unknown",
        "sources": [
            "sales (sold): iplt20.com /api/bff/auction/2026/sold (official); seq = serial number from Wikipedia 'List of 2026 Indian Premier League personnel changes' sold tables (auction-list order, not true lot order: accelerated rounds and re-entries are not captured)",
            "sales (unsold): iplt20.com /api/bff/auction/2026/unsold (official); lists all 292 registered players not sold, not only those brought to the floor; seq is synthetic (1000+)",
            "teams starting_purse, slots: Wisden IPL 2026 auction explainer; retained_count = 25 - total slots; retained_overseas = 8 - overseas slots",
            "teams published_final_purse: iplt20.com /api/bff/auction/2026/teams (official purseRemaining)",
        ],
        "gaps": [
            "No true lot order available; order-dependent results are estimates.",
            "Unsold file has 292 players, not the 79 the plan expected; the extra are registered players never sold.",
            "The pool (sold plus the unsold feed, 369 players) has not been reconciled with a published shortlist, and its size was not cross-checked against a published count. shortlist_scope is unknown, so P(sold) is P(sold | feed pool), not P(sold | shortlisted).",
        ],
    }
    meta_path = OUT / "meta.json"
    previous = (
        json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    )
    meta = carry_reconciliation(meta, previous)  # see build_shortlist_reconciliation.py
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"sold={len(sold_rows)} unsold={len(unsold)} starting purses={sum(purses.values()):.2f} Cr"
    )


if __name__ == "__main__":
    main()
