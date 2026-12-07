import pytest

from auction.market.evaluate import (
    HoldoutError,
    beats_baseline,
    make_folds,
    run_folds,
)
from auction.market.features import MarketYear


def year(y, floor=True, n=3):
    return MarketYear(y, y == 2025, floor, False, (), tuple(range(n)))


def trivial(train):
    return len(train)


def score_n(predictor, test):
    return len(test.examples), {"loss": float(predictor)}


def test_guard_refuses_2026_and_names_r3():
    with pytest.raises(HoldoutError, match="R3"):
        make_folds((2023, 2024, 2026))


def test_each_fold_trains_only_on_the_other_years():
    folds = make_folds((2023, 2024, 2025))
    assert [(f.test_year, f.train_years) for f in folds] == [
        (2023, (2024, 2025)),
        (2024, (2023, 2025)),
        (2025, (2023, 2024)),
    ]
    assert [f.diagnostic for f in folds] == [False, False, True]


def test_year_without_floor_list_is_absent_from_floor_folds_only():
    data = {2023: year(2023), 2024: year(2024, floor=False), 2025: year(2025)}
    floor = run_folds((2023, 2024, 2025), data, trivial, trivial, score_n, True)
    assert {r.test_year for r in floor} == {2023, 2025}
    other = run_folds((2023, 2024, 2025), data, trivial, trivial, score_n)
    assert {r.test_year for r in other} == {2023, 2024, 2025}


def test_fold_result_carries_row_count():
    data = {2023: year(2023, n=70), 2024: year(2024), 2025: year(2025)}
    result = run_folds((2023, 2024, 2025), data, trivial, trivial, score_n)[0]
    assert result.n == 70


def test_without_2025_variant_has_only_2023_and_2024_folds():
    data = {y: year(y) for y in (2023, 2024, 2025)}
    results = run_folds((2023, 2024), data, trivial, trivial, score_n)
    assert [r.test_year for r in results] == [2023, 2024]
    assert all(r.train_years != (2025,) and 2025 not in r.train_years for r in results)


def test_verdict_needs_both_2023_and_2024_and_a_win_on_each():
    data = {y: year(y) for y in (2023, 2024, 2025)}

    def worse(train):
        return 5

    def better(train):
        return 1

    win = run_folds((2023, 2024, 2025), data, better, worse, score_n)
    lose = run_folds((2023, 2024, 2025), data, worse, better, score_n)
    assert beats_baseline(win, "loss") is True
    assert beats_baseline(lose, "loss") is False
    only_one = [r for r in win if r.test_year != 2024]
    assert beats_baseline(only_one, "loss") is None
