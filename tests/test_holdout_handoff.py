"""The 2026 guards before and after the record exists."""

import json

import pytest
from market_helpers import player, teams

from auction.market import evaluate as market_eval
from auction.market import predict as market_predict
from auction.valuation import holdout


@pytest.fixture
def none(tmp_path):
    return tmp_path / "missing.json"


@pytest.fixture
def recorded(tmp_path):
    path = tmp_path / "2026.json"
    path.write_text(json.dumps({"frozen_commit": "abc"}))
    return path


def test_market_training_refuses_2026_without_a_record(none):
    with pytest.raises(market_eval.HoldoutError, match="R3"):
        market_eval.check_training_years((2023, 2026), record_path=none)


def test_valuation_checks_refuse_2026_without_a_record(none):
    with pytest.raises(holdout.HoldoutError, match="R6"):
        holdout.check_target_year(2026, record_path=none)
    with pytest.raises(holdout.HoldoutError, match="R6"):
        holdout.check_training_years([2023, 2026], record_path=none)
    with pytest.raises(holdout.HoldoutError, match="R6"):
        holdout.check_price_years([2023, 2026], record_path=none)


def test_fitting_checks_admit_2026_once_recorded(recorded):
    market_eval.check_training_years((2023, 2026), record_path=recorded)
    holdout.check_target_year(2026, record_path=recorded)
    holdout.check_training_years([2023, 2026], record_path=recorded)
    holdout.check_price_years([2023, 2026], record_path=recorded)


def test_fold_checks_still_refuse_2026_once_recorded(recorded, monkeypatch):
    from auction.backtest import record

    monkeypatch.setattr(record, "RECORD", recorded)
    assert record.is_recorded()
    with pytest.raises(market_eval.HoldoutError):
        market_eval.check_fold_years((2023, 2026))
    with pytest.raises(market_eval.HoldoutError):
        market_eval.make_folds((2023, 2024, 2026))
    with pytest.raises(holdout.HoldoutError):
        holdout.check_fold_years((2023, 2026))


def test_fold_checks_refuse_2026_without_a_record_too(none):
    with pytest.raises(holdout.HoldoutError):
        holdout.check_fold_years((2026,))
    with pytest.raises(market_eval.HoldoutError):
        market_eval.check_fold_years((2026,))


@pytest.mark.parametrize("bad", ["", "not json", "{}", '{"frozen_commit": ""}'])
def test_a_file_that_does_not_count_keeps_every_guard_closed(tmp_path, bad):
    path = tmp_path / "2026.json"
    path.write_text(bad)
    with pytest.raises(market_eval.HoldoutError):
        market_eval.check_training_years((2026,), record_path=path)
    with pytest.raises(holdout.HoldoutError):
        holdout.check_target_year(2026, record_path=path)
    with pytest.raises(holdout.HoldoutError):
        holdout.check_training_years([2026], record_path=path)
    with pytest.raises(holdout.HoldoutError):
        holdout.check_price_years([2026], record_path=path)


def test_a_permission_admits_the_target_year_before_a_record(none):
    from auction.backtest.record import issue_permission

    permission = issue_permission(none)
    holdout.check_target_year(2026, permission, record_path=none)
    with pytest.raises(holdout.HoldoutError):
        holdout.check_target_year(2026, None, record_path=none)


def test_other_years_pass_every_check_with_and_without_a_record(none, recorded):
    for path in (none, recorded):
        market_eval.check_training_years((2023, 2024, 2025), record_path=path)
        market_eval.check_fold_years((2023, 2024, 2025))
        holdout.check_target_year(2025, record_path=path)
        holdout.check_training_years([2023, 2024, 2025], record_path=path)
        holdout.check_price_years([2023, 2024], record_path=path)
        holdout.check_fold_years((2023, 2024, 2025))


def test_market_predict_passes_the_record_path_through(none):
    pool = [player(1, 100, "Batter", False)]
    with pytest.raises(market_eval.HoldoutError, match="R3"):
        market_predict.predict(
            pool, [False], teams(4), train_years=(2023, 2026), record_path=none
        )


def test_a_permission_reaches_the_2026_targets_and_no_permission_does_not():
    from auction.backtest.record import issue_permission
    from auction.valuation.history import season_targets

    with pytest.raises(holdout.HoldoutError):
        season_targets([], 2026, {}, set())
    assert season_targets([], 2026, {}, set(), issue_permission()).points == {}


def test_the_default_record_path_is_read_at_call_time(recorded, monkeypatch):
    from auction.backtest import record

    with pytest.raises(holdout.HoldoutError):
        holdout.check_training_years([2026])
    monkeypatch.setattr(record, "RECORD", recorded)
    holdout.check_training_years([2026])
