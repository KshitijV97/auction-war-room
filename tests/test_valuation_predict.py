"""U7: the value_pool interface (R12, KTD19, KTD20)."""

from datetime import date

import pytest
from valuation_helpers import meta, season, spell

from auction.valuation.baseline import BaselineModel
from auction.valuation.fmv import FmvCurve
from auction.valuation.identity import PoolPlayer
from auction.valuation.model import PlayerInput, ValuationModel
from auction.valuation.predict import (
    Entry,
    choose,
    train_years_for,
    value_entries,
    value_pool,
)

CUT = date(2023, 12, 19)
VERDICT = {
    "verdict": "not usable",
    "fmv_rate": {"model": 5.0, "baseline": 2.0},
}


def _train():
    history = spell("x", "ipl", 10, "2022-04-01", 30)
    return (
        [
            season(
                2023,
                {"x": meta("Batter", False, 30)},
                {"x": 100},
                {"x": 10},
                history,
                cutoff=CUT,
            )
        ],
        history,
    )


def test_not_usable_verdict_serves_baseline_points():
    train, history = _train()
    entries = [Entry("b1", "A Player", "x", "Batter", False, 30)]
    source, rate = choose(VERDICT)
    rows = value_entries(entries, train, history, CUT, 2023, source, rate)
    expected = BaselineModel(train).predict(
        [PlayerInput("x", "Batter", False, 30)], history, CUT, 2023
    )[0]
    assert rows[0].source == "baseline"
    assert rows[0].season_points == pytest.approx(expected.season_points)


def test_usable_verdict_serves_the_model():
    train, history = _train()
    entries = [Entry("b1", "A Player", "x", "Batter", False, 30)]
    source, _ = choose({"verdict": "usable", "fmv_rate": {"model": 5.0}})
    rows = value_entries(
        entries, train, history, CUT, 2023, source, FmvCurve.linear(5.0)
    )
    expected = ValuationModel(train).predict(
        [PlayerInput("x", "Batter", False, 30)], history, CUT, 2023
    )[0]
    assert rows[0].source == "model"
    assert rows[0].season_points == pytest.approx(expected.season_points)


def test_quantiles_are_ordered_and_fmv_scales_the_median():
    train, history = _train()
    entries = [
        Entry("b1", "A Player", "x", "Batter", False, 30),
        Entry("b2", "Unknown", None, "All-Rounder", False, 30),
    ]
    source, curve = choose(VERDICT)
    rows = value_entries(entries, train, history, CUT, 2023, source, curve)
    for row in rows:
        q10, q50, q90 = row.season_points
        assert 0 <= q10 <= q50 <= q90
        f10, f50, f90 = row.fmv_lakh
        assert 0 <= f10 <= f50 <= f90
        assert f50 == pytest.approx(2.0 * q50)
    assert rows[1].no_history is True
    assert rows[0].no_history is False


def test_train_years_leave_out_a_past_pools_own_season():
    assert train_years_for(2023) == (2024, 2025)
    assert train_years_for(2024) == (2023, 2025)
    assert train_years_for(2025) == (2023, 2024)
    assert train_years_for(2026) == (2023, 2024, 2025)
    with pytest.raises(ValueError, match="data/serving/2027.json"):
        train_years_for(2027)  # a future auction states its seasons in its manifest


def test_an_explicit_2027_pool_needs_no_2027_data():
    train, history = _train()
    rows = value_pool(
        2027,
        [PoolPlayer("b1", "Ghost Player", "All-Rounder", False, 30)],
        verdict=VERDICT,
        rows=[],
        train=train,
        history_rows=history,
    )
    assert [row.name for row in rows] == ["Ghost Player"]
    assert rows[0].source == "baseline"


def test_verdict_curve_is_served_over_the_rate():
    verdict = {**VERDICT, "fmv_curve": {"form": "power", "a": 0.0, "b": 2.0}}
    source, curve = choose(verdict)
    assert source == "baseline"
    assert curve.value(3.0) == pytest.approx(9.0)


def test_liquidity_curve_needs_liquidity():
    curve = FmvCurve("power_liquidity", 0.0, 1.0)
    with pytest.raises(ValueError, match="liquidity"):
        curve.value(10.0)
    assert curve.value(10.0, liquidity=3.0) == pytest.approx(30.0)


def test_served_field_picks_the_hybrid():
    curve = {"form": "linear", "a": 0.0, "b": 1.0}
    source, _ = choose({**VERDICT, "served": "hybrid", "fmv_curve": curve})
    assert source == "hybrid"
