"""Hand-built MarketYear values for the market model tests."""

import random

from auction.market.features import (
    Example,
    MarketYear,
    Outcome,
    PlayerRow,
    TeamRow,
)

ROLES = ("All-Rounder", "Batter", "Bowler", "Wicketkeeper")


def player(i, base=100, role="Batter", overseas=False, mega=False):
    return PlayerRow(f"p{i}", base, role, overseas, None, mega)


def teams(n=4, purse=5000, slots=6, overseas_slots=3):
    return tuple(TeamRow(f"T{i}", purse, slots, overseas_slots) for i in range(n))


def year(year, rows, floor=True, mega=False, team_rows=None):
    """rows: iterable of (PlayerRow, sold, price, buyer, on_floor)."""
    examples = tuple(
        Example(p, Outcome(sold, price if sold else None, buyer if sold else None), fl)
        for p, sold, price, buyer, fl in rows
    )
    return MarketYear(year, mega, floor, False, team_rows or teams(), examples)


def multiplier_year(y, n=40, multiplier=2.0, seed=0):
    """All players sell at base * multiplier, bases drawn from a few slabs."""
    rnd = random.Random(seed + y)
    rows = []
    for i in range(n):
        base = rnd.choice((20, 50, 100, 200))
        p = player(f"{y}-{i}", base, rnd.choice(ROLES), rnd.random() < 0.3)
        rows.append((p, True, base * multiplier, f"T{i % 4}", True))
    return year(y, rows)
