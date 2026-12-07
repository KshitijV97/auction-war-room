"""Turn the committed reports into results.json for the project website.

The reports stay the source of truth. Run this at each milestone and copy the output
into the gh-pages worktree:

    uv run python scripts/export_site_results.py --out ../auction-war-room-pages/results.json
"""

import argparse
import csv
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
VERDICT = ROOT / "data" / "valuation" / "verdict.json"

# (report section title, key, display title, metric, lower is better)
MARKET_SECTIONS = (
    ("Price quantiles", "price", "Price band", "pinball", True),
    ("Buyer", "buyer", "Winning team", "log_loss", True),
)


def sections(text: str) -> dict[str, str]:
    """Split a report on its '## ' headings."""
    parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts), 2)}


def tables(body: str) -> list[list[dict[str, str]]]:
    """Every markdown table in a section as a list of header-keyed rows."""
    found, current = [], []
    for line in body.splitlines() + [""]:
        if line.startswith("|"):
            current.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif current:
            header, _sep, *rows = current
            found.append([dict(zip(header, r)) for r in rows])
            current = []
    return found


def pair(cell: str) -> tuple[float, float]:
    """'0.192 / 0.169' -> (model, baseline)."""
    model, baseline = (float(x) for x in cell.split("/"))
    return model, baseline


def fold_rows(table: list[dict[str, str]], metric: str) -> list[dict]:
    out = []
    for row in table:
        score_key = next(k for k in row if k.startswith(metric))
        cover_key = next((k for k in row if k.startswith("coverage_80")), None)
        top_key = next((k for k in row if k.startswith("top3_hit")), None)
        model, baseline = pair(row[score_key])
        entry = {
            "year": int(row["Test year"][:4]),
            "diagnostic": "diagnostic" in row["Test year"],
            "rows": int(row["Rows"]),
            "model": model,
            "baseline": baseline,
        }
        for key, name in ((cover_key, "coverage"), (top_key, "top3")):
            if key:
                entry[name] = dict(zip(("model", "baseline"), pair(row[key])))
        out.append(entry)
    return out


def market(report: str) -> tuple[list[dict], list[dict]]:
    secs = sections(report)
    verdicts = []
    for line in secs["Verdicts"].splitlines():
        m = re.match(r"- \*\*(.+?)\*\*: (.+)", line)
        if not m:
            continue
        name, reason = m.groups()
        if reason.startswith("not evaluable"):
            status = "unknown"
        elif reason.startswith("not usable"):
            status = "baseline"
        elif reason.startswith("usable"):
            status = "usable"
        else:
            status = "note"
        verdicts.append({"name": name, "status": status, "reason": reason})
    models = []
    for title, key, display, metric, _lower in MARKET_SECTIONS:
        first = tables(secs[title])[0]
        models.append(
            {
                "key": key,
                "title": display,
                "metric": metric,
                "folds": fold_rows(first, metric),
            }
        )
    return verdicts, models


def valuation() -> dict:
    data = json.loads(VERDICT.read_text(encoding="utf-8"))
    return {
        "verdict": data["verdict"],
        "folds": [
            {
                "year": f["year"],
                "players": f["players"],
                "spearman": {
                    "model": f["model_spearman"],
                    "baseline": f["baseline_spearman"],
                },
                "mae": {
                    "model": f["matches_mae"],
                    "baseline": f["baseline_matches_mae"],
                },
            }
            for f in data["folds"]
        ],
    }


def replay(report: str) -> dict:
    out = {}
    for line in sections(report)["Summary"].splitlines():
        m = re.match(r"- (.+?): (.+)", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


BAND_NAMES = {
    "PriceBaseline": "the base-price-band lookup",
    "PriceModel": "the quantile regression",
}
BAND_METHODS = {
    "the base-price-band lookup": (
        "Baseline band: the 10th, 50th and 90th percentiles of past prices within "
        "the player's base-price band."
    ),
    "the quantile regression": (
        "Model band: linear quantile regression of log(price / base price)."
    ),
}


def price_bands() -> tuple[
    str, dict[int, dict[str, list[float]]], dict[int, list[int]]
]:
    """Out-of-sample price band (q10, q50, q90, in crore) for each sold player.

    Uses the price model M5 actually uses. A verdict year is predicted from the other
    verdict years (the report's folds); 2026 is predicted from 2023 to 2025 and never
    trains anything. Also returns the years each auction's bands were fitted on.
    """
    from auction.market.features import load_market_year
    from auction.market.predict import VERDICT_DATA_YEARS, chosen_price

    model_cls = chosen_price()
    data = {y: load_market_year(y) for y in (*VERDICT_DATA_YEARS, 2026)}
    bands, trained_on = {}, {}
    for year, market_year in data.items():
        trained_on[year] = [t for t in VERDICT_DATA_YEARS if t != year]
        train = [data[t] for t in trained_on[year]]
        sold = market_year.sold()
        quantiles = model_cls(train).price_quantiles([e.player for e in sold])
        bands[year] = {
            e.player.player_id: [round(float(v) / 100, 2) for v in q]
            for e, q in zip(sold, quantiles)
        }
    return BAND_NAMES[model_cls.__name__], bands, trained_on


def auctions(
    bands: dict[int, dict[str, list[float]]], trained_on: dict[int, list[int]]
) -> dict:
    """Every sold player in each auction, for the team and player views (prices in crore)."""
    out = {}
    for year in (2023, 2024, 2025, 2026):
        folder = ROOT / "data" / str(year)
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        with (folder / "sales.csv").open(encoding="utf-8", newline="") as fh:
            sold = [r for r in csv.DictReader(fh) if r["status"] == "SOLD"]
        out[str(year)] = {
            "type": meta.get(
                "auction_type", "mini"
            ),  # the 2026 meta predates this field
            "band_trained_on": trained_on[year],
            "players": [
                {
                    "name": r["player_name"],
                    "team": r["buyer"],
                    "price": int(r["price_lakh"]) / 100,
                    "base": int(r["base_price_lakh"]) / 100,
                    "role": r["role"],
                    "origin": r["origin"],
                    "band": bands[year][r["player_id"]],
                }
                for r in sold
            ],
        }
    return out


def commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def build() -> dict:
    band_model, bands, trained_on = price_bands()
    verdicts, models = market(
        (REPORTS / "market-model-baseline.md").read_text(encoding="utf-8")
    )
    return {
        "generated": date.today().isoformat(),
        "commit": commit(),
        "band_model": band_model,
        "band_method": (
            f"{BAND_METHODS[band_model]} Each auction's bands are fitted without "
            "that auction (see band_trained_on). The frozen 2026 test pre-dates this "
            "choice of band; see the evidence table on the project page."
        ),
        "auctions": auctions(bands, trained_on),
        "market_verdicts": verdicts,
        "market_models": models,
        "valuation": valuation(),
        "replay": replay(
            (REPORTS / "2026-mini-auction-replay.md").read_text(encoding="utf-8")
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="write here instead of stdout")
    args = parser.parse_args(argv)
    text = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
