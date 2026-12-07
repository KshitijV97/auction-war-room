import argparse
import sys
from pathlib import Path

from .replay import replay
from .replay_input import LoadError, load_auction
from .report import render_report
from .rules import load_rules


def _write(text: str, out: Path | None) -> int:
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="auction")
    sub = parser.add_subparsers(dest="command", required=True)
    rp = sub.add_parser(
        "replay", help="replay a recorded auction and write a Markdown report"
    )
    rp.add_argument("dataset", type=Path)
    rp.add_argument("--out", type=Path, help="output path (default: stdout)")
    mr = sub.add_parser(
        "market-report",
        help="evaluate the market model on 2023-2025 (needs the model extra)",
    )
    mr.add_argument("--out", type=Path, help="output path (default: stdout)")
    vr = sub.add_parser(
        "valuation-report",
        help="evaluate the valuation model and write the verdict (needs the model extra)",
    )
    vr.add_argument(
        "--out",
        type=Path,
        default=Path("reports/valuation-baseline.md"),
        help="report path (default: reports/valuation-baseline.md)",
    )
    vr.add_argument(
        "--verdict",
        type=Path,
        default=Path("data/valuation/verdict.json"),
        help="verdict path (default: data/valuation/verdict.json)",
    )
    args = parser.parse_args(argv)

    if args.command == "valuation-report":
        from .valuation.report import write

        write(args.out, args.verdict)
        return 0

    if args.command == "market-report":
        from .market.report import render_report as render_market

        return _write(render_market(), args.out)

    try:
        auction = load_auction(args.dataset)
    except LoadError as exc:
        print(f"load error: {exc}", file=sys.stderr)
        return 1
    rules = load_rules(auction.year)
    notes = args.dataset / "findings.md"
    findings = notes.read_text(encoding="utf-8") if notes.exists() else ""
    text = render_report(auction, replay(auction, rules), rules, findings)
    return _write(text, args.out)


if __name__ == "__main__":
    sys.exit(main())
