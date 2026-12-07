"""Auction dates and the 2026 guard (R6, KTD18, KTD20)."""

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATES = ROOT / "data" / "valuation" / "auction_dates.json"
HELD_OUT_YEAR = 2026


class HoldoutError(ValueError):
    pass


def auction_dates(path: Path = DATES) -> dict[int, date]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {int(year): date.fromisoformat(entry["date"]) for year, entry in raw.items()}


def auction_date(year: int, path: Path = DATES) -> date:
    dates = auction_dates(path)
    if year not in dates:
        raise ValueError(f"no auction date recorded for {year}")
    return dates[year]


def check_target_year(year: int) -> None:
    if year == HELD_OUT_YEAR:
        raise HoldoutError(
            f"{year} is held out for M4 and cannot be used as a target (R6)"
        )


def check_training_years(years) -> None:
    if HELD_OUT_YEAR in set(years):
        raise HoldoutError(
            f"{HELD_OUT_YEAR} is held out for M4 and cannot be used to fit or score (R6)"
        )


def check_price_years(years) -> None:
    if HELD_OUT_YEAR in set(years):
        raise HoldoutError(
            f"{HELD_OUT_YEAR} auction prices are held out and cannot fit the FMV rate (R6)"
        )
