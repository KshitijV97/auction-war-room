import numpy as np
import pytest
from market_helpers import multiplier_year, player, year
from valuation_helpers import prediction

from auction.backtest import score
from auction.market.price import PriceBaseline
from auction.valuation.predict import ValueRow


class Fixed:
    """A price predictor that returns the same log-ratio quantiles for everyone."""

    def __init__(self, q10, q50, q90):
        self.q = (q10, q50, q90)

    def log_ratios(self, players):
        return np.tile(np.array(self.q), (len(players), 1))


def sold_year(ratio, n=4, y=2026):
    rows = [(player(i, 100), True, int(100 * ratio), "T0", True) for i in range(n)]
    return year(y, rows)


def test_prices_at_the_predicted_median_cover_fully_with_no_tails_and_no_loss():
    mid = float(np.log(2.0))
    n, m = score.price_metrics(Fixed(mid, mid, mid), sold_year(2.0))
    assert n == 4
    assert m["coverage_80"] == 1.0
    assert m["below_10"] == 0.0 and m["above_90"] == 0.0
    assert m["pinball"] == pytest.approx(0.0)


def test_prices_above_q90_fill_the_upper_tail_and_leave_no_coverage():
    _, m = score.price_metrics(Fixed(0.1, 0.2, 0.3), sold_year(3.0))
    assert m["above_90"] == 1.0
    assert m["coverage_80"] == 0.0
    assert m["below_10"] == 0.0


def test_prices_below_q10_fill_the_lower_tail():
    _, m = score.price_metrics(Fixed(0.5, 0.6, 0.7), sold_year(1.0))
    assert m["below_10"] == 1.0
    assert m["coverage_80"] == 0.0


def test_score_price_pairs_model_and_baseline_with_one_row_count():
    train = [multiplier_year(2023), multiplier_year(2024)]
    test = multiplier_year(2025, n=20)
    out = score.score_price(train, test)
    assert out["rows"] == 20
    assert set(out["model"]) == {"pinball", "coverage_80", "below_10", "above_90"}
    _, baseline = score.price_metrics(PriceBaseline(train), test)
    assert out["baseline"] == pytest.approx(baseline)


def test_buyer_score_matches_the_market_scorer():
    from auction.market import buyer

    train = [multiplier_year(2023), multiplier_year(2024)]
    test = multiplier_year(2025, n=20)
    out = score.score_buyer(train, test)
    n, expected = buyer.score(buyer.UniformBuyer(), test)
    assert out["rows"] == n
    assert out["baseline"] == pytest.approx(expected)
    assert set(out["model"]) == {"log_loss", "top3_hit"}


def test_p_sold_is_not_evaluable_when_no_training_year_has_a_floor_list():
    data = {
        2023: year(2023, [], floor=False),
        2024: year(2024, [], floor=False),
    }
    entry = score.p_sold_entry(data, (2023, 2024))
    assert entry["status"] == "not_evaluable"
    assert "no training year has a floor list" in entry["reason"]


def test_p_sold_reason_changes_if_a_training_floor_list_appears():
    data = {2023: year(2023, [], floor=True), 2024: year(2024, [], floor=False)}
    reason = score.p_sold_entry(data, (2023, 2024))["reason"]
    assert "2024" in reason and "floor list" in reason


def value_row(player_id, mid, no_history, name="N"):
    return ValueRow(
        player_id,
        name,
        None,
        0.0,
        0.0,
        (0, 0, 0),
        (mid / 2, mid, mid * 2),
        no_history,
        "baseline",
    )


def sale(player_id, status, price):
    return {"player_id": player_id, "status": status, "price_lakh": price}


def test_fmv_delta_splits_history_and_no_history_and_never_pools():
    values = [value_row("1", 200, False), value_row("2", 100, True)]
    sales = [sale("1", "SOLD", "300"), sale("2", "SOLD", "50")]
    out = score.fmv_delta(values, sales)
    assert out["with_history"]["median_delta"] == 100
    assert out["no_history"]["median_delta"] == -50
    assert out["with_history"]["rows"] == out["no_history"]["rows"] == 1


def test_fmv_delta_interval_share_and_extremes():
    values = [value_row(str(i), 100, False, f"p{i}") for i in range(3)]
    sales = [
        sale("0", "SOLD", "100"),
        sale("1", "SOLD", "500"),
        sale("2", "SOLD", "20"),
    ]
    group = score.fmv_delta(values, sales)["with_history"]
    assert group["inside_interval"] == pytest.approx(1 / 3)  # 50 <= price <= 200
    assert group["median_abs_delta"] == 80
    assert group["most_overpaid"][0]["name"] == "p1"
    assert group["most_underpaid"][0]["name"] == "p2"


def test_unsold_players_are_left_out_of_the_fmv_figures():
    values = [value_row("1", 100, False)]
    out = score.fmv_delta(values, [sale("1", "UNSOLD", "")])
    assert out["with_history"]["rows"] == 0
    assert out["missing_valuation"] == []


def test_a_sold_player_with_no_valuation_row_is_counted_as_missing():
    out = score.fmv_delta([value_row("1", 100, False)], [sale("9", "SOLD", "70")])
    assert out["missing_valuation"] == ["9"]
    assert out["with_history"]["rows"] == 0


def test_headline_follows_the_committed_verdict():
    baseline = score.headline_choices(
        {"verdict": "not usable", "fmv_rate": {"baseline": 1.0}}
    )
    model = score.headline_choices({"verdict": "usable", "fmv_rate": {"model": 1.0}})
    assert baseline["season_points"] == baseline["fmv"] == "baseline"
    assert model["season_points"] == model["fmv"] == "model"
    assert baseline["price"] == baseline["buyer"] == "model"


def test_season_metrics_rank_and_interval_share():
    preds = {
        "a": prediction("a", q=(0, 10, 20)),
        "b": prediction("b", q=(0, 20, 30)),
        "c": prediction("c", q=(0, 30, 40)),
    }
    out = score.season_metrics(preds, {"a": 5, "b": 25, "c": 100})
    assert out["spearman"] == pytest.approx(1.0)
    assert out["coverage_80"] == pytest.approx(2 / 3)


def test_the_real_scorer_runs_on_a_past_auction(tmp_path):
    """Smoke test on 2025, which is not held out; never exercises 2026."""
    import json

    from auction.backtest.record import issue_permission
    from auction.valuation.predict import VERDICT

    verdict = json.loads(VERDICT.read_text(encoding="utf-8"))
    out = score.score_all(verdict, issue_permission(tmp_path / "none.json"), year=2025)
    assert out["price"]["rows"] > 0 and out["buyer"]["rows"] > 0
    assert out["p_sold"]["status"] == "not_evaluable"
    assert out["season_points"]["players"] > 0
    fmv = out["fmv_delta"]
    assert fmv["with_history"]["rows"] + fmv["no_history"]["rows"] > 0
