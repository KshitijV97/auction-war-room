"""Render the 2026 record as the committed Markdown report.

The report reads only the record, so its numbers are the record's numbers.
"""

DECIMALS = 3


def _f(value) -> str:
    return "n/a" if value is None else f"{value:.{DECIMALS}f}"


def _mark(label: str, headline: str) -> str:
    return f"{label} (headline)" if label.lower() == headline else label


def _beat(model: float, baseline: float, headline: str, lower_better: bool) -> str:
    head, other = (model, baseline) if headline == "model" else (baseline, model)
    gap = other - head if lower_better else head - other
    verdict = "beat" if gap > 0 else "did not beat"
    return (
        f"The headline ({headline}) {verdict} its comparison on 2026, "
        f"by {abs(gap):.{DECIMALS}f}."
    )


def _paired_table(
    section: dict, metrics: list[str], headline: str, count_key: str = "rows"
) -> list[str]:
    lines = [
        f"Rows scored: {section[count_key]}.",
        "",
        "| Metric | "
        + _mark("Model", headline)
        + " | "
        + _mark("Baseline", headline)
        + " |",
        "|---|---|---|",
    ]
    for metric in metrics:
        lines.append(
            f"| {metric} | {_f(section['model'][metric])} | {_f(section['baseline'][metric])} |"
        )
    return lines


def _extremes(title: str, players: list[dict]) -> list[str]:
    if not players:
        return [f"{title}: none.", ""]
    lines = [f"{title}:", "", "| Player | Price | FMV | Delta |", "|---|---|---|---|"]
    for p in players:
        lines.append(
            f"| {p['name']} | {_f(p['price'])} | {_f(p['fmv'])} | {_f(p['delta'])} |"
        )
    return [*lines, ""]


def _fmv_group(label: str, group: dict) -> list[str]:
    lines = [f"### {label}", "", f"Rows scored: {group['rows']}.", ""]
    if not group["rows"]:
        return [*lines, "No players in this group.", ""]
    lines += [
        "| Metric | Value |",
        "|---|---|",
        f"| Median delta (lakh) | {_f(group['median_delta'])} |",
        f"| Median absolute delta (lakh) | {_f(group['median_abs_delta'])} |",
        f"| Share of prices inside the FMV interval | {_f(group['inside_interval'])} |",
        "",
    ]
    lines += _extremes("Most overpaid", group["most_overpaid"])
    lines += _extremes("Most underpaid", group["most_underpaid"])
    return lines


def render(record: dict) -> str:
    m = record["metrics"]
    head = record["headline"]
    price, buyer, season = m["price"], m["buyer"], m["season_points"]
    lines = [
        "# 2026 backtest: the frozen pipeline on the 2026 auction",
        "",
        (
            "One scoring of the frozen market and valuation pipeline on the 2026 auction, "
            "written once. Nothing was fitted, tuned or chosen using these numbers."
        ),
        "",
        "## Data",
        "",
        f"- Frozen commit: `{record['frozen_commit']}` (tag `{record['frozen_tag']}`)",
        f"- Run at: {record['run_at']}",
        f"- Input files hashed: {len(record['inputs'])}",
        "",
        "## Headline predictors",
        "",
        "Fixed from the committed verdicts before the run.",
        "",
        "| Check | Headline |",
        "|---|---|",
        f"| Price quantiles | {head['price']} |",
        f"| Buyer probabilities | {head['buyer']} |",
        f"| Season points | {head['season_points']} |",
        f"| FMV | {head['fmv']} |",
        "",
        "## Price quantiles",
        "",
        (
            "Scored on 2026 sold players in the units of the market baseline report: "
            "log(price / base price). coverage_80 is the share inside the 0.1 to 0.9 band, "
            "below_10 the share under the 0.1 quantile, above_90 the share over the 0.9 "
            "quantile. Baseline: empirical quantiles within base-price bands."
        ),
        "",
        *_paired_table(
            price, ["pinball", "coverage_80", "below_10", "above_90"], head["price"]
        ),
        "",
        _beat(
            price["model"]["pinball"], price["baseline"]["pinball"], head["price"], True
        )
        + " Measured on pinball, lower is better.",
        "",
        "## Buyer probabilities",
        "",
        "Scored on 2026 sold players. Baseline: uniform over eligible teams.",
        "",
        *_paired_table(buyer, ["log_loss", "top3_hit"], head["buyer"]),
        "",
        _beat(
            buyer["model"]["log_loss"],
            buyer["baseline"]["log_loss"],
            head["buyer"],
            True,
        )
        + " Measured on log loss, lower is better.",
        "",
        "## P(sold)",
        "",
        f"Not evaluable. {m['p_sold']['reason'].capitalize()}.",
        "",
        "## Season points",
        "",
        (
            "Stage-1 season points for the 2026 pool against the realised 2026 IPL season, "
            "scored as a verdict fold is scored. spearman is the rank correlation of the "
            "median prediction with realised points; coverage_80 is the share of players "
            "whose realised points fall inside the 0.1 to 0.9 interval."
        ),
        "",
        *_paired_table(
            season, ["spearman", "coverage_80"], head["season_points"], "players"
        ),
        "",
        _beat(
            season["model"]["spearman"],
            season["baseline"]["spearman"],
            head["season_points"],
            False,
        )
        + " Measured on Spearman, higher is better.",
        "",
        "## FMV delta",
        "",
        (
            f"Price minus FMV at the median for every sold 2026 player, using the "
            f"{head['fmv']} valuation. Players with no history are scored apart because "
            "their FMV comes from the role prior."
        ),
        "",
        *_fmv_group("Players with history", m["fmv_delta"]["with_history"]),
        *_fmv_group("Players with no history", m["fmv_delta"]["no_history"]),
    ]
    missing = m["fmv_delta"]["missing_valuation"]
    lines += [f"Sold players with no valuation row: {len(missing)}.", ""]
    lines += [
        "## Reading the numbers",
        "",
        (
            "These are small samples: the 2026 auction has a few dozen to a few hundred "
            "scored rows per check, so gaps of a few hundredths can be noise. The 2026 "
            "purse is larger than the 2023 and 2024 purses the FMV rate was fitted on, and "
            "nothing corrects for that. The 2026 auction data was read by people during the "
            "M1 replay, so the hold-out is clean of fitting, not of human eyes."
        ),
        "",
    ]
    return "\n".join(lines)
