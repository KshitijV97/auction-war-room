"""The website export must parse the committed reports and keep the verdicts' meaning."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_site_results.py"
spec = importlib.util.spec_from_file_location("export_site_results", SCRIPT)
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


def test_export_matches_committed_reports():
    data = export.build()
    status = {v["name"]: v["status"] for v in data["market_verdicts"]}
    assert status["Buyer"] == "usable"
    assert status["Price quantiles"] == "baseline"
    assert (
        status["P(sold | shortlisted)"] == "usable"
    )  # the label carries the population
    assert [m["key"] for m in data["market_models"]] == ["price", "buyer"]
    for model in data["market_models"]:
        assert [f["year"] for f in model["folds"]] == [2023, 2024, 2025]
        assert model["folds"][2]["diagnostic"] is True
    assert data["replay"]["Sales replayed"] == "369"
    assert data["valuation"]["verdict"] == "not usable"


def test_export_lists_every_sold_player():
    auctions = export.build()["auctions"]
    assert {y: len(a["players"]) for y, a in auctions.items()} == {
        "2023": 80,
        "2024": 72,
        "2025": 182,
        "2026": 77,
    }
    assert {p["role"] for a in auctions.values() for p in a["players"]} == {
        "Batter",
        "Bowler",
        "All-Rounder",
        "Wicketkeeper",
    }
    assert {p["origin"] for a in auctions.values() for p in a["players"]} == {
        "indian",
        "overseas",
    }


def test_every_sold_player_has_an_ordered_price_band():
    data = export.build()
    assert data["band_model"]
    assert data["band_method"].startswith(("Baseline band", "Model band"))
    for year, auction in data["auctions"].items():
        assert auction["band_trained_on"]
        assert int(year) not in auction["band_trained_on"]
        for p in auction["players"]:
            q10, q50, q90 = p["band"]
            assert p["base"] <= q10 <= q50 <= q90
