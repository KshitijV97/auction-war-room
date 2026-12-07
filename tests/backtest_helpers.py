"""A synthetic repo root and scored result for the runner and report tests."""

import json

from auction.backtest.run import INPUT_YEARS, RepoState


def group(rows=2):
    entry = {"name": "A Player", "price": 300.0, "fmv": 200.0, "delta": 100.0}
    return {
        "rows": rows,
        "median_delta": 100.0,
        "median_abs_delta": 100.0,
        "inside_interval": 0.5,
        "most_overpaid": [entry] if rows else [],
        "most_underpaid": [entry] if rows else [],
    }


def scored(headline_source="baseline"):
    return {
        "headline": {
            "price": "model",
            "buyer": "model",
            "season_points": headline_source,
            "fmv": headline_source,
        },
        "price": {
            "rows": 7,
            "model": {
                "pinball": 0.2,
                "coverage_80": 0.8,
                "below_10": 0.1,
                "above_90": 0.1,
            },
            "baseline": {
                "pinball": 0.25,
                "coverage_80": 0.7,
                "below_10": 0.1,
                "above_90": 0.2,
            },
        },
        "buyer": {
            "rows": 7,
            "model": {"log_loss": 1.5, "top3_hit": 0.6},
            "baseline": {"log_loss": 1.7, "top3_hit": 0.5},
        },
        "p_sold": {
            "status": "not_evaluable",
            "training_evaluability": "not_evaluable",
            "reason": "no training year has a floor list",
        },
        "season_points": {
            "players": 9,
            "model": {"spearman": 0.4, "coverage_80": 0.7},
            "baseline": {"spearman": 0.45, "coverage_80": 0.75},
        },
        "fmv_delta": {
            "with_history": group(2),
            "no_history": group(0),
            "missing_valuation": ["77"],
        },
    }


def make_root(tmp_path):
    for y in INPUT_YEARS:
        (tmp_path / "data" / str(y)).mkdir(parents=True)
        (tmp_path / "data" / str(y) / "sales.csv").write_text(f"sales {y}")
        (tmp_path / "rules").mkdir(exist_ok=True)
        (tmp_path / "rules" / f"{y}.json").write_text("{}")
    (tmp_path / "rules" / "fantasy_points.json").write_text("{}")
    valuation = tmp_path / "data" / "valuation"
    valuation.mkdir()
    (valuation / "verdict.json").write_text(
        json.dumps(
            {"verdict": "not usable", "fmv_rate": {"baseline": 1.1, "model": 0.6}}
        )
    )
    for name in (
        "player_matches.csv.gz",
        "people.csv",
        "id_overrides.csv",
        "auction_dates.json",
    ):
        (valuation / name).write_text(name)
    return tmp_path


def at_tag(head="abc123"):
    return lambda tag: RepoState(head, True, head)
