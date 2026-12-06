import argparse
import sys
from pathlib import Path

from .replay import replay
from .replay_input import LoadError, load_auction
from .report import render_report
from .rules import load_rules


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="auction")
    sub = parser.add_subparsers(dest="command", required=True)
    rp = sub.add_parser(
        "replay", help="replay a recorded auction and write a Markdown report"
    )
    rp.add_argument("dataset", type=Path)
    rp.add_argument("--out", type=Path, help="output path (default: stdout)")
    args = parser.parse_args(argv)

    try:
        auction = load_auction(args.dataset)
    except LoadError as exc:
        print(f"load error: {exc}", file=sys.stderr)
        return 1
    rules = load_rules(auction.year)
    notes = args.dataset / "findings.md"
    findings = notes.read_text(encoding="utf-8") if notes.exists() else ""
    text = render_report(auction, replay(auction, rules), rules, findings)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
