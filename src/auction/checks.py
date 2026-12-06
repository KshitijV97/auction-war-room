"""Pure rule checks. Each returns PASS / FAIL / UNKNOWN with reasons."""

from dataclasses import dataclass, field, replace

from .rules import RuleSet

PASS, FAIL, UNKNOWN = "PASS", "FAIL", "UNKNOWN"


@dataclass(frozen=True)
class TeamState:
    purse_remaining: int | None
    squad_size: int
    overseas_count: int  # known overseas players only
    unknown_origin_count: int = 0


@dataclass(frozen=True)
class Candidate:
    origin: str | None  # "overseas", "indian" or None when unknown
    base_price: int | None
    price: int | None


@dataclass(frozen=True)
class CheckResult:
    rule: str
    status: str
    reason: str
    team: str = ""
    player: str = ""
    figures: dict = field(default_factory=dict)
    follow_on: bool = False

    def as_follow_on(self) -> "CheckResult":
        return replace(self, follow_on=True)


def reachable(base: int, price: int, rules: RuleSet) -> bool:
    """True when repeated increments from base land exactly on price."""
    p = base
    while p < price:
        p += rules.step_at(p)
    return p == price


def purchase_check(
    state: TeamState, cand: Candidate, rules: RuleSet, team: str = "", player: str = ""
) -> list[CheckResult]:
    """Evaluate the purchase rules against the post-purchase state."""

    def res(rule, status, reason, **figures):
        return CheckResult(rule, status, reason, team, player, figures)

    out = []
    price, base = cand.price, cand.base_price

    # Purse
    if state.purse_remaining is None or price is None:
        out.append(res("purse", UNKNOWN, "purse or price unknown"))
        remaining_after = None
    else:
        remaining_after = state.purse_remaining - price
        ok = remaining_after >= 0
        out.append(
            res(
                "purse",
                PASS if ok else FAIL,
                "within purse" if ok else "spend exceeds purse remaining",
                remaining_after=remaining_after,
                price=price,
                purse_remaining=state.purse_remaining,
            )
        )

    # Squad maximum
    size_after = state.squad_size + 1
    ok = size_after <= rules.squad_max
    out.append(
        res(
            "squad_max",
            PASS if ok else FAIL,
            "within squad maximum" if ok else "squad would exceed maximum",
            squad_after=size_after,
            max=rules.squad_max,
        )
    )

    # Overseas cap
    known_after = state.overseas_count + (1 if cand.origin == "overseas" else 0)
    cap = rules.overseas_cap
    if known_after > cap:
        out.append(
            res(
                "overseas",
                FAIL,
                "overseas players would exceed cap",
                overseas_after=known_after,
                cap=cap,
            )
        )
    elif cand.origin is None or state.unknown_origin_count:
        out.append(
            res(
                "overseas",
                UNKNOWN,
                "origin unknown for at least one player",
                known_overseas=known_after,
                cap=cap,
            )
        )
    else:
        out.append(
            res(
                "overseas",
                PASS,
                "within overseas cap",
                overseas_after=known_after,
                cap=cap,
            )
        )

    # Reserve for open slots
    if remaining_after is None:
        out.append(res("reserve", UNKNOWN, "purse or price unknown"))
    else:
        needed = rules.reserve_needed(size_after)
        ok = remaining_after >= needed
        out.append(
            res(
                "reserve",
                PASS if ok else FAIL,
                "reserve covers open slots"
                if ok
                else "remaining purse cannot fill open slots at minimum base price",
                remaining_after=remaining_after,
                needed=needed,
            )
        )

    # Increment ladder and sale price
    if price is None or base is None:
        out.append(res("increment", UNKNOWN, "price or base price unknown"))
        out.append(res("sale_price", UNKNOWN, "price or base price unknown"))
    elif price < base:
        out.append(res("increment", PASS, "below base; reported under sale_price"))
        out.append(
            res("sale_price", FAIL, "price below base price", price=price, base=base)
        )
    else:
        ok = reachable(base, price, rules)
        out.append(
            res(
                "increment",
                PASS if ok else FAIL,
                "price reachable on increment ladder"
                if ok
                else "price not reachable from base on increment ladder",
                price=price,
                base=base,
            )
        )
        out.append(
            res("sale_price", PASS, "price at or above base", price=price, base=base)
        )
    return out


def final_squad_check(state: TeamState, rules: RuleSet, team: str = "") -> CheckResult:
    ok = state.squad_size >= rules.squad_min
    return CheckResult(
        "squad_min",
        PASS if ok else FAIL,
        "squad reaches minimum" if ok else "squad below minimum at end of auction",
        team,
        "",
        {"squad_size": state.squad_size, "min": rules.squad_min},
    )
