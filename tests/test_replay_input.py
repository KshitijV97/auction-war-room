import pytest
from conftest import sale_row, team_row

from auction.replay_input import LoadError, load_auction


def test_clean_fixture_loads(make_dataset):
    a = load_auction(make_dataset([sale_row(1), sale_row(2, buyer="MI")]))
    assert len(a.teams) == 10 and [s.seq for s in a.sales] == [1, 2]
    assert a.year == 2026 and a.row_order_is_lot_order is True
    assert a.teams["CSK"].starting_purse == 5000
    assert all(not s.problems for s in a.sales)


def test_alias_resolution(make_dataset):
    a = load_auction(
        make_dataset(
            [sale_row(1, buyer="RCB"), sale_row(2, buyer="Royal Challengers Bengaluru")]
        )
    )
    assert a.sales[0].buyer == a.sales[1].buyer == "RCB"


def test_unknown_buyer_is_data_problem(make_dataset):
    a = load_auction(make_dataset([sale_row(1, buyer="Nowhere XI")]))
    assert a.sales[0].buyer is None
    assert any("buyer" in p for p in a.sales[0].problems)


def test_duplicate_seq_fails_with_rows(make_dataset):
    with pytest.raises(LoadError, match=r"duplicate seq 1.*rows 2, 3"):
        load_auction(make_dataset([sale_row(1), sale_row(1, pid="x")]))


def test_missing_seq_fails(make_dataset):
    with pytest.raises(LoadError, match="seq"):
        load_auction(make_dataset([sale_row(1), sale_row("")]))


def test_missing_origin_is_data_problem(make_dataset):
    a = load_auction(make_dataset([sale_row(1, origin="")]))
    assert a.sales[0].origin is None
    assert any("origin" in p for p in a.sales[0].problems)


def test_money_formats_agree(make_dataset):
    a = load_auction(
        make_dataset(
            [
                sale_row(1, price="₹0.75 Cr", base="30"),
                sale_row(2, price="75", base="30"),
            ]
        )
    )
    assert a.sales[0].price == a.sales[1].price == 75


def test_unparseable_price_is_data_problem(make_dataset):
    a = load_auction(make_dataset([sale_row(1, price="TBD")]))
    assert a.sales[0].price is None and a.sales[0].problems


def test_unsold_row_needs_no_buyer_or_price(make_dataset):
    a = load_auction(make_dataset([sale_row(1, status="UNSOLD", buyer="", price="")]))
    assert not a.sales[0].problems


def test_missing_team_purse_is_none(make_dataset):
    teams = [team_row("CSK", purse="")] + [team_row(c) for c in ["MI"]]
    a = load_auction(make_dataset([], teams=teams))
    assert a.teams["CSK"].starting_purse is None


def test_sorted_by_seq(make_dataset):
    a = load_auction(make_dataset([sale_row(2), sale_row(1)]))
    assert [s.seq for s in a.sales] == [1, 2]


def test_unsupported_year_fails(make_dataset):
    with pytest.raises(LoadError, match="year"):
        load_auction(make_dataset([sale_row(1)], year=2031))


def test_missing_year_fails(make_dataset):
    with pytest.raises(LoadError, match="year"):
        load_auction(make_dataset([sale_row(1)], meta={"sources": []}))
