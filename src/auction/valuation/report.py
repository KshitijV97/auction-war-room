"""Render the valuation report and its committed verdict (R17, U7)."""

import json
from dataclasses import dataclass
from pathlib import Path

from .evaluate import (
    FMV_DIAGNOSTIC,
    FMV_FOLDS,
    FMV_SERVED_YEARS,
    FmvSelection,
    SeasonScore,
    auction_rate,
    decide_served,
    decide_verdict,
    run_folds,
    select_fmv_curve,
)
from .fmv import FORMS
from .history import DATA, load_table, strength_factors
from .holdout import auction_date
from .identity import link_year

DECIMALS = 3
MATCH_RATE_YEARS = (2023, 2024, 2025, 2026)
VERDICT_PATH = DATA / "valuation" / "verdict.json"
SOURCES_PATH = DATA / "valuation" / "sources.json"
REPORT_PATH = Path("reports") / "valuation-baseline.md"


@dataclass(frozen=True)
class ValuationReport:
    competitions: dict
    match_rates: dict[int, tuple[int, int]]
    unmatched: dict[int, tuple[str, ...]]
    strength: dict[str, float]
    folds: tuple[SeasonScore, ...]
    verdict: str
    rates: dict[str, float]
    diagnostic: dict[str, float]
    fmv: FmvSelection | None = None
    served: str = "baseline"


def _fmt(value: float) -> str:
    return f"{value:.{DECIMALS}f}"


def _round(value: float) -> float:
    return round(float(value), DECIMALS)


def build_report(rows=None) -> ValuationReport:
    rows = load_table() if rows is None else rows
    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    rates = {
        kind: auction_rate(rows, years=(2023, 2024), kind=kind)
        for kind in ("model", "baseline")
    }
    diagnostic = {
        kind: auction_rate(rows, years=(2025,), kind=kind)
        for kind in ("model", "baseline")
    }
    folds = run_folds(rows)

    match_rates, unmatched = {}, {}
    for year in MATCH_RATE_YEARS:
        report = link_year(year, auction_date(year))
        match_rates[year] = (len(report.matched), len(report.links))
        unmatched[year] = tuple(link.name for link in report.unmatched)

    verdict = decide_verdict([(f.model_spearman, f.baseline_spearman) for f in folds])
    served = decide_served(
        verdict, [(f.hybrid_spearman, f.baseline_spearman) for f in folds]
    )
    return ValuationReport(
        sources["competitions"],
        match_rates,
        unmatched,
        strength_factors(
            [row for row in rows if row.date < auction_date(2025)], auction_date(2025)
        ),
        tuple(folds),
        verdict,
        rates,
        diagnostic,
        select_fmv_curve(rows, kind=served),
        served,
    )


def _fmv_lines(fmv: FmvSelection) -> list[str]:
    def years(ys) -> str:
        return ", ".join(str(y) for y in ys)

    lines = [
        "## FMV curve",
        "",
        (
            "The served FMV is a curve, FMV = exp(a) * points^b, chosen by a rule "
            "fixed before scoring (remediation plan F2). linear is the rate above; "
            "power is a median regression of log price on log points; "
            "power_liquidity fits price divided by the auction's liquidity (lakh "
            "per open squad slot across the league) and multiplies it back. The "
            "error is the median absolute log(price / FMV) on the test auction's "
            "sold players with history. power_liquidity is chosen if it beats "
            "linear in both folds, then power, otherwise linear."
        ),
        "",
        "| Test year | Fitted on | " + " | ".join(FORMS) + " |",
        "|---|---|" + "---|" * len(FORMS),
    ]
    for test, errors in fmv.folds.items():
        lines.append(
            f"| {test} | {years(FMV_FOLDS[test])} | "
            + " | ".join(_fmt(errors[f]) for f in FORMS)
            + " |"
        )
    test, fit = FMV_DIAGNOSTIC
    lines.append(
        f"| {test} (diagnostic) | {years(fit)} | "
        + " | ".join(_fmt(fmv.diagnostic[f]) for f in FORMS)
        + " |"
    )
    lines += [
        "",
        (
            f"Chosen: **{fmv.form}**, refitted on {years(FMV_SERVED_YEARS)} for "
            f"serving: a = {_fmt(fmv.curve.a)}, b = {_fmt(fmv.curve.b)}. "
            + (
                "An exponent below 1 means price per point falls as points rise, "
                "so the curve does not price stars above the flat rate. "
                if fmv.curve.b < 1
                else "An exponent above 1 means price per point rises with points. "
            )
            + "A median error of 1 is a factor of about e (2.7) either way: "
            "points explain price loosely, so ceilings should lean on the market "
            "price quantiles."
        ),
        "",
    ]
    return lines


def render(report: ValuationReport) -> str:
    lines = [
        "# Stage 1 valuation: points, FMV and the R14 verdict",
        "",
        (
            "Each season's features are cut at that season's auction date. The 2026 IPL "
            "season is held out for M4 and is never fitted or scored here (R6). A season "
            "is a verdict fold only when the model beats the baseline's Spearman; the "
            "2025 fold is included in the verdict as R14 requires."
        ),
        "",
        "## Data",
        "",
        "| Competition | Name | Matches | Player-match rows |",
        "|---|---|---|---|",
    ]
    for code, source in report.competitions.items():
        lines.append(
            f"| {code} | {source['name']} | {source['matches']} | {source['rows']} |"
        )

    lines += [
        "",
        "| Auction | Matched | Pool | Match rate |",
        "|---|---|---|---|",
    ]
    for year in MATCH_RATE_YEARS:
        matched, pool = report.match_rates[year]
        rate = matched / pool if pool else 0.0
        lines.append(f"| {year} | {matched} | {pool} | {_fmt(rate)} |")

    lines += ["", "## Strength factors", "", "At the 2025 cutoff:", ""]
    lines += ["| Competition | Factor |", "|---|---|"]
    for competition, factor in sorted(report.strength.items()):
        lines.append(f"| {competition} | {_fmt(factor)} |")

    lines += [
        "",
        "## Per-season scores",
        "",
        "| Season | Players | Share from prior | Model Spearman | Baseline Spearman | Hybrid Spearman |",
        "|---|---|---|---|---|---|",
    ]
    for fold in report.folds:
        lines.append(
            f"| {fold.year} | {fold.players} | {_fmt(fold.prior_share)} | "
            f"{_fmt(fold.model_spearman)} | {_fmt(fold.baseline_spearman)} | "
            f"{_fmt(fold.hybrid_spearman)} |"
        )

    lines += [
        "",
        "## Components",
        "",
        (
            "Per-match is the Spearman of predicted vs realised points per match on "
            "players who appeared. Matches is the mean absolute error against "
            "last-season appearances."
        ),
        "",
        "| Season | Per-match Spearman | Matches MAE | Baseline matches MAE |",
        "|---|---|---|---|",
    ]
    for fold in report.folds:
        lines.append(
            f"| {fold.year} | {_fmt(fold.per_match_spearman)} | "
            f"{_fmt(fold.matches_mae)} | {_fmt(fold.baseline_matches_mae)} |"
        )

    if report.verdict == "usable":
        verdict_note = (
            "The model beats the baseline in all three seasons and is usable by M5."
        )
    else:
        verdict_note = (
            "The model does not beat the baseline in all three seasons (R18)."
        )
    served_note = {
        "model": "the model.",
        "hybrid": (
            "the hybrid (remediation F4): the baseline's last-season points per "
            "appearance times expected matches. It beats the baseline's Spearman "
            "in all three seasons."
        ),
        "baseline": (
            "the baseline. The one hybrid candidate (remediation F4: last-season "
            "points per appearance times expected matches) does not beat it in "
            "all three seasons either."
        ),
    }[report.served]
    served_line = f"- **Served**: {served_note}"
    lines += [
        "",
        "## Verdict",
        "",
        f"- **{report.verdict}**: {verdict_note}",
        served_line,
        "",
        "## FMV rate",
        "",
        (
            "The rate is the median of price over predicted season points on 2023 and "
            "2024 sold players with history. The 2025 mega auction is a diagnostic only."
        ),
        "",
        "| Source | Rate (lakh/point) | 2025 diagnostic |",
        "|---|---|---|",
        f"| Model | {_fmt(report.rates['model'])} | {_fmt(report.diagnostic['model'])} |",
        f"| Baseline | {_fmt(report.rates['baseline'])} | {_fmt(report.diagnostic['baseline'])} |",
        "",
        *(_fmv_lines(report.fmv) if report.fmv else []),
        "## Reading the numbers",
        "",
        (
            "A season has 220 to 230 scored players, so a fold's Spearman moves by a few "
            "hundredths with a handful of players. The match rate is the share of pool "
            "players linked to ball-by-ball history; unmatched players take the role "
            "prior and are flagged. Treat small gaps as noise."
        ),
        "",
        "## Appendix: unmatched pool players",
        "",
    ]
    for year in MATCH_RATE_YEARS:
        names = report.unmatched[year]
        lines.append(f"**{year}** ({len(names)}):")
        lines.append("")
        lines.append(", ".join(names) if names else "(none)")
        lines.append("")
    return "\n".join(lines)


def verdict_json(report: ValuationReport) -> str:
    payload = {
        "verdict": report.verdict,
        "folds": [
            {
                "year": fold.year,
                "players": fold.players,
                "model_spearman": _round(fold.model_spearman),
                "baseline_spearman": _round(fold.baseline_spearman),
                "per_match_spearman": _round(fold.per_match_spearman),
                "matches_mae": _round(fold.matches_mae),
                "baseline_matches_mae": _round(fold.baseline_matches_mae),
                "prior_share": _round(fold.prior_share),
                "hybrid_spearman": _round(fold.hybrid_spearman),
            }
            for fold in report.folds
        ],
        "fmv_rate": {kind: _round(rate) for kind, rate in report.rates.items()},
        "diagnostic_2025": {
            kind: _round(rate) for kind, rate in report.diagnostic.items()
        },
    }
    payload["served"] = report.served
    if report.fmv is not None:
        payload["fmv_curve"] = report.fmv.curve.to_json()
        payload["fmv_curve_folds"] = {
            str(test): {form: _round(e) for form, e in errors.items()}
            for test, errors in report.fmv.folds.items()
        }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def write(
    out: Path = REPORT_PATH, verdict_path: Path = VERDICT_PATH
) -> ValuationReport:
    report = build_report()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(report), encoding="utf-8")
    verdict_path.parent.mkdir(parents=True, exist_ok=True)
    verdict_path.write_text(verdict_json(report), encoding="utf-8")
    return report
