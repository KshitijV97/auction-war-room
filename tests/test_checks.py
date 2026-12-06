import pytest

from auction.checks import (
    FAIL,
    PASS,
    UNKNOWN,
    Candidate,
    TeamState,
    final_squad_check,
    purchase_check,
)


def run(rules, state, cand):
    return {r.rule: r for r in purchase_check(state, cand, rules, team="T", player="P")}


def state(purse=5000, size=15, overseas=3, unknown=0):
    return TeamState(
        purse_remaining=purse,
        squad_size=size,
        overseas_count=overseas,
        unknown_origin_count=unknown,
    )


def cand(price=100, base=100, origin="indian"):
    return Candidate(origin=origin, base_price=base, price=price)


def test_reserve_fails_when_remaining_purse_cannot_fill_slots(rules):
    r = run(rules, state(purse=100, size=14), cand(price=20, base=20))
    assert r["reserve"].status == FAIL
    assert r["reserve"].figures == {"remaining_after": 80, "needed": 90}


def test_reserve_passes_when_covered(rules):
    assert (
        run(rules, state(purse=100, size=14), cand(price=10, base=10))["reserve"].status
        == PASS
    )


def test_no_reserve_needed_at_18_or_more(rules):
    r = run(rules, state(purse=50, size=19), cand(price=50, base=50))
    assert r["reserve"].status == PASS
    assert r["reserve"].figures["needed"] == 0


def test_overseas_cap_blocks_overseas_but_not_indian(rules):
    s = state(overseas=8)
    assert run(rules, s, cand(origin="overseas"))["overseas"].status == FAIL
    assert run(rules, s, cand(origin="indian"))["overseas"].status == PASS


def test_purse_fail_and_pass(rules):
    assert (
        run(rules, state(purse=100, size=20), cand(price=105, base=100))["purse"].status
        == FAIL
    )
    assert (
        run(rules, state(purse=100, size=20), cand(price=100, base=100))["purse"].status
        == PASS
    )


def test_squad_cap_25th_passes_26th_fails(rules):
    assert run(rules, state(size=24), cand())["squad_max"].status == PASS
    assert run(rules, state(size=25), cand())["squad_max"].status == FAIL


@pytest.mark.parametrize("size,status", [(17, FAIL), (18, PASS), (25, PASS)])
def test_final_squad(rules, size, status):
    assert final_squad_check(state(size=size), rules, team="T").status == status


@pytest.mark.parametrize(
    "base,price,status",
    [
        (30, 30, PASS),
        (30, 100, PASS),
        (30, 105, FAIL),
        (30, 110, PASS),
        (30, 220, PASS),
        (30, 525, PASS),
        (200, 2520, FAIL),
    ],
)
def test_increment_ladder(rules, base, price, status):
    assert (
        run(rules, state(purse=9000), cand(price=price, base=base))["increment"].status
        == status
    )


def test_price_below_base_fails_sale_price_only(rules):
    r = run(rules, state(), cand(price=50, base=100))
    assert r["sale_price"].status == FAIL
    assert r["increment"].status != FAIL


def test_unknown_origin_is_unknown_then_fail(rules):
    c = cand(origin=None)
    assert run(rules, state(overseas=7), c)["overseas"].status == UNKNOWN
    assert run(rules, state(overseas=9), c)["overseas"].status == FAIL


def test_unknown_origin_in_state_makes_overseas_unknown(rules):
    assert (
        run(rules, state(overseas=3, unknown=1), cand())["overseas"].status == UNKNOWN
    )


def test_missing_price(rules):
    r = run(rules, state(), Candidate(origin="overseas", base_price=100, price=None))
    for rule in ("purse", "reserve", "increment", "sale_price"):
        assert r[rule].status == UNKNOWN
    assert r["squad_max"].status == PASS
    assert r["overseas"].status == PASS


def test_missing_base_price_affects_only_increment_and_sale_price(rules):
    r = run(rules, state(), Candidate(origin="indian", base_price=None, price=100))
    assert r["increment"].status == UNKNOWN and r["sale_price"].status == UNKNOWN
    assert r["purse"].status == PASS


def test_unknown_purse(rules):
    r = run(rules, state(purse=None), cand())
    assert r["purse"].status == UNKNOWN and r["reserve"].status == UNKNOWN


def test_ninth_overseas_over_purse_fails_three_rules(rules):
    r = run(
        rules,
        state(purse=100, size=14, overseas=8),
        cand(price=200, base=200, origin="overseas"),
    )
    assert {k for k, v in r.items() if v.status == FAIL} == {
        "purse",
        "overseas",
        "reserve",
    }


def test_failure_carries_context(rules):
    r = run(rules, state(purse=100, size=20), cand(price=150, base=100))["purse"]
    assert (r.team, r.player) == ("T", "P")
    assert r.figures["remaining_after"] == -50 and r.reason
