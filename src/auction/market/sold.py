"""P(sold), with a base-price-band sale-rate baseline.

A year with a floor list conditions on players brought to the floor. A year
without one conditions on its reconciled shortlist (P(sold | shortlisted), matched
rows only), else on the official feed pool (P(sold | feed pool)) when the
shortlist is unknown. See population.py. A year with no scope is left out.
Years with different scopes are never mixed in one fit; the most specific
scope present wins.
"""

import numpy as np
from sklearn.linear_model import LogisticRegression

from .features import MarketYear, PlayerRow, capped_usable, player_vector
from .price import BAND_EDGES, MIN_BAND_ROWS, MIN_ROWS, band

EPS = 1e-6


SCOPE_ORDER = ("floor", "shortlist", "feed_pool")


def scope(data: dict[int, MarketYear], years: tuple[int, ...]) -> str | None:
    """The most specific scope any of these years has: floor, shortlist, then feed pool."""
    scopes = {data[y].p_sold_scope for y in years}
    return next((s for s in SCOPE_ORDER if s in scopes), None)


def usable_years(
    data: dict[int, MarketYear], years: tuple[int, ...]
) -> tuple[int, ...]:
    chosen = scope(data, years)
    return tuple(y for y in years if chosen and data[y].p_sold_scope == chosen)


def evaluability(data: dict[int, MarketYear], years: tuple[int, ...]) -> str:
    """not_evaluable, diagnostic or verdict, from which years can be scored (KTD5, F5)."""
    usable = set(usable_years(data, years))
    if len(usable) < 2:
        return "not_evaluable"
    return "verdict" if {2023, 2024} <= usable else "diagnostic"


def _rows(train: list[MarketYear]):
    years = {y.year: y for y in train}
    keep = set(usable_years(years, tuple(years)))
    rows = [e for y in train if y.year in keep for e in y.p_sold_rows()]
    if len(rows) < MIN_ROWS:
        raise ValueError(
            f"P(sold) fit needs at least {MIN_ROWS} in-scope rows, got {len(rows)}"
        )
    labels = np.array([e.outcome.sold for e in rows], dtype=float)
    if labels.min() == labels.max():
        raise ValueError("P(sold) fit needs both sold and unsold rows")
    return [e.player for e in rows], labels


class SoldModel:
    def __init__(self, train: list[MarketYear]):
        players, y = _rows(train)
        self.use_capped = capped_usable([t for t in train if t.p_sold_scope])
        x = np.array([player_vector(p, self.use_capped) for p in players])
        self.fit = LogisticRegression(C=1.0, max_iter=1000).fit(x, y)

    def probabilities(
        self, players: list[PlayerRow], on_floor: list[bool]
    ) -> list[float | None]:
        """A probability for each player marked in scope, None for the rest (R8)."""
        out: list[float | None] = [None] * len(players)
        idx = [i for i, f in enumerate(on_floor) if f]
        if idx:
            x = np.array([player_vector(players[i], self.use_capped) for i in idx])
            for i, p in zip(idx, self.fit.predict_proba(x)[:, 1]):
                out[i] = float(p)
        return out


class SoldBaseline:
    def __init__(self, train: list[MarketYear]):
        players, y = _rows(train)
        bands = np.array([band(p.base_price) for p in players])
        overall = float(y.mean())
        self.rate = {
            b: float(y[bands == b].mean())
            if (bands == b).sum() >= MIN_BAND_ROWS
            else overall
            for b in range(len(BAND_EDGES) + 1)
        }

    def probabilities(
        self, players: list[PlayerRow], on_floor: list[bool]
    ) -> list[float | None]:
        return [
            self.rate[band(p.base_price)] if f else None
            for p, f in zip(players, on_floor)
        ]


def score(predictor, test: MarketYear) -> tuple[int, dict[str, float]]:
    rows = test.p_sold_rows()
    p = np.clip(
        np.array(
            predictor.probabilities([e.player for e in rows], [True] * len(rows)),
            dtype=float,
        ),
        EPS,
        1 - EPS,
    )
    y = np.array([e.outcome.sold for e in rows], dtype=float)
    return len(rows), {
        "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        "brier": float(np.mean((p - y) ** 2)),
    }
