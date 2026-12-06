import pytest

from auction.money import MoneyParseError, format_cr, parse_lakh


@pytest.mark.parametrize(
    "text,expected",
    [
        ("₹75 L", 75),
        ("75 lakh", 75),
        ("0.75 Cr", 75),
        ("₹25.2 Cr", 2520),
        ("1.25 Cr", 125),
        ("75", 75),
    ],
)
def test_parse_lakh(text, expected):
    assert parse_lakh(text) == expected


def test_format_cr():
    assert format_cr(1830) == "₹18.30 Cr"
    assert format_cr(30) == "₹0.30 Cr"


@pytest.mark.parametrize("text", ["", "TBD", "₹1.234 Cr", "   "])
def test_parse_errors(text):
    with pytest.raises(MoneyParseError):
        parse_lakh(text)
