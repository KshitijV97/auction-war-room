"""Reconcile each year's feed pool with the official auction list, player by player.

    uv run --with pdfplumber python scripts/build_shortlist_reconciliation.py

Reads the official list PDF in ``data/raw/<year>/iplt20_auction_list.pdf``
and writes ``data/<year>/shortlist_reconciliation.csv``, then marks the year
reconciled in its meta.json with the source pinned by SHA-256.

A list row matches a feed row automatically only when the normalised name,
nationality, reserve price and date of birth all agree; the feed's ``age``
is the player's age on the feed's fetch date, so the list date of birth is
aged to that date and allowed one year of slack. Everything else is decided
in ``DECISIONS`` below with a reason, or left unmatched: a list row with no
feed row is ``missing_from_feed`` and a feed row with no list row is
``extra_in_feed``. Neither is scored.
"""

import csv
import hashlib
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RETRIEVED = "2026-12-07"
FEED_AGE_DATE = date(2026, 11, 20)  # the feed's lastUpdatedAt

SOURCES = {
    2023: (
        "https://www.iplt20.com/cms/files/jot2qw8s50z1/i84JgHWTXB1sBKJnnYTJQ/ae2c10e65b6b601f4f065e0aed45deec/TATA_IPL_2023_Player_Auction_List.pdf",
        "https://www.iplt20.com/news/3852/tata-ipl-2023-player-auction-list-announced",
    ),
    2024: (
        "https://www.iplt20.com/cms/files/jot2qw8s50z1/4uWL0ZpUcDe51UAfaVq45m/44a89146cc35057b6e4cd1349761a012/IPL_2024_Auction_List_Nov_12.pdf",
        "https://www.iplt20.com/news/article/ipl-2024-player-auction-list-announced",
    ),
    2025: (
        "https://www.iplt20.com/cms/files/jot2qw8s50z1/6E2lO7kLr5D84oVOWK5ObY/528abc7f4c308e5454e22988a2081107/IPL_2025_Auction_List_Nov_19.pdf",
        "https://www.iplt20.com/news/article/tata-ipl-2025-player-auction-list-announced",
    ),
    2026: (
        "https://www.iplt20.com/cms/files/jot2qw8s50z1/6I7aEzrceYYpeUVi2qZm3/ce1814c9d6d5b2a8e112f45202804884/TATA-IPL-2026-Auction-List-8.12.25.pdf",
        "https://www.iplt20.com/news/4248/tata-ipl-2026-player-auction-list-announced",
    ),
}

SHASHANK = (
    "Two Shashank Singhs are on the list. The feed's sold id carries the younger "
    "player's age (22), but Punjab Kings' purchase was widely reported as the "
    "1991-born Chhattisgarh player, so neither row's outcome is attributed."
)
# list serial number -> (feed player_id, status, reason)
DECISIONS = {
    2024: {
        "103": (
            "106",
            "matched",
            (
                "List date of birth 10/04/1984 is a typo for 1994; name, nationality, "
                "reserve and feed age agree."
            ),
        ),
        "175": ("59919", "excluded", SHASHANK),
        "237": ("190", "excluded", SHASHANK),
    },
    2025: {
        "57": (
            "265",
            "matched",
            (
                "Feed age 27 disagrees with the list date of birth (25). The only Abdul "
                "Samad in both sources; nationality and reserve agree."
            ),
        ),
        "306": (
            "196",
            "matched",
            (
                "The PDF row merges the name and country cells; date of birth, reserve "
                "and feed age agree."
            ),
        ),
        "389": (
            "60062",
            "matched",
            (
                "The list gives USA; the feed marks him Indian, so the overseas feature "
                "uses the feed value. Date of birth and reserve agree."
            ),
        ),
    },
    2026: {
        "109": (
            "58122",
            "matched",
            (
                "Feed profile age 29 disagrees with the list date of birth (22). The only "
                "Ankit Kumar in both sources; nationality and reserve agree."
            ),
        ),
    },
}


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z ]", " ", text.lower()).split())


def age_on(dob: str, day: date) -> int:
    d, m, y = map(int, dob.split("/"))
    return day.year - y - ((day.month, day.day) < (m, d))


def list_rows(year: int) -> list[dict]:
    import pdfplumber

    rows = []
    with pdfplumber.open(DATA / "raw" / str(year) / "iplt20_auction_list.pdf") as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for r in table:
                    if not (r and r[0] and r[0].strip().isdigit()):
                        continue
                    r = [(c or "").replace("\n", " ").strip() for c in r]
                    reserve = r[19] if year == 2026 else r[20]
                    rows.append(
                        {
                            "sr": r[0],
                            "name": " ".join(p for p in (r[3], r[4]) if p),
                            "country": r[5],
                            "dob": r[7],
                            "reserve": reserve,
                        }
                    )
    return rows


def feed_rows(year: int) -> dict[str, dict]:
    with open(DATA / str(year) / "sales.csv", newline="", encoding="utf-8") as f:
        sales = {r["player_id"]: r for r in csv.DictReader(f)}
    ages = {}
    for kind in ("sold", "unsold"):
        raw = json.loads(
            (DATA / "raw" / str(year) / f"iplt20_api_{kind}.json").read_text(
                encoding="utf-8"
            )
        )
        ages |= {p["id"]: p.get("age") for p in raw["data"]["players"]}
    return {pid: row | {"age": ages.get(pid)} for pid, row in sales.items()}


def agrees(entry: dict, feed: dict) -> bool:
    reserve = entry["reserve"] and str(int(float(entry["reserve"])))
    same_origin = (entry["country"] == "India") == (feed["origin"] == "indian")
    same_age = (
        not entry["dob"]
        or feed["age"] is None
        or abs(age_on(entry["dob"], FEED_AGE_DATE) - feed["age"]) <= 1
    )
    return reserve == feed["base_price_lakh"] and same_origin and same_age


def reconcile(year: int) -> list[tuple[str, str, str, str, str]]:
    entries, feed = list_rows(year), feed_rows(year)
    decided = DECISIONS.get(year, {})
    by_name: dict[str, list[dict]] = {}
    for row in feed.values():
        by_name.setdefault(norm(row["player_name"]), []).append(row)
    used = {pid for pid, _, _ in decided.values()}
    out = []
    for e in entries:
        if e["sr"] in decided:
            pid, status, note = decided[e["sr"]]
            out.append((pid, e["sr"], e["name"], status, note))
            continue
        cands = [
            f
            for f in by_name.get(norm(e["name"]), [])
            if f["player_id"] not in used and agrees(e, f)
        ]
        if len(cands) == 1:
            used.add(cands[0]["player_id"])
            out.append((cands[0]["player_id"], e["sr"], e["name"], "matched", ""))
        elif len(cands) > 1:
            out.append(("", e["sr"], e["name"], "ambiguous", "several feed rows agree"))
        else:
            out.append(
                (
                    "",
                    e["sr"],
                    e["name"],
                    "missing_from_feed",
                    "No feed row with this name, nationality, reserve and date of birth.",
                )
            )
    matched = {
        norm(name): (pid, sr) for pid, sr, name, status, _ in out if status == "matched"
    }
    for i, (pid, sr, name, status, note) in enumerate(out):
        if status == "missing_from_feed" and norm(name) in matched:
            other_pid, other_sr = matched[norm(name)]
            out[i] = (
                pid,
                sr,
                name,
                status,
                (
                    f"A second list player named {name}. The feed keeps one {name} "
                    f"(id {other_pid}), whose date of birth matches list row {other_sr}."
                ),
            )
    for pid, row in feed.items():
        if pid not in used:
            out.append(
                (
                    pid,
                    "",
                    row["player_name"],
                    "extra_in_feed",
                    f"In the feed as {row['status']} but on no list row with this name.",
                )
            )
    return out


def write(year: int) -> dict[str, int]:
    from auction.market.population import RECONCILIATION_COLUMNS, RECONCILIATION_FILE

    rows = reconcile(year)
    directory = DATA / str(year)
    with open(directory / RECONCILIATION_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(RECONCILIATION_COLUMNS)
        w.writerows(rows)
    pdf = DATA / "raw" / str(year) / "iplt20_auction_list.pdf"
    url, announcement = SOURCES[year]
    meta_path = directory / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    counts = {s: sum(r[3] == s for r in rows) for s in sorted({r[3] for r in rows})}
    meta["pool_is_shortlist"] = "ambiguous" not in counts
    meta["shortlist_scope"] = "reconciled" if meta["pool_is_shortlist"] else "unknown"
    meta["shortlist_source"] = {
        "url": url,
        "announcement": announcement,
        "retrieved": RETRIEVED,
        "path": f"raw/{year}/iplt20_auction_list.pdf",
        "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "counts": counts,
    }
    meta["gaps"] = [g for g in meta["gaps"] if "shortlist" not in g.lower()]
    meta["gaps"].append(
        "The pool is reconciled player by player with the official auction list "
        f"(shortlist_reconciliation.csv: {', '.join(f'{v} {k}' for k, v in counts.items())}). "
        "P(sold) is P(sold | shortlisted), scored on matched rows only."
    )
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return counts


def main() -> None:
    for year in SOURCES:
        print(year, write(year))


if __name__ == "__main__":
    main()
