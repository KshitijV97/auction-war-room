"""Load a recorded auction (meta.json + three CSVs) into typed state."""

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from .money import MoneyParseError, parse_lakh
from .rules import RuleError, load_rules

_ORIGINS = {
    "overseas": "overseas",
    "foreign": "overseas",
    "indian": "indian",
    "india": "indian",
}


class LoadError(ValueError):
    pass


@dataclass(frozen=True)
class Team:
    code: str
    starting_purse: int | None
    retained_count: int | None
    retained_overseas: int | None
    published_final_purse: int | None
    problems: tuple[str, ...] = ()


@dataclass(frozen=True)
class Sale:
    seq: int
    player_id: str
    player_name: str
    status: str  # "SOLD" or "UNSOLD"
    buyer: str | None  # resolved team code
    buyer_raw: str
    price: int | None
    base_price: int | None
    origin: str | None
    role: str | None
    capped: str | None
    problems: tuple[str, ...] = ()


@dataclass(frozen=True)
class Auction:
    year: int
    row_order_is_lot_order: bool
    sources: tuple[str, ...]
    teams: dict[str, Team]
    sales: tuple[Sale, ...]


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        raise LoadError(f"missing file: {path}")
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _money(
    raw: str | None, label: str, problems: list[str], required: bool = True
) -> int | None:
    raw = (raw or "").strip()
    if not raw:
        if required:
            problems.append(f"missing {label}")
        return None
    try:
        return parse_lakh(raw)
    except MoneyParseError as exc:
        problems.append(f"unparseable {label}: {exc}")
        return None


def _int(raw: str | None) -> int | None:
    try:
        return int((raw or "").strip())
    except ValueError:
        return None


def load_auction(directory: str | Path) -> Auction:
    d = Path(directory)
    meta_path = d / "meta.json"
    if not meta_path.exists():
        raise LoadError(f"missing file: {meta_path}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    year = meta.get("year")
    if not isinstance(year, int):
        raise LoadError("meta.json: missing or invalid year")
    try:
        load_rules(year)
    except RuleError as exc:
        raise LoadError(f"meta.json: unsupported year {year}: {exc}") from exc

    teams: dict[str, Team] = {}
    for row in _read_csv(d / "teams.csv"):
        problems: list[str] = []
        code = row["team"].strip()
        teams[code] = Team(
            code=code,
            starting_purse=_money(
                row.get("starting_purse"), "starting purse", problems
            ),
            retained_count=_int(row.get("retained_count")),
            retained_overseas=_int(row.get("retained_overseas")),
            published_final_purse=_money(
                row.get("published_final_purse"),
                "published final purse",
                problems,
                required=False,
            ),
            problems=tuple(problems),
        )

    aliases = {code.lower(): code for code in teams}
    for row in _read_csv(d / "team_aliases.csv"):
        aliases[row["alias"].strip().lower()] = row["team"].strip()

    raw_rows = _read_csv(d / "sales.csv")
    seq_rows: dict[int, list[int]] = {}
    parsed: list[tuple[int, dict]] = []
    for line, row in enumerate(raw_rows, start=2):
        seq = _int(row.get("seq"))
        if seq is None:
            raise LoadError(f"sales.csv row {line}: missing or invalid seq")
        seq_rows.setdefault(seq, []).append(line)
        parsed.append((seq, row))
    for seq, lines in seq_rows.items():
        if len(lines) > 1:
            raise LoadError(
                f"sales.csv: duplicate seq {seq} at rows {', '.join(map(str, lines))}"
            )

    sales = []
    for seq, row in sorted(parsed, key=lambda p: p[0]):
        problems = []
        status = (row.get("status") or "").strip().upper()
        if status not in ("SOLD", "UNSOLD"):
            problems.append(f"invalid status: {row.get('status')!r}")
        sold = status == "SOLD"

        buyer_raw = (row.get("buyer") or "").strip()
        buyer = None
        if buyer_raw:
            buyer = aliases.get(buyer_raw.lower())
            if buyer is None or buyer not in teams:
                problems.append(f"unknown buyer: {buyer_raw!r}")
                buyer = None
        elif sold:
            problems.append("missing buyer")

        price = _money(row.get("price_lakh"), "price", problems, required=sold)
        base = _money(row.get("base_price_lakh"), "base price", problems)

        origin_raw = (row.get("origin") or "").strip().lower()
        origin = _ORIGINS.get(origin_raw)
        if not origin_raw:
            problems.append("missing origin")
        elif origin is None:
            problems.append(f"unrecognised origin: {origin_raw!r}")

        role = (row.get("role") or "").strip() or None
        capped = (row.get("capped") or "").strip() or None
        if role is None:
            problems.append("missing role")
        if capped is None:
            problems.append("missing capped status")

        name = (row.get("player_name") or "").strip()
        pid = (row.get("player_id") or "").strip()
        if not pid:
            problems.append("missing player_id")
            pid = f"name:{name}"
        sales.append(
            Sale(
                seq,
                pid,
                name,
                status,
                buyer,
                buyer_raw,
                price,
                base,
                origin,
                role,
                capped,
                tuple(problems),
            )
        )

    return Auction(
        year=year,
        row_order_is_lot_order=bool(meta.get("row_order_is_lot_order", False)),
        sources=tuple(meta.get("sources", [])),
        teams=teams,
        sales=tuple(sales),
    )
