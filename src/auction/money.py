"""Money as integer lakh. 1 Cr = 100 lakh."""

import re
from decimal import Decimal, InvalidOperation


class MoneyParseError(ValueError):
    """A money string that cannot be turned into a whole number of lakh."""


_PATTERN = re.compile(
    r"^\s*₹?\s*(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>cr|crore|l|lakh|lakhs)?\s*$",
    re.IGNORECASE,
)


def parse_lakh(text: str) -> int:
    """Parse '₹75 L', '75 lakh', '0.75 Cr', '75' (bare = lakh) into integer lakh."""
    match = _PATTERN.match(text or "")
    if not match:
        raise MoneyParseError(f"cannot parse money value: {text!r}")
    try:
        value = Decimal(match["num"])
    except InvalidOperation as exc:  # pragma: no cover - regex guards this
        raise MoneyParseError(f"cannot parse money value: {text!r}") from exc
    unit = (match["unit"] or "l").lower()
    if unit.startswith("c"):
        value *= 100
    if value != value.to_integral_value():
        raise MoneyParseError(f"value finer than one lakh: {text!r}")
    return int(value)


def format_cr(lakh: int) -> str:
    sign = "-" if lakh < 0 else ""
    cr, rem = divmod(abs(lakh), 100)
    return f"{sign}₹{cr}.{rem:02d} Cr"
