"""Replay a recorded auction through the rule checks, recording every finding."""

from dataclasses import dataclass, field

from .checks import (
    FAIL,
    Candidate,
    CheckResult,
    TeamState,
    final_squad_check,
    purchase_check,
)
from .replay_input import Auction
from .rules import RuleSet, load_rules

# Rules whose first failure for a team makes later failures cascades of it.
CASCADE_RULES = {"purse", "squad_max", "overseas", "reserve"}
# Rules whose outcome depends on the real lot order.
ORDER_DEPENDENT = {"reserve", "squad_max"}


@dataclass(frozen=True)
class Finding:
    seq: int | None
    result: CheckResult
    estimate: bool = False
    scope: str = "sale"  # "start", "sale" or "final"


@dataclass(frozen=True)
class DataProblem:
    seq: int | None
    team: str
    player: str
    message: str


@dataclass(frozen=True)
class PurseQuestion:
    team: str
    computed: int | None
    published: int


@dataclass(frozen=True)
class Margin:
    value: int | None
    seq: int | None


@dataclass(frozen=True)
class TeamFinal:
    purse: int | None
    squad_size: int
    overseas_known: int
    overseas_incomplete: bool
    data_problem_count: int


@dataclass
class ReplayResult:
    year: int
    margins_estimated: bool
    findings: list[Finding] = field(default_factory=list)
    data_problems: list[DataProblem] = field(default_factory=list)
    finals: dict[str, TeamFinal] = field(default_factory=dict)
    margins: dict[str, dict[str, Margin]] = field(default_factory=dict)
    purse_questions: list[PurseQuestion] = field(default_factory=list)

    @property
    def violations(self) -> list[Finding]:
        return [f for f in self.findings if f.result.status == FAIL]


class _Team:
    def __init__(self, purse, size, overseas):
        self.purse = purse
        self.size = size
        self.overseas = overseas
        self.unknown_origin = 0
        self.first_fail: set[str] = set()

    def state(self) -> TeamState:
        return TeamState(self.purse, self.size, self.overseas, self.unknown_origin)


def replay(auction: Auction, rules: RuleSet | None = None) -> ReplayResult:
    rules = rules or load_rules(auction.year)
    res = ReplayResult(
        auction.year, margins_estimated=not auction.row_order_is_lot_order
    )
    teams: dict[str, _Team] = {}

    def problem(seq, team, player, message):
        res.data_problems.append(DataProblem(seq, team, player, message))

    def record(seq, result: CheckResult, scope: str):
        if result.status == FAIL and result.rule in CASCADE_RULES:
            team = teams.get(result.team)
            if team is not None:
                if result.rule in team.first_fail:
                    result = result.as_follow_on()
                else:
                    team.first_fail.add(result.rule)
        estimate = (
            not auction.row_order_is_lot_order
            and scope == "sale"
            and result.rule in ORDER_DEPENDENT
        )
        if result.status != "PASS":
            res.findings.append(Finding(seq, result, estimate, scope))

    def update_margins(code: str, seq: int):
        t = teams[code]
        needed = rules.reserve_needed(t.size)
        candidates = {
            "purse_headroom": t.purse,
            "reserve_slack": None if t.purse is None else t.purse - needed,
            "overseas_slack": None
            if t.unknown_origin
            else rules.overseas_cap - t.overseas,
            "squad_slack": rules.squad_max - t.size,
        }
        book = res.margins.setdefault(code, {})
        for name, value in candidates.items():
            if value is None:
                book.setdefault(name, Margin(None, None))
                continue
            current = book.get(name)
            if current is None or current.value is None or value < current.value:
                book[name] = Margin(value, seq)

    # Starting state
    for code, team in auction.teams.items():
        for msg in team.problems:
            problem(None, code, "", msg)
        if team.retained_count is None:
            problem(None, code, "", "missing retained count; squad size starts at 0")
        if team.retained_overseas is None:
            problem(None, code, "", "missing retained overseas count; starts at 0")
        teams[code] = _Team(
            team.starting_purse, team.retained_count or 0, team.retained_overseas or 0
        )
        t = teams[code]
        if t.size > rules.squad_max:
            record(
                None,
                CheckResult(
                    "squad_max",
                    FAIL,
                    "starting squad exceeds maximum",
                    code,
                    "",
                    {"squad_size": t.size, "max": rules.squad_max},
                ),
                "start",
            )
        if t.overseas > rules.overseas_cap:
            record(
                None,
                CheckResult(
                    "overseas",
                    FAIL,
                    "starting overseas players exceed cap",
                    code,
                    "",
                    {"overseas": t.overseas, "cap": rules.overseas_cap},
                ),
                "start",
            )
        if t.purse is not None:
            needed = rules.reserve_needed(t.size)
            if t.purse < needed:
                record(
                    None,
                    CheckResult(
                        "reserve",
                        FAIL,
                        "starting purse cannot fill open slots at minimum base price",
                        code,
                        "",
                        {"remaining_after": t.purse, "needed": needed},
                    ),
                    "start",
                )
        update_margins(code, 0)

    # Sales in seq order
    player_status: dict[str, str] = {}
    for sale in auction.sales:
        for msg in sale.problems:
            problem(sale.seq, sale.buyer or sale.buyer_raw, sale.player_name, msg)
        if sale.status not in ("SOLD", "UNSOLD"):
            continue
        if player_status.get(sale.player_id) == "SOLD":
            problem(
                sale.seq,
                sale.buyer or "",
                sale.player_name,
                "player already sold; row not applied",
            )
            continue

        if sale.status == "UNSOLD":
            if sale.buyer is not None or sale.price is not None:
                record(
                    sale.seq,
                    CheckResult(
                        "sale_outcome",
                        FAIL,
                        "unsold player has a buyer or price",
                        sale.buyer or "",
                        sale.player_name,
                        {"buyer": sale.buyer, "price": sale.price},
                    ),
                    "sale",
                )
            player_status[sale.player_id] = "UNSOLD"
            continue

        if sale.buyer is None:
            continue  # data problem already recorded; not applied
        team = teams[sale.buyer]
        cand = Candidate(sale.origin, sale.base_price, sale.price)
        for result in purchase_check(
            team.state(), cand, rules, sale.buyer, sale.player_name
        ):
            record(sale.seq, result, "sale")

        team.size += 1
        if sale.origin == "overseas":
            team.overseas += 1
        elif sale.origin is None:
            team.unknown_origin += 1
        if sale.price is None:
            team.purse = None
        elif team.purse is not None:
            team.purse -= sale.price
        player_status[sale.player_id] = "SOLD"
        update_margins(sale.buyer, sale.seq)

    # Final checks
    for code, t in teams.items():
        count = sum(1 for p in res.data_problems if p.team == code)
        result = final_squad_check(t.state(), rules, code)
        if result.status == FAIL and count:
            result = CheckResult(
                result.rule,
                result.status,
                f"{result.reason} (team has {count} data problems)",
                code,
                "",
                result.figures,
            )
        record(None, result, "final")
        res.finals[code] = TeamFinal(
            t.purse, t.size, t.overseas, t.unknown_origin > 0, count
        )
        published = auction.teams[code].published_final_purse
        if published is not None and t.purse != published:
            res.purse_questions.append(PurseQuestion(code, t.purse, published))
    return res
