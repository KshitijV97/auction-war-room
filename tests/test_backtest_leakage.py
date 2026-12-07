"""Pre-freeze checks that nothing fed to the 2026 scores comes from after the auction."""

from datetime import date

from auction.valuation.history import IPL, history, load_table
from auction.valuation.holdout import auction_date
from auction.valuation.identity import ACTIVITY_YEARS, years_before
from auction.valuation.predict import train_years_for

CUTOFF = date(2025, 12, 16)


def test_the_2026_cutoff_is_the_auction_date():
    assert auction_date(2026) == CUTOFF


def test_2026_history_stops_before_the_auction_and_has_no_2026_season_rows():
    rows = history(load_table(), 2026)
    assert max(r.date for r in rows) < CUTOFF
    assert not [r for r in rows if r.competition == IPL and r.season == "2026"]


def test_2026_is_valued_from_the_three_earlier_auctions_only():
    assert train_years_for(2026) == (2023, 2024, 2025)


def test_identity_activity_window_ends_at_the_cutoff():
    assert years_before(CUTOFF, ACTIVITY_YEARS) == date(2023, 12, 16)
