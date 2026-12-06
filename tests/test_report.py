from pathlib import Path

from conftest import sale_row

from auction.__main__ import main

FIXTURES = Path(__file__).parent / "fixtures"
SMALL = FIXTURES / "small"


def test_report_matches_expected_file(tmp_path):
    out = tmp_path / "r.md"
    assert main(["replay", str(SMALL), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == (
        FIXTURES / "small_expected_report.md"
    ).read_text(encoding="utf-8")


def test_report_lists_violation_details(capsys):
    assert main(["replay", str(SMALL)]) == 0
    text = capsys.readouterr().out
    assert "**purse** · CSK · Player 1 · seq 1" in text
    assert "remaining_after=-₹0.50 Cr" in text


def test_violations_exit_zero_and_load_error_exits_nonzero(make_dataset, capsys):
    bad = make_dataset([sale_row(1), sale_row(1, pid="x")])
    assert main(["replay", str(bad)]) == 1
    assert "duplicate seq" in capsys.readouterr().err


def test_rule_sources_section_lists_every_value(capsys):
    main(["replay", str(SMALL)])
    text = capsys.readouterr().out
    for name in (
        "purse_lakh",
        "squad_min",
        "squad_max",
        "overseas_cap",
        "min_base_price_lakh",
        "increment_tiers",
        "reserve_rule",
    ):
        assert f"| {name} |" in text
    assert "| spec |" in text


def test_findings_file_is_appended(make_dataset, capsys):
    d = make_dataset([sale_row(1)])
    (d / "findings.md").write_text("Rule X was wrong.\n")
    assert main(["replay", str(d)]) == 0
    assert capsys.readouterr().out.rstrip().endswith("## Findings\n\nRule X was wrong.")
