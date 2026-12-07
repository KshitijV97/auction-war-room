import pytest
from market_helpers import copy_year, player, teams

from auction.market.evaluate import HoldoutError
from auction.market.predict import predict

PLAYERS = [
    player(1, 200, "Batter", True),
    player(2, 100, "Bowler", False),
    player(3, 30, "All-Rounder", False),
]


def test_all_three_predictions_come_back_per_player():
    out = predict(PLAYERS, [False] * 3, teams(10, purse=4000))
    assert [p.player_id for p in out] == ["p1", "p2", "p3"]
    for p in out:
        q10, q50, q90 = p.price_lakh
        assert q10 <= q50 <= q90
        assert sum(p.buyer.values()) == pytest.approx(1.0)


def test_p_sold_is_given_for_in_scope_players_only_and_names_its_population():
    out = predict(PLAYERS, [True, False, False], teams(10))
    assert 0.0 < out[0].p_sold < 1.0
    assert out[0].p_sold_scope == "shortlist"  # every committed year is reconciled
    assert out[1].p_sold is None and out[2].p_sold is None
    assert out[1].p_sold_scope is None
    assert out[1].price_lakh and out[1].buyer


def test_served_p_sold_follows_its_verdict():
    from auction.market.predict import chosen_sold
    from auction.market.sold import SoldModel

    assert chosen_sold() is SoldModel  # the market report's P(sold) verdict


def test_a_2027_shaped_pool_is_accepted_with_no_year_specific_input():
    pool = [player(i, 50, "Bowler", i % 2 == 0) for i in range(5)]
    assert len(predict(pool, [False] * 5, teams(10, purse=13000))) == 5


def test_2026_as_a_training_year_is_refused():
    with pytest.raises(HoldoutError, match="R3"):
        predict(PLAYERS, [False] * 3, teams(10), train_years=(2023, 2026))


def test_p_sold_only_for_confirmed_floor_players_when_floor_lists_exist(tmp_path):
    import json

    for y in (2023, 2024):
        d = tmp_path / str(y)
        copy_year(y, tmp_path)
        meta = json.loads((d / "meta.json").read_text())
        meta["floor_available"] = True
        (d / "meta.json").write_text(json.dumps(meta))
        ids = [
            line.split(",")[1]
            for line in (d / "sales.csv").read_text().splitlines()[1:]
        ]
        (d / "floor.csv").write_text("player_id\n" + "\n".join(ids[:200]) + "\n")
    out = predict(
        PLAYERS,
        [True, False, False],
        teams(10),
        train_years=(2023, 2024),
        data_dir=tmp_path,
    )
    assert out[0].p_sold is not None and 0 < out[0].p_sold <= 1
    assert out[1].p_sold is None and out[2].p_sold is None


def test_price_follows_the_verdict(monkeypatch, tmp_path):
    from auction.market import predict as module
    from auction.market import price

    calls = []

    def fake_beats(results, metric):
        calls.append(metric)
        return False

    monkeypatch.setattr(module, "beats_baseline", fake_beats)
    module.chosen_price.cache_clear()
    try:
        assert module.chosen_price() is price.PriceBaseline
        assert calls == ["pinball"]  # one candidate since the hurdle model went (F3)
        monkeypatch.setattr(module, "beats_baseline", lambda r, m: True)
        module.chosen_price.cache_clear()
        assert module.chosen_price() is price.PriceModel
    finally:
        module.chosen_price.cache_clear()


def test_missing_verdict_years_fall_back_to_the_baseline(tmp_path):
    from auction.market import predict as module
    from auction.market import price

    assert module.chosen_price(tmp_path) is price.PriceBaseline


def test_served_predictors_match_the_committed_report():
    """F3: what predict() serves must be what the committed report says M5 uses."""
    from pathlib import Path

    from auction.market import predict as module
    from auction.market import price
    from auction.market.sold import SoldModel

    report = (
        Path(__file__).parent.parent / "reports" / "market-model-baseline.md"
    ).read_text(encoding="utf-8")
    served_price = {
        "the base-price-band baseline": price.PriceBaseline,
        "the linear quantile model": price.PriceModel,
    }
    line = next(
        row for row in report.splitlines() if "**Price quantiles used by M5**" in row
    )
    named = line.split(": ", 1)[1].rstrip(".")
    assert module.chosen_price() is served_price[named]
    p_sold_usable = "- **P(sold | shortlisted)**: usable by M5." in report
    assert (module.chosen_sold() is SoldModel) == p_sold_usable
