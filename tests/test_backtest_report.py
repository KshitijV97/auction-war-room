from backtest_helpers import scored

from auction.backtest.report import render


def record(source="baseline"):
    data = scored(source)
    headline = data.pop("headline")
    return {
        "frozen_commit": "abc123",
        "frozen_tag": "m4-freeze",
        "run_at": "2026-12-07T00:00:00Z",
        "inputs": {"a": "1", "b": "2"},
        "headline": headline,
        "metrics": data,
    }


def test_the_headline_is_marked_for_each_check():
    text = render(record("baseline"))
    assert "| Metric | Model (headline) | Baseline |" in text
    assert "| Metric | Model | Baseline (headline) |" in text  # season points


def test_p_sold_shows_not_evaluable():
    assert "Not evaluable. No training year has a floor list." in render(record())


def test_row_counts_and_the_commit_appear():
    text = render(record())
    assert "Rows scored: 7." in text
    assert "Rows scored: 9." in text
    assert "`abc123`" in text and "m4-freeze" in text


def test_it_says_whether_the_headline_beat_its_comparison():
    text = render(record("baseline"))
    assert "The headline (model) beat its comparison on 2026, by 0.050." in text
    assert "The headline (baseline) beat its comparison" in text  # 0.45 vs 0.40


def test_the_fmv_groups_are_reported_apart_and_an_empty_one_is_said_so():
    text = render(record())
    assert "### Players with history" in text
    assert "### Players with no history" in text
    assert "No players in this group." in text
    assert "Sold players with no valuation row: 1." in text


def test_the_noise_purse_and_human_exposure_notes_are_present():
    text = render(record())
    assert "noise" in text and "larger than the 2023 and 2024" in text
    assert "read by people" in text
