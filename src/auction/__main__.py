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
    args = parser.parse_args(argv)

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
