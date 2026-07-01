from app.models import ExtractedDrawing, TitleBlock
from app.pipeline.validate import run_rules


def _drawing(*, drawn_by="AB", checked_by="CD", approved_by="EF"):
    return ExtractedDrawing(
        title_block=TitleBlock(
            drawn_by=drawn_by,
            checked_by=checked_by,
            approved_by=approved_by,
            mfg_by="GH",
            qa_by="IJ",
            drawing_number="123",
            revision="A",
            title="Bracket",
            material="Steel",
            scale="1:1",
            units="mm",
            date="2026-06-26",
            company="Acme",
        ),
    )


def test_drawn_by_empty_only_flags_drawn_row():
    issues = run_rules(_drawing(drawn_by=""))
    rule_ids = {issue.rule_id for issue in issues}

    assert "TB007" in rule_ids
    assert "TB008" not in rule_ids

    drawn_issue = next(issue for issue in issues if issue.rule_id == "TB007")
    assert drawn_issue.location_key == "drawn_by"


def test_missing_checked_by_uses_combined_signoff_issue_without_duplicate():
    issues = run_rules(_drawing(checked_by=""))
    signoff_issues = [issue for issue in issues if issue.rule_id == "TB008"]

    assert len(signoff_issues) == 1
    assert all(issue.rule_id != "TB012" for issue in issues)

    bbox = signoff_issues[0].bbox
    assert bbox is not None
    assert bbox.y == 0.912
    assert abs(bbox.h - 0.022) < 1e-9


def test_missing_approved_by_uses_combined_signoff_issue():
    issues = run_rules(_drawing(approved_by=""))
    signoff_issues = [issue for issue in issues if issue.rule_id == "TB008"]

    assert len(signoff_issues) == 1
    bbox = signoff_issues[0].bbox
    assert bbox is not None
    assert bbox.y == 0.934
    assert abs(bbox.h - 0.022) < 1e-9


def test_missing_both_signoff_fields_unions_both_rows():
    issues = run_rules(_drawing(checked_by="", approved_by=""))
    signoff_issue = next(issue for issue in issues if issue.rule_id == "TB008")

    assert signoff_issue.bbox is not None
    assert signoff_issue.bbox.y == 0.912
    assert abs(signoff_issue.bbox.h - 0.044) < 1e-9
