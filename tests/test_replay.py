from conftest import TEAM_CODES, sale_row, team_row

from auction.checks import FAIL, UNKNOWN
from auction.replay import replay
from auction.replay_input import load_auction


def teams(**over):
    """All teams at 18 players / ₹50 Cr; per-team overrides as dict of team_row kwargs."""
    return [team_row(c, **{"retained": "18", **over.get(c, {})}) for c in TEAM_CODES]


def run(make_dataset, sales, team_rows=None, **kw):
    return replay(load_auction(make_dataset(sales, teams=team_rows or teams(), **kw)))


def fails(res, rule=None, team=None):
    return [
        f
        for f in res.findings
        if f.result.status == FAIL
        and (rule is None or f.result.rule == rule)
        and (team is None or f.result.team == team)
    ]


def test_over_purse_flagged_and_replay_continues(make_dataset):
    res = run(
        make_dataset,
        [
            sale_row(1, buyer="CSK", price="200", base="200"),
            sale_row(2, buyer="MI", price="100"),
            sale_row(3, buyer="MI", price="100"),
        ],
        teams(CSK={"purse": "150"}),
    )
    (f,) = fails(res, "purse", "CSK")
    assert f.result.player == "Player 1" and f.result.figures["remaining_after"] == -50
    assert res.finals["MI"].squad_size == 20 and res.finals["MI"].purse == 4800
    assert res.finals["CSK"].squad_size == 19 and res.finals["CSK"].purse == -50


def test_later_failures_tagged_follow_on(make_dataset):
    res = run(
        make_dataset,
        [
            sale_row(1, buyer="CSK", price="200", base="200"),
            sale_row(2, buyer="CSK", price="100", base="100"),
        ],
        teams(CSK={"purse": "130", "retained": "14"}),
    )
    purse = fails(res, "purse", "CSK")
    reserve = fails(res, "reserve", "CSK")
    assert [f.result.follow_on for f in purse] == [False, True]
    assert [f.result.follow_on for f in reserve] == [False, True]


def test_missing_origin_applied_and_marked_incomplete(make_dataset):
    res = run(make_dataset, [sale_row(1, buyer="CSK", origin="")])
    assert res.finals["CSK"].squad_size == 19
    assert res.finals["CSK"].overseas_incomplete is True
    assert res.finals["MI"].overseas_incomplete is False
    assert any(p.seq == 1 and "origin" in p.message for p in res.data_problems)


def test_unsold_then_sold_accepted(make_dataset):
    res = run(
        make_dataset,
        [
            sale_row(1, status="UNSOLD", buyer="", price="", pid="x"),
            sale_row(2, buyer="CSK", pid="x"),
        ],
    )
    assert res.finals["CSK"].squad_size == 19 and not res.data_problems


def test_sold_twice_is_data_problem_not_applied(make_dataset):
    res = run(
        make_dataset,
        [
            sale_row(1, buyer="CSK", pid="x"),
            sale_row(2, buyer="MI", pid="x"),
        ],
    )
    assert res.finals["MI"].squad_size == 18 and res.finals["MI"].purse == 5000
    assert any(p.seq == 2 for p in res.data_problems)


def test_unknown_buyer_not_applied(make_dataset):
    res = run(make_dataset, [sale_row(1, buyer="Nowhere XI")])
    assert all(f.purse == 5000 and f.squad_size == 18 for f in res.finals.values())
    assert res.data_problems


def test_unsold_naming_team_fails_and_is_not_applied(make_dataset):
    res = run(make_dataset, [sale_row(1, status="UNSOLD", buyer="CSK", price="")])
    assert len(fails(res, "sale_outcome", "CSK")) == 1
    assert res.finals["CSK"].squad_size == 18


def test_ninth_overseas_follow_on_for_indian_buy(make_dataset):
    res = run(
        make_dataset,
        [sale_row(1, buyer="CSK", origin="indian")],
        teams(CSK={"retained_os": "9"}),
    )
    flags = [f.result.follow_on for f in fails(res, "overseas", "CSK")]
    assert flags == [False, True]  # starting-state breach, then the sale


def test_no_starting_purse_is_unknown_throughout(make_dataset):
    res = run(
        make_dataset,
        [sale_row(1, buyer="CSK"), sale_row(2, buyer="CSK")],
        teams(CSK={"purse": ""}),
    )
    unknown = {
        f.result.rule
        for f in res.findings
        if f.result.status == UNKNOWN and f.result.team == "CSK"
    }
    assert {"purse", "reserve"} <= unknown
    assert res.margins["CSK"]["purse_headroom"].value is None


def test_starting_state_over_cap_reported_before_sales(make_dataset):
    res = run(make_dataset, [sale_row(1, buyer="MI")], teams(CSK={"retained": "26"}))
    (f,) = fails(res, "squad_max", "CSK")
    assert f.scope == "start" and f.seq is None


def test_short_squad_one_final_violation(make_dataset):
    res = run(make_dataset, [sale_row(1, buyer="CSK")], teams(CSK={"retained": "16"}))
    assert len(fails(res, "squad_min", "CSK")) == 1


def test_purse_cross_check(make_dataset):
    sales = [sale_row(1, buyer="CSK", price="100")]
    ok = run(make_dataset, sales, teams(CSK={"purse": "145", "final": "0.45 Cr"}))
    bad = run(make_dataset, sales, teams(CSK={"purse": "145", "final": "7.65 Cr"}))
    assert ok.purse_questions == []
    (q,) = bad.purse_questions
    assert (q.team, q.computed, q.published) == ("CSK", 45, 765)


def test_estimates_when_row_order_is_not_lot_order(make_dataset):
    sales = [sale_row(1, buyer="CSK", price="100")]
    t = teams(CSK={"purse": "130", "retained": "14"})
    est = run(make_dataset, sales, t, lot_order=False)
    real = run(make_dataset, sales, t, lot_order=True)
    assert est.margins_estimated and not real.margins_estimated
    assert all(f.estimate for f in fails(est, "reserve"))
    assert not any(f.estimate for f in fails(real, "reserve"))


def test_margins_track_tightest(make_dataset):
    res = run(
        make_dataset,
        [
            sale_row(1, buyer="CSK", price="1000", base="1000"),
            sale_row(2, buyer="CSK", price="100"),
        ],
        teams(CSK={"purse": "1500"}),
    )
    m = res.margins["CSK"]["purse_headroom"]
    assert (m.value, m.seq) == (400, 2)
