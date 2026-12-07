"""U7: the reproducible valuation report and verdict (R17, R18)."""

import json

from auction.valuation.evaluate import SeasonScore
from auction.valuation.report import ValuationReport, render, verdict_json


def _report():
    folds = (
        SeasonScore(2023, 228, 0.503, 0.453, 0.366, 3.602, 4.158, 0.171),
        SeasonScore(2024, 220, 0.491, 0.505, 0.176, 3.567, 4.145, 0.182),
        SeasonScore(2025, 226, 0.649, 0.610, 0.376, 3.601, 3.602, 0.150),
    )
    return ValuationReport(
        competitions={
            "ipl": {"name": "Indian Premier League", "matches": 487, "rows": 11277}
        },
        match_rates={2023: (68, 80), 2024: (49, 72), 2025: (126, 182), 2026: (42, 77)},
        unmatched={
            2023: ("Wanindu Hasaranga",),
            2024: (),
            2025: (),
            2026: (),
        },
        strength={"ipl": 1.0, "sma": 0.9},
        folds=folds,
        verdict="not usable",
        rates={"model": 0.627, "baseline": 0.998},
        diagnostic={"model": 1.063, "baseline": 1.697},
    )


def test_rendering_is_byte_for_byte_reproducible():
    assert render(_report()) == render(_report())


def test_report_contains_every_unmatched_player():
    text = render(_report())
    assert "Wanindu Hasaranga" in text
    assert "2023" in text


def test_report_states_the_verdict_and_the_fallback():
    text = render(_report())
    assert "not usable" in text
    assert "**Served**: the baseline" in text


def test_verdict_json_carries_the_verdict_folds_and_rates():
    payload = json.loads(verdict_json(_report()))
    assert payload["verdict"] == "not usable"
    assert [fold["year"] for fold in payload["folds"]] == [2023, 2024, 2025]
    assert payload["fmv_rate"] == {"baseline": 0.998, "model": 0.627}
    assert payload["diagnostic_2025"] == {"baseline": 1.697, "model": 1.063}


def test_fmv_curve_section_and_verdict_fields():
    from dataclasses import replace

    from auction.valuation.evaluate import FmvSelection
    from auction.valuation.fmv import FmvCurve

    errors = {"linear": 1.2, "power": 1.1, "power_liquidity": 1.0}
    fmv = FmvSelection(
        {2023: errors, 2024: errors},
        errors,
        "power_liquidity",
        FmvCurve("power_liquidity", -4.5, 0.8),
    )
    report = replace(_report(), fmv=fmv)
    text = render(report)
    assert "## FMV curve" in text
    assert "Chosen: **power_liquidity**" in text
    assert "does not price stars above the flat rate" in text
    payload = json.loads(verdict_json(report))
    assert payload["fmv_curve"] == {"form": "power_liquidity", "a": -4.5, "b": 0.8}
    assert payload["fmv_curve_folds"]["2024"]["linear"] == 1.2


def test_served_source_follows_model_then_hybrid():
    from auction.valuation.evaluate import decide_served

    assert decide_served("usable", [(0.1, 0.9)]) == "model"
    assert decide_served("not usable", [(0.6, 0.5), (0.7, 0.6)]) == "hybrid"
    assert decide_served("not usable", [(0.6, 0.5), (0.5, 0.6)]) == "baseline"


def test_verdict_json_names_the_served_source():
    payload = json.loads(verdict_json(_report()))
    assert payload["served"] == "baseline"
