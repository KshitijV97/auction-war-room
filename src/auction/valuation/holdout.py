"""Auction dates and the 2026 guard (R6, KTD18, KTD20).

Before the 2026 record exists every check refuses 2026. Once it does, fitting
checks admit 2026 and fold checks still refuse it as a test year.
"""

import json
from datetime import date
from pathlib import Path

from ..backtest.record import ScoringPermission, is_recorded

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


def check_target_year(
    year: int,
    permission: ScoringPermission | None = None,
    record_path: Path | None = None,
) -> None:
    if year != HELD_OUT_YEAR or permission is not None or is_recorded(record_path):
        return
    raise HoldoutError(f"{year} is held out for M4 and cannot be used as a target (R6)")


def check_training_years(years, record_path: Path | None = None) -> None:
    if HELD_OUT_YEAR in set(years) and not is_recorded(record_path):
        raise HoldoutError(
            f"{HELD_OUT_YEAR} is held out for M4 and cannot be used to fit or score (R6)"
        )


def check_price_years(years, record_path: Path | None = None) -> None:
    if HELD_OUT_YEAR in set(years) and not is_recorded(record_path):
        raise HoldoutError(
            f"{HELD_OUT_YEAR} auction prices are held out and cannot fit the FMV rate (R6)"
        )


def check_fold_years(years) -> None:
    """An evaluation fold never tests on 2026, recorded or not."""
    if HELD_OUT_YEAR in set(years):
        raise HoldoutError(
            f"{HELD_OUT_YEAR} was scored once by the backtest and cannot be an evaluation fold"
        )
