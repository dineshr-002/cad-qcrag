from app.models import BBox, Dimension, ExtractedDrawing, GDTFeature, TitleBlock
from app.pipeline.extract import _locator_prompt
from app.pipeline.validate import run_rules


def _complete_title_block(**overrides):
    base = {
        "drawing_number": "123",
        "revision": "A",
        "title": "Bracket",
        "material": "Steel",
        "scale": "1:1",
        "units": "mm",
        "drawn_by": "AB",
        "checked_by": "CD",
        "approved_by": "EF",
        "date": "2026-06-26",
        "company": "Acme",
    }
    base.update(overrides)
    return TitleBlock(**base)


def test_gdt_blank_tolerance_does_not_borrow_another_callout_box():
    drawing = ExtractedDrawing(
        title_block=_complete_title_block(),
        views=["Front", "Top"],
        notes=["Deburr all edges"],
        dimensions=[Dimension(value="10", tolerance="0.1", raw="10 +/- 0.1")],
        gdt=[
            GDTFeature(symbol="position", tolerance="0.1", datum="A", datums_used=["A"], raw="POS 0.1 A", bbox=BBox(x=0.1, y=0.1, w=0.05, h=0.03)),
            GDTFeature(symbol="flatness", tolerance="", has_tolerance_value=False, raw="FLATNESS"),
        ],
        datums=["A"],
        datums_defined=["A"],
        datums_referenced=["A"],
        tolerance_block="ISO 2768-m",
        projection_symbol="first_angle",
        has_border=True,
        raw_text="ISO 1101 ASME Y14.5 A4 sheet deburr finish rev",
    )

    issue = next(issue for issue in run_rules(drawing) if issue.rule_id == "GDT003")
    assert issue.bbox is None


def test_gdt_bad_datum_does_not_borrow_box_from_valid_callout():
    drawing = ExtractedDrawing(
        title_block=_complete_title_block(),
        views=["Front", "Top"],
        notes=["Deburr all edges"],
        dimensions=[Dimension(value="10", tolerance="0.1", raw="10 +/- 0.1")],
        gdt=[
            GDTFeature(symbol="position", tolerance="0.1", datum="A", datums_used=["A"], raw="POS 0.1 A", bbox=BBox(x=0.1, y=0.1, w=0.05, h=0.03)),
            GDTFeature(symbol="parallelism", tolerance="0.2", datum="B", datums_used=["B"], raw="PAR 0.2 B"),
        ],
        datums=["A"],
        datums_defined=["A"],
        datums_referenced=["A", "B"],
        tolerance_block="ISO 2768-m",
        projection_symbol="first_angle",
        has_border=True,
        raw_text="ISO 1101 ASME Y14.5 A4 sheet deburr finish rev",
    )

    issue = next(issue for issue in run_rules(drawing) if issue.rule_id == "GDT001")
    assert issue.bbox is None


def test_missing_hole_tolerance_does_not_borrow_box_from_non_hole_dimension():
    drawing = ExtractedDrawing(
        title_block=_complete_title_block(),
        views=["Front", "Top"],
        notes=["Deburr all edges"],
        dimensions=[
            Dimension(value="25", tolerance=None, raw="25", bbox=BBox(x=0.2, y=0.2, w=0.04, h=0.02)),
            Dimension(value="5", tolerance=None, raw="DIA 5"),
        ],
        tolerance_block=None,
        projection_symbol="first_angle",
        has_border=True,
        raw_text="A4 sheet deburr finish rev",
    )

    issue = next(issue for issue in run_rules(drawing) if issue.rule_id == "DIM008")
    assert issue.bbox is None


def test_oversized_location_box_is_dropped():
    drawing = ExtractedDrawing(
        title_block=_complete_title_block(material=None),
        locations={"material": BBox(x=0.0, y=0.0, w=0.6, h=0.4)},
    )

    issue = next(issue for issue in run_rules(drawing) if issue.rule_id == "TB001")
    assert issue.bbox is None


def test_locator_prompt_includes_available_context_hints():
    prompt = _locator_prompt(
        "Material specification missing",
        "Title Block",
        location_hint="material",
        issue_detail="No material is specified in the title block.",
        evidence_hint="AL 6061-T6",
    )

    assert 'Feature name: "Material specification missing"' in prompt
    assert 'Location hint: "material"' in prompt
    assert 'Observed extracted text/value: "AL 6061-T6"' in prompt
    assert 'Issue detail: "No material is specified in the title block."' in prompt
