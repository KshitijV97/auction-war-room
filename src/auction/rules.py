"""Per-year rule sets loaded from sourced JSON files."""

import itertools
import json
from dataclasses import dataclass
from pathlib import Path


def _default_rules_dir() -> Path:
    """The rule files: bundled in an installed wheel, else the checkout's rules/.

    The wheel copies the repository's ``rules/`` into ``auction/_rules`` at build
    time (see ``pyproject.toml``), so both paths hold the same files. Pass
    ``rules_dir`` to the loaders to read rule files from anywhere else.
    """
    here = Path(__file__).resolve()
    bundled = here.parent / "_rules"
    return bundled if bundled.is_dir() else here.parents[2] / "rules"


RULES_DIR = _default_rules_dir()
SOURCE_TYPES = {"official", "secondary", "spec", "assumption"}
_FIELDS = (
    "purse_lakh",
    "squad_min",
    "squad_max",
    "overseas_cap",
    "min_base_price_lakh",
    "increment_tiers",
    "reserve_rule",
)


class RuleError(ValueError):
    pass


@dataclass(frozen=True)
class Source:
    source: str
    source_type: str


@dataclass(frozen=True)
class Tier:
    lower: int
    upper: int | None
    step: int


@dataclass(frozen=True)
class RuleSet:
    year: int
    purse_lakh: int
    squad_min: int
    squad_max: int
    overseas_cap: int
    min_base_price_lakh: int
    increment_tiers: tuple[Tier, ...]
    reserve_rule: str
    sources: dict[str, Source]

    def reserve_needed(self, squad_size: int) -> int:
        """Purse that must stay in hand to fill every slot short of the minimum squad."""
        return max(0, self.squad_min - squad_size) * self.min_base_price_lakh

    def step_at(self, price: int) -> int:
        for tier in self.increment_tiers:
            if price >= tier.lower and (tier.upper is None or price < tier.upper):
                return tier.step
        raise RuleError(f"no increment tier covers price {price}")


def _entry(data: dict, field: str):
    entry = data.get(field)
    if not isinstance(entry, dict) or "value" not in entry:
        raise RuleError(f"{field}: missing entry or value")
    if not entry.get("source"):
        raise RuleError(f"{field}: missing source")
    if entry.get("source_type") not in SOURCE_TYPES:
        raise RuleError(f"{field}: source_type must be one of {sorted(SOURCE_TYPES)}")
    return entry["value"], Source(entry["source"], entry["source_type"])


def _tiers(raw) -> tuple[Tier, ...]:
    try:
        tiers = tuple(Tier(t["lower"], t["upper"], t["step"]) for t in raw)
    except (KeyError, TypeError) as exc:
        raise RuleError(f"increment_tiers: malformed tier ({exc})") from exc
    if not tiers or tiers[0].lower != 0:
        raise RuleError("increment_tiers: must start at 0")
    for prev, cur in itertools.pairwise(tiers):
        if prev.upper is None or prev.upper != cur.lower:
            raise RuleError(
                f"increment_tiers: gap or overlap between {prev.lower} and {cur.lower}"
            )
    if tiers[-1].upper is not None:
        raise RuleError("increment_tiers: last tier must be open-ended")
    if any(t.step <= 0 for t in tiers):
        raise RuleError("increment_tiers: steps must be positive")
    return tiers


def load_rules_from_dict(data: dict) -> RuleSet:
    values, sources = {}, {}
    for field in _FIELDS:
        values[field], sources[field] = _entry(data, field)
    values["increment_tiers"] = _tiers(values["increment_tiers"])
    return RuleSet(year=data["year"], sources=sources, **values)


def load_rules(year: int, rules_dir: Path = RULES_DIR) -> RuleSet:
    if not rules_dir.is_dir():
        raise RuleError(f"rules directory not found: {rules_dir}")
    path = rules_dir / f"{year}.json"
    if not path.exists():
        raise RuleError(f"unsupported year: {year}")
    return load_rules_from_dict(json.loads(path.read_text()))
