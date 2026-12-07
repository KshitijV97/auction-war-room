"""The 2026 backtest metrics: price, buyer, P(sold), season points and FMV delta.

Every function here is pure over the inputs it is handed. ``score_all`` is the
one place that fits and reads outcomes, and the runner calls it only after its
preflight has passed.
"""

import csv
import statistics
from pathlib import Path

import numpy as np

from ..market import buyer, price
from ..market.features import DATA as MARKET_DATA
from ..market.features import MarketYear, load_market_year
from ..market.sold import evaluability
from ..valuation.evaluate import _predict, spearman
from ..valuation.history import load_table
from ..valuation.predict import choose, train_years_for, value_pool
from .record import ScoringPermission

TOP = 10
SEASON_LABELS = ("model", "baseline")


def headline_choices(verdict: dict) -> dict[str, str]:
    """Fix each check's headline predictor from committed verdicts only."""
    source, _ = choose(verdict)
    return {
        "price": "model",
        "buyer": "model",
        "season_points": source,
        "fmv": source,
    }


def price_metrics(predictor, test: MarketYear) -> tuple[int, dict[str, float]]:
    """Band coverage and pinball from ``price.score``, plus both tail shares."""
    n, metrics = price.score(predictor, test)
    rows = test.sold()
    y = np.log([e.outcome.price / e.player.base_price for e in rows])
    q = predictor.log_ratios([e.player for e in rows])
    metrics["below_10"] = float(np.mean(y < q[:, 0]))
    metrics["above_90"] = float(np.mean(y > q[:, 2]))
    return n, metrics


def paired(model_score: tuple[int, dict], baseline_score: tuple[int, dict]) -> dict:
    n, model = model_score
    _, baseline = baseline_score
    return {"rows": n, "model": model, "baseline": baseline}


def score_price(train: list[MarketYear], test: MarketYear) -> dict:
    return paired(
        price_metrics(price.PriceModel(train), test),
        price_metrics(price.PriceBaseline(train), test),
    )


def score_buyer(train: list[MarketYear], test: MarketYear) -> dict:
    return paired(
        buyer.score(buyer.BuyerModel(train), test),
        buyer.score(buyer.UniformBuyer(train), test),
    )


def p_sold_entry(data: dict[int, MarketYear], train_years: tuple[int, ...]) -> dict:
    """P(sold) is never scored here: the test year has no floor list to score on."""
    lacking = [y for y in train_years if not data[y].floor_available]
    if len(lacking) == len(train_years):
        reason = "no training year has a floor list"
    else:
        reason = (
            "the test year has no floor list; training years without one: "
            + ", ".join(map(str, lacking))
        )
    return {
        "status": "not_evaluable",
        "training_evaluability": evaluability(data, train_years),
        "reason": reason,
    }


def season_metrics(predictions: dict, realised: dict[str, int]) -> dict:
    """Rank correlation and 0.1 to 0.9 interval share over every scored player."""
    ids = list(realised)
    medians = [predictions[cid].season_points[1] for cid in ids]
    actual = [realised[cid] for cid in ids]
    inside = [
        predictions[cid].season_points[0]
        <= realised[cid]
        <= predictions[cid].season_points[2]
        for cid in ids
    ]
    return {
        "spearman": spearman(medians, actual),
        "coverage_80": float(np.mean(inside)) if inside else 0.0,
    }


def score_season(
    rows,
    year: int,
    train_years: tuple[int, ...],
    data_dir: Path,
    permission: ScoringPermission,
) -> dict:
    """Score the season exactly as a verdict fold is scored in the valuation."""
    out = {}
    for kind in SEASON_LABELS:
        test, _, by_id = _predict(rows, year, train_years, data_dir, kind, permission)
        realised = {cid: test.targets[cid] for cid in test.players}
        out[kind] = season_metrics(by_id, realised)
        out["players"] = len(realised)
    return out


def _group(deltas: list[dict]) -> dict:
    if not deltas:
        return {
            "rows": 0,
            "median_delta": None,
            "median_abs_delta": None,
            "inside_interval": None,
            "most_overpaid": [],
            "most_underpaid": [],
        }
    values = [d["delta"] for d in deltas]
    ordered = sorted(deltas, key=lambda d: (d["delta"], d["player_id"]))
    return {
        "rows": len(deltas),
        "median_delta": statistics.median(values),
        "median_abs_delta": statistics.median(abs(v) for v in values),
        "inside_interval": sum(d["inside"] for d in deltas) / len(deltas),
        "most_overpaid": list(reversed(ordered[-TOP:])),
        "most_underpaid": ordered[:TOP],
    }


def fmv_delta(value_rows, sales: list[dict]) -> dict:
    """Price minus FMV at the median for sold players, split on the no-history flag."""
    by_player = {str(v.player_id): v for v in value_rows}
    with_history, no_history, missing = [], [], []
    for sale in sales:
        if sale["status"] != "SOLD":
            continue
        player_id = str(sale["player_id"])
        value = by_player.get(player_id)
        if value is None:
            missing.append(player_id)
            continue
        paid = float(sale["price_lakh"])
        low, mid, high = value.fmv_lakh
        entry = {
            "player_id": player_id,
            "name": value.name,
            "price": paid,
            "fmv": mid,
            "delta": paid - mid,
            "inside": low <= paid <= high,
        }
        (no_history if value.no_history else with_history).append(entry)
    return {
        "with_history": _group(with_history),
        "no_history": _group(no_history),
        "missing_valuation": missing,
    }


def read_sales(year: int, data_dir: Path) -> list[dict]:
    with open(data_dir / str(year) / "sales.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def score_all(
    verdict: dict,
    permission: ScoringPermission,
    *,
    year: int = 2026,
    data_dir: Path = MARKET_DATA,
    rows=None,
) -> dict:
    """Fit on the training auctions and score ``year``; the backtest's only scorer."""
    rows = load_table() if rows is None else rows
    train_years = train_years_for(year)
    data = {y: load_market_year(y, data_dir) for y in (*train_years, year)}
    train = [data[y] for y in train_years]
    test = data[year]
    value_rows = value_pool(year, verdict=verdict, rows=rows, data_dir=data_dir)
    return {
        "headline": headline_choices(verdict),
        "price": score_price(train, test),
        "buyer": score_buyer(train, test),
        "p_sold": p_sold_entry(data, train_years),
        "season_points": score_season(rows, year, train_years, data_dir, permission),
        "fmv_delta": fmv_delta(value_rows, read_sales(year, data_dir)),
    }
