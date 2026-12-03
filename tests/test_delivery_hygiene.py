from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_current_acceptance_run_is_linked():
    runs = sorted((ROOT / "verifier/runs").glob("*local_acceptance.txt"))
    assert runs, "current local acceptance run is missing"
    result = (ROOT / "verifier/v1/result.md").read_text(encoding="utf-8")
    run = runs[-1].read_text(encoding="utf-8")
    assert runs[-1].name in result
    assert "39 passed" in run
    assert "20 km" in run
    assert "5 km" in run


def test_legacy_scaling_workbook_is_quarantined():
    workbook = ROOT / "scaling_financial_model.xlsx"
    if not workbook.exists():
        return
    notice = (ROOT / "docs/audit/legacy_scaling_model.md").read_text(encoding="utf-8")
    appendices = (ROOT / "docs/business_plan/14_appendices.md").read_text(encoding="utf-8")
    assert "unverified" in notice
    assert "не используется" in notice
    assert "outputs/financial_model.xlsx" in notice
    assert "../audit/legacy_scaling_model.md" in appendices
