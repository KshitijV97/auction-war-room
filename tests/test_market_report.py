import sys
from pathlib import Path

from auction.__main__ import main
from auction.market.report import render_report

ROOT = Path(__file__).parent.parent
SMALL = ROOT / "tests" / "fixtures" / "small"


def test_report_labels_2025_a_diagnostic_and_has_a_verdict_per_type():
    text = render_report()
    assert "2025 (diagnostic)" in text
    for name in ("Price quantiles", "Buyer", "P(sold)"):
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
