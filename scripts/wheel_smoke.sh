#!/usr/bin/env bash
# Build the wheel, install it in a fresh environment outside the checkout, and
# check that it loads its bundled rule files and replays the 2026 auction.
# The replay dataset is caller-supplied input, so it is read from the checkout;
# the rule files must come from the installed package.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

uv build --wheel --quiet --out-dir "$work/dist" "$repo"
uv venv --quiet --python "${PYTHON:-3.12}" "$work/venv"
wheel="$(ls "$work"/dist/*.whl)"
uv pip install --quiet --python "$work/venv/bin/python" "${wheel}[model]"

cd "$work"  # nothing from the checkout is importable from here
"$work/venv/bin/python" - <<'PY'
from pathlib import Path

import auction
from auction.rules import RULES_DIR, load_rules
from auction.valuation.scoring import load_scoring

package = Path(auction.__file__).resolve().parent
assert RULES_DIR == package / "_rules", f"rules not bundled: {RULES_DIR}"
for year in (2023, 2024, 2025, 2026, 2027):
    load_rules(year)
load_scoring()
print(f"installed wheel loads rules 2023-2027 and the scoring table from {RULES_DIR}")
PY
"$work/venv/bin/python" -m auction replay "$repo/data/2026" --out "$work/report.md"
diff "$repo/reports/2026-mini-auction-replay.md" "$work/report.md"
echo "installed wheel replays 2026 and matches the committed report"
