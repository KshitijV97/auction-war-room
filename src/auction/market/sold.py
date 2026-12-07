"""P(sold | on the floor), with a base-price-band sale-rate baseline.

Only players brought to the floor are modelled. A year without a floor list is
never filled in from the registered pool (R2).
"""

import numpy as np
from sklearn.linear_model import LogisticRegression

from .features import MarketYear, PlayerRow, capped_usable, player_vector
from .price import BAND_EDGES, MIN_BAND_ROWS, MIN_ROWS, _band

EPS = 1e-6


def evaluability(data: dict[int, MarketYear], years: tuple[int, ...]) -> str:
    """not_evaluable, diagnostic or verdict, from which years have a floor list (KTD5)."""
    usable = {y for y in years if data[y].floor_available}
    if len(usable) < 2:
        return "not_evaluable"
    return "verdict" if {2023, 2024} <= usable else "diagnostic"


def _rows(train: list[MarketYear]):
    rows = [e for y in train if y.floor_available for e in y.examples if e.on_floor]
    if len(rows) < MIN_ROWS:
        raise ValueError(
            f"P(sold) fit needs at least {MIN_ROWS} floor rows, got {len(rows)}"
        )
    labels = np.array([e.outcome.sold for e in rows], dtype=float)
    if labels.min() == labels.max():
        raise ValueError("P(sold) fit needs both sold and unsold floor rows")
    return [e.player for e in rows], labels


class SoldModel:
    def __init__(self, train: list[MarketYear]):
        players, y = _rows(train)
        self.use_capped = capped_usable([t for t in train if t.floor_available])
        x = np.array([player_vector(p, self.use_capped) for p in players])
        self.fit = LogisticRegression(C=1.0, max_iter=1000).fit(x, y)

    def probabilities(
        self, players: list[PlayerRow], on_floor: list[bool]
    ) -> list[float | None]:
        """A probability for each confirmed floor player, None for the rest (R8)."""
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
        bands = np.array([_band(p.base_price) for p in players])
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
            self.rate[_band(p.base_price)] if f else None
            for p, f in zip(players, on_floor)
        ]


def score(predictor, test: MarketYear) -> tuple[int, dict[str, float]]:
    rows = [e for e in test.examples if e.on_floor]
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
