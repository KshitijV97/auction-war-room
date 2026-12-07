"""Render the market model evaluation as Markdown (reproducible: fixed rounding, fixed solvers)."""

from . import buyer, price, sold
from .evaluate import FoldResult, beats_baseline, run_folds
from .features import MarketYear, load_market_year

YEARS = (2023, 2024, 2025)
WITHOUT_2025 = (2023, 2024)
DECIMALS = 3


def _fmt(v: float) -> str:
    return f"{v:.{DECIMALS}f}"


def _table(results: list[FoldResult], metrics: list[str]) -> list[str]:
    head = ["Test year", "Trained on", "Rows"] + [
        f"{m} (model / baseline)" for m in metrics
    ]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in results:
        label = f"{r.test_year}" + (" (diagnostic)" if r.diagnostic else "")
        cells = [label, ", ".join(map(str, r.train_years)), str(r.n)] + [
            f"{_fmt(r.model[m])} / {_fmt(r.baseline[m])}" for m in metrics
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def _verdict(name: str, results: list[FoldResult], metric: str) -> str:
    v = beats_baseline(results, metric)
    if v is None:
        return (
            f"- **{name}**: no verdict, the 2023 and 2024 folds are not both available."
        )
    if v:
        return f"- **{name}**: usable by M5. The model beats its baseline on {metric} in both the 2023 and 2024 folds."
    return f"- **{name}**: not usable beyond its baseline. The model does not beat the baseline on {metric} in both the 2023 and 2024 folds."


def _section(title, note, results, variant, metrics):
    out = [f"## {title}", "", note, "", *_table(results, metrics), ""]
    out += ["Without 2025 (2023 and 2024 folds only):", ""]
    out += [*_table(variant, metrics), ""]
    return out


def render_report(data: dict[int, MarketYear] | None = None) -> str:
    data = data or {y: load_market_year(y) for y in YEARS}
    price_all = run_folds(
        YEARS, data, price.PriceModel, price.PriceBaseline, price.score
    )
    price_two = run_folds(
        WITHOUT_2025, data, price.PriceModel, price.PriceBaseline, price.score
    )
    hurdle_all = run_folds(
        YEARS, data, price.HurdlePrice, price.PriceBaseline, price.score
    )
    hurdle_two = run_folds(
        WITHOUT_2025, data, price.HurdlePrice, price.PriceBaseline, price.score
    )
    buyer_all = run_folds(
        YEARS, data, buyer.BuyerModel, buyer.UniformBuyer, buyer.score
    )
    buyer_two = run_folds(
        WITHOUT_2025, data, buyer.BuyerModel, buyer.UniformBuyer, buyer.score
    )
    status = sold.evaluability(data, YEARS)

    lines = [
        "# Market model baseline: leave-one-auction-out evaluation",
        "",
        "Each fold holds out one auction and trains on the others. 2026 is held out for M4 and is never fitted or scored here. The 2025 fold is a mega auction and is a diagnostic, not part of any verdict.",
        "",
        "## Data",
        "",
        "| Year | Type | Sold rows | Pool rows | Floor list | Pool is shortlist | Capped status reliable |",
        "|---|---|---|---|---|---|---|",
    ]
    for y in YEARS:
        d = data[y]
        lines.append(
            f"| {y} | {'mega' if d.mega else 'mini'} | {len(d.sold())} | {len(d.examples)} | "
            f"{'yes' if d.floor_available else 'no'} | {'yes' if d.shortlist else 'no'} | "
            f"{'yes' if d.capped_reliable else 'no'} |"
        )
    lines += ["", "## Verdicts", ""]
    lines.append(_verdict("Price quantiles", price_all, "pinball"))
    lines.append(_verdict("Price quantiles, hurdle model", hurdle_all, "pinball"))
    if beats_baseline(hurdle_all, "pinball"):
        chosen = "the hurdle model"
    elif beats_baseline(price_all, "pinball"):
        chosen = "the linear quantile model"
    else:
        chosen = "the base-price-band baseline"
    lines.append(f"- **Price quantiles used by M5**: {chosen}.")
    lines.append(_verdict("Buyer", buyer_all, "log_loss"))
    if status == "not_evaluable":
        scoped = sum(data[y].p_sold_scope is not None for y in YEARS)
        lines.append(
            f"- **P(sold)**: not evaluable. {scoped} of {len(YEARS)} years have a floor list or a shortlist pool and at least two are needed."
        )
        sold_all = sold_two = None
    else:
        sold_all = run_folds(
            YEARS, data, sold.SoldModel, sold.SoldBaseline, sold.score, True
        )
        sold_two = None
        if status == "verdict":
            sold_two = run_folds(
                WITHOUT_2025, data, sold.SoldModel, sold.SoldBaseline, sold.score, True
            )
            lines.append(_verdict("P(sold)", sold_all, "log_loss"))
        else:
            lines.append(
                "- **P(sold)**: diagnostic only, no verdict. The scorable years do not cover both 2023 and 2024."
            )
    lines.append("")

    lines += _section(
        "Price quantiles",
        "Scored on sold players. Target is log(price / base price); pinball loss is averaged over the 0.1, 0.5 and 0.9 quantiles in those units. coverage_80 is the share of sold players whose log ratio falls inside the 0.1 to 0.9 band (target 0.8). Baseline: empirical quantiles within base-price bands.",
        price_all,
        price_two,
        ["pinball", "coverage_80"],
    )
    lines += _section(
        "Price quantiles, hurdle model",
        "Same target, folds and baseline as above. The model has two parts: a logistic fit of the chance a player sells at exactly base price, from base-price band, overseas, mega and role; then the above-base ratios within the player's band. Quantile t is base price when that chance is at least t, otherwise the (t - p) / (1 - p) quantile of the above-base ratios.",
        hurdle_all,
        hurdle_two,
        ["pinball", "coverage_80"],
    )
    lines += _section(
        "Buyer",
        "Scored on sold players. Probabilities are over teams that could legally buy at base price from the pre-auction snapshot. Baseline: uniform over those teams. log_loss for ten equal teams is 2.303.",
        buyer_all,
        buyer_two,
        ["log_loss", "top3_hit"],
    )
    if sold_all is not None:
        lines += [
            "## P(sold)",
            "",
            (
                "Scored on players brought to the floor. Baseline: sale rate within base-price bands."
                if sold.scope(data, YEARS) == "floor"
                else "Target is P(sold | shortlisted): every player in the auction pool, which is the published shortlist (see each year's meta.json). A shortlisted player who never comes up counts as unsold. Baseline: sale rate within base-price bands."
            ),
            "",
            *_table(sold_all, ["log_loss", "brier"]),
            "",
        ]
        if sold_two is not None:
            lines += ["Without 2025:", "", *_table(sold_two, ["log_loss", "brier"]), ""]
    lines += [
        "## Reading the numbers",
        "",
        "Row counts are small (one auction is 70 to 180 sold players), so a fold's score and coverage move by several points with a handful of players. Treat differences smaller than that as noise. A verdict says only that the model beat its baseline in both folds, not by how much; read the gap in the table.",
        "",
    ]
    return "\n".join(lines)
