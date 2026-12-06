"""Render a replay result as Markdown."""

from .money import format_cr
from .replay import Finding, ReplayResult
from .replay_input import Auction
from .rules import RuleSet

_MONEY_KEYS = {"remaining_after", "needed", "price", "base", "purse_remaining"}
_RULE_LABEL = {
    "purse": "purse",
    "squad_max": "squad max",
    "squad_min": "squad min",
    "overseas": "overseas cap",
    "reserve": "reserve",
    "increment": "increment ladder",
    "sale_price": "sale price",
    "sale_outcome": "sale outcome",
}
_MARGIN_LABEL = {
    "purse_headroom": "purse headroom",
    "reserve_slack": "reserve slack",
    "overseas_slack": "overseas slack",
    "squad_slack": "squad slack",
}


def _fmt_figures(figures: dict) -> str:
    parts = []
    for k, v in figures.items():
        shown = format_cr(v) if k in _MONEY_KEYS and isinstance(v, int) else v
        parts.append(f"{k}={shown}")
    return ", ".join(parts)


def _money_or_na(v) -> str:
    return "n/a" if v is None else format_cr(v)


def _finding_line(f: Finding) -> str:
    r = f.result
    where = {"start": "start", "final": "final"}.get(f.scope, f"seq {f.seq}")
    tags = (" [follow-on]" if r.follow_on else "") + (
        " [estimate: row order not lot order]" if f.estimate else ""
    )
    return (
        f"- **{_RULE_LABEL.get(r.rule, r.rule)}** · {r.team} · {r.player or '-'} · {where}: "
        f"{r.reason} ({_fmt_figures(r.figures)}){tags}"
    )


def render_report(
    auction: Auction, result: ReplayResult, rules: RuleSet, findings: str = ""
) -> str:
    out = [f"# Replay report: {auction.year} auction", ""]
    violations = result.violations
    roots = [f for f in violations if not f.result.follow_on]
    follow = [f for f in violations if f.result.follow_on]
    unknown = [f for f in result.findings if f.result.status == "UNKNOWN"]

    out += [
        "## Summary",
        "",
        f"- Sales replayed: {len(auction.sales)}",
        f"- Root-cause violations: {len(roots)}",
        f"- Follow-on violations: {len(follow)}",
        f"- Data problems: {len(result.data_problems)}",
        f"- Checks left UNKNOWN: {len(unknown)}",
        f"- Purse cross-check questions: {len(result.purse_questions)}",
        f"- Row order is lot order: {'yes' if auction.row_order_is_lot_order else 'no (order-dependent results are estimates)'}",
        "",
    ]

    out += ["## Root-cause violations", ""]
    out += [_finding_line(f) for f in roots] or ["None."]
    out += ["", "## Follow-on violations", ""]
    out += [_finding_line(f) for f in follow] or ["None."]

    out += ["", "## Data problems", ""]
    out += [
        f"- seq {p.seq if p.seq is not None else '-'} · {p.team or '-'} · {p.player or '-'}: {p.message}"
        for p in result.data_problems
    ] or ["None."]

    out += [
        "",
        "## Final state per team",
        "",
        "| Team | Purse | Squad | Overseas | Data problems |",
        "|---|---|---|---|---|",
    ]
    for code, t in sorted(result.finals.items()):
        os_cell = (
            f"{t.overseas_known}{'+ (incomplete)' if t.overseas_incomplete else ''}"
        )
        out.append(
            f"| {code} | {_money_or_na(t.purse)} | {t.squad_size} | {os_cell} | {t.data_problem_count} |"
        )

    note = (
        " (estimates: row order is not lot order)" if result.margins_estimated else ""
    )
    out += [
        "",
        f"## Tightest margins{note}",
        "",
        "| Team | " + " | ".join(_MARGIN_LABEL.values()) + " |",
        "|---|" + "---|" * len(_MARGIN_LABEL),
    ]
    for code, book in sorted(result.margins.items()):
        cells = []
        for name in _MARGIN_LABEL:
            m = book.get(name)
            if m is None or m.value is None:
                cells.append("n/a")
            else:
                val = (
                    format_cr(m.value)
                    if name in ("purse_headroom", "reserve_slack")
                    else str(m.value)
                )
                cells.append(f"{val} (seq {m.seq})")
        out.append(f"| {code} | " + " | ".join(cells) + " |")

    out += ["", "## Purse cross-check questions", ""]
    out += [
        f"- {q.team}: computed {_money_or_na(q.computed)} vs published {format_cr(q.published)}"
        for q in result.purse_questions
    ] or ["None."]

    out += [
        "",
        f"## Rule values used ({rules.year})",
        "",
        "| Rule | Value | Source type | Source |",
        "|---|---|---|---|",
    ]
    for name, src in rules.sources.items():
        value = getattr(rules, name)
        if name == "increment_tiers":
            value = "; ".join(
                f"[{t.lower},{t.upper if t.upper is not None else '∞'}) +{t.step}L"
                for t in value
            )
        out.append(f"| {name} | {value} | {src.source_type} | {src.source} |")
    if findings.strip():
        out += ["", "## Findings", "", findings.strip()]
    return "\n".join(out) + "\n"
