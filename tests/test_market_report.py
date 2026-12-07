import sys
from pathlib import Path

from auction.__main__ import main
from auction.market.report import render_report

ROOT = Path(__file__).parent.parent
SMALL = ROOT / "tests" / "fixtures" / "small"


def test_report_labels_2025_a_diagnostic_and_has_a_verdict_per_type():
    text = render_report()
    assert "2025 (diagnostic)" in text
    for name in ("Price quantiles", "Buyer", "P(sold | shortlisted)"):
        assert any(line.startswith(f"- **{name}**") for line in text.splitlines()), name


def test_committed_report_is_reproduced_byte_for_byte(tmp_path):
    out = tmp_path / "r.md"
    assert main(["market-report", "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == (
        ROOT / "reports" / "market-model-baseline.md"
    ).read_text(encoding="utf-8")


def test_replay_runs_without_the_model_libraries(monkeypatch, tmp_path):
    for name in ("numpy", "scipy", "sklearn"):
        monkeypatch.setitem(sys.modules, name, None)
    for name in [m for m in sys.modules if m.startswith("auction.market")]:
        monkeypatch.delitem(sys.modules, name)
    assert main(["replay", str(SMALL), "--out", str(tmp_path / "r.md")]) == 0


def _floor_data(floor_years):
    import random

    from market_helpers import player, year

    out = {}
    for y in (2023, 2024, 2025):
        rnd = random.Random(y)
        rows = []
        for i in range(60):
            base = rnd.choice((20, 50, 100, 200))
            sold = rnd.random() < {20: 0.9, 50: 0.7, 100: 0.4, 200: 0.15}[base]
            rows.append(
                (player(f"{y}-{i}", base), sold, base * 2 if sold else None, "T0", True)
            )
        out[y] = year(y, rows, floor=y in floor_years, mega=y == 2025)
    return out


def test_report_gives_a_p_sold_verdict_when_2023_and_2024_have_floor_lists():
    text = render_report(_floor_data({2023, 2024, 2025}))
    assert "## P(sold | brought to the floor)" in text
    assert any(
        line.startswith("- **P(sold | brought to the floor)**: ")
        and "no verdict" not in line
        for line in text.splitlines()
    )


def test_report_marks_p_sold_diagnostic_without_a_variant_table():
    text = render_report(_floor_data({2024, 2025}))
    assert "diagnostic only, no verdict" in text
    assert text.count("Without 2025:") == 0
