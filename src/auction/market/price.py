"""Price quantiles for a player who sells, with a base-price-band baseline.

The target is log(price / base price) (KTD3); predictions convert back to lakh.
"""

import numpy as np
from sklearn.linear_model import LogisticRegression, QuantileRegressor

from .features import ROLES, MarketYear, PlayerRow, capped_usable, player_vector

TAUS = (0.1, 0.5, 0.9)
MIN_ROWS = 30
BAND_EDGES = (30, 75, 150)  # lakh: <=30, 31-75, 76-150, >150
MIN_BAND_ROWS = 5


def band(base_price: int) -> int:
    return sum(base_price > e for e in BAND_EDGES)


def _training_rows(train: list[MarketYear]):
    rows = [e for y in train for e in y.sold()]
    if len(rows) < MIN_ROWS:
        raise ValueError(
            f"price fit needs at least {MIN_ROWS} sold rows, got {len(rows)}"
        )
    players = [e.player for e in rows]
    y = np.log([e.outcome.price / e.player.base_price for e in rows])
    return players, y


def _finish(raw: np.ndarray) -> np.ndarray:
    """Order the quantiles and keep the ratio at or above 1 (price at or above base)."""
    return np.maximum(np.sort(raw, axis=1), 0.0)


class PriceModel:
    def __init__(self, train: list[MarketYear]):
        players, y = _training_rows(train)
        self.use_capped = capped_usable(train)
        x = self._x(players)
        self.fits = [
            QuantileRegressor(quantile=t, alpha=0.001, solver="highs").fit(x, y)
            for t in TAUS
        ]

    def _x(self, players: list[PlayerRow]) -> np.ndarray:
        return np.array([player_vector(p, self.use_capped) for p in players])

    def log_ratios(self, players: list[PlayerRow]) -> np.ndarray:
        x = self._x(players)
        return _finish(np.column_stack([f.predict(x) for f in self.fits]))

    def price_quantiles(self, players: list[PlayerRow]) -> np.ndarray:
        base = np.array([p.base_price for p in players])[:, None]
        return base * np.exp(self.log_ratios(players))


class PriceBaseline:
    """Empirical ratio quantiles within base-price bands."""

    def __init__(self, train: list[MarketYear]):
        players, y = _training_rows(train)
        bands = np.array([band(p.base_price) for p in players])
        overall = np.quantile(y, TAUS)
        self.by_band = {
            b: (
                np.quantile(y[bands == b], TAUS)
                if (bands == b).sum() >= MIN_BAND_ROWS
                else overall
            )
            for b in range(len(BAND_EDGES) + 1)
        }

    def log_ratios(self, players: list[PlayerRow]) -> np.ndarray:
        return _finish(np.array([self.by_band[band(p.base_price)] for p in players]))

    def price_quantiles(self, players: list[PlayerRow]) -> np.ndarray:
        base = np.array([p.base_price for p in players])[:, None]
        return base * np.exp(self.log_ratios(players))


def _hurdle_vector(p: PlayerRow) -> list[float]:
    """Band indicators in place of log base price, so no straight line in base."""
    b = band(p.base_price)
    row = [float(b == k) for k in range(1, len(BAND_EDGES) + 1)]
    row += [float(p.overseas), float(p.mega)]
    return row + [float(p.role == r) for r in ROLES]


class HurdlePrice:
    """Two parts: the chance a player sells at base, then the multiple above it.

    Most sold players go at exactly base price, so the target has a point mass
    at zero. Quantile ``t`` is zero when P(at base) >= t; otherwise it is the
    ``(t - p) / (1 - p)`` quantile of the above-base ratios in the player's band.
    """

    def __init__(self, train: list[MarketYear]):
        players, y = _training_rows(train)
        at_base = y <= 0.0
        self.share = float(at_base.mean())
        self.fit = None
        if 0 < at_base.sum() < len(at_base):
            x = np.array([_hurdle_vector(p) for p in players])
            self.fit = LogisticRegression(max_iter=1000).fit(x, at_base)
        bands = np.array([band(p.base_price) for p in players])
        above = y[~at_base]
        self.above = {
            b: (
                y[~at_base & (bands == b)]
                if (~at_base & (bands == b)).sum() >= MIN_BAND_ROWS
                else above
            )
            for b in range(len(BAND_EDGES) + 1)
        }

    def p_at_base(self, players: list[PlayerRow]) -> np.ndarray:
        if self.fit is None:
            return np.full(len(players), self.share)
        x = np.array([_hurdle_vector(p) for p in players])
        return self.fit.predict_proba(x)[:, list(self.fit.classes_).index(True)]

    def log_ratios(self, players: list[PlayerRow]) -> np.ndarray:
        p0 = self.p_at_base(players)
        out = np.zeros((len(players), len(TAUS)))
        for i, player in enumerate(players):
            above = self.above[band(player.base_price)]
            for j, tau in enumerate(TAUS):
                if p0[i] < tau and len(above):
                    out[i, j] = np.quantile(above, (tau - p0[i]) / (1 - p0[i]))
        return _finish(out)

    def price_quantiles(self, players: list[PlayerRow]) -> np.ndarray:
        base = np.array([p.base_price for p in players])[:, None]
        return base * np.exp(self.log_ratios(players))


def pinball(y: np.ndarray, q: np.ndarray) -> float:
    """Mean pinball loss over rows and the three quantiles, in log-ratio units."""
    taus = np.array(TAUS)
    diff = y[:, None] - q
    return float(np.mean(np.maximum(taus * diff, (taus - 1) * diff)))


def score(predictor, test: MarketYear) -> tuple[int, dict[str, float]]:
    rows = test.sold()
    players = [e.player for e in rows]
    y = np.log([e.outcome.price / e.player.base_price for e in rows])
    q = predictor.log_ratios(players)
    coverage = float(np.mean((y >= q[:, 0]) & (y <= q[:, 2])))
    return len(rows), {"pinball": pinball(y, q), "coverage_80": coverage}
