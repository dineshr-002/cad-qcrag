"""Stage 3: QC validation — the 55 CAD QC rules.

Each rule inspects the ExtractedDrawing and returns True when the drawing is
NON-COMPLIANT (i.e. an issue should be raised). Rules are pure functions of the
extracted data so the engine stays testable and deterministic.

Rule IDs are grouped by category:
  TB  - Title block
  ST  - Standards / projection / format
  DIM - Dimensioning
  GDT - Geometric dimensioning & tolerancing
  SF  - Surface finish
  NT  - Notes / general
  FMT - Sheet format
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from app.config import settings
from app.models import BBox, DrawingType, ExtractedDrawing, Severity

# A predicate returns True when the rule is VIOLATED.
Predicate = Callable[[ExtractedDrawing], bool]
# A locator returns the precise box of the offending feature, or None.
Locator = Callable[[ExtractedDrawing], "BBox | None"]


@dataclass(frozen=True)
class Rule:
    id:              str
    category:        str
    severity:        Severity
    title:           str
    detail:          str
    recommendation:  str
    predicate:       Predicate
    location_key:    str | None            = None
    keywords:        tuple[str, ...]       = field(default_factory=tuple)
    locator:         Locator | None        = None
    advisory:        bool                  = False
    # ── new metadata fields (plan.md) ──────────────────────────────────────
    requires:        tuple[str, ...]       = field(default_factory=tuple)
    # entity field names that must be non-null for this rule to run
    drawing_types:   tuple[DrawingType, ...] = field(default_factory=tuple)
    # empty = applies to all types; populated = only those types
    min_confidence:  float                 = 0.0
    # if extraction confidence < this, return NEEDS_REVIEW instead of FAIL
    group:           str | None            = None
    # logical group for composite annotation (e.g. "Approval Block")
    list_only:       bool                  = False
    # True = catalog the finding but never block release
    reference_standard: str | None        = None
    expected_value:  str | None            = None
    # what the rule expects to find (for evidence objects)
    found_value_key: str | None            = None
    # key into ExtractedDrawing to retrieve detected value


# --- locators: pick the box of the specific offending feature ----------------

def _first_box(items) -> "BBox | None":
    for it in items:
        if getattr(it, "bbox", None) is not None:
            return it.bbox
    return None


def _hole_box_legacy(d: ExtractedDrawing) -> "BBox | None":
    for f in d.features:
        if (f.kind or "").lower() in {"hole", "circle", "bore", "counterbore", "slot"} and f.bbox:
            return f.bbox
        continue
        if x.bbox and ("ø" in (x.raw or "").lower() or "dia" in (x.raw or "").lower()):
            return x.bbox
    candidates = [
        x for x in d.dimensions
        if "dia" in (x.raw or "").lower() or "Ã¸" in (x.raw or "").lower()
    ]
    return next((x.bbox for x in candidates if x.bbox), None)


def _hole_box(d: ExtractedDrawing) -> "BBox | None":
    for f in d.features:
        if (f.kind or "").lower() in {"hole", "circle", "bore", "counterbore", "slot"} and f.bbox:
            return f.bbox
    candidates = [
        x for x in d.dimensions
        if "dia" in (x.raw or "").lower() or "\u00f8" in (x.raw or "").lower()
    ]
    return next((x.bbox for x in candidates if x.bbox), None)


def _angular_dim_box(d: ExtractedDrawing) -> "BBox | None":
    for x in d.dimensions:
        if x.bbox and ("°" in (x.raw or "") or "deg" in (x.raw or "").lower()):
            return x.bbox
    return None


def _gdt_blank_tol_box(d: ExtractedDrawing) -> "BBox | None":
    candidates = [g for g in d.gdt if _blank(g.tolerance)]
    return next((g.bbox for g in candidates if g.bbox), None)


def _gdt_bad_datum_box(d: ExtractedDrawing) -> "BBox | None":
    defined = set(d.datums_defined or [])
    candidates = [
        g for g in d.gdt
        if any(datum not in defined for datum in (g.datums_used or ([g.datum] if g.datum else [])))
    ]
    return next((g.bbox for g in candidates if g.bbox), None)


def _sf_box(d: ExtractedDrawing) -> "BBox | None":
    return d.surface_finish_boxes[0] if d.surface_finish_boxes else None


_TITLE_BLOCK_FALLBACK: dict[str, BBox] = {
    "drawn_by": BBox(x=0.06, y=0.890, w=0.16, h=0.022),
    "checked_by": BBox(x=0.06, y=0.912, w=0.16, h=0.022),
    "approved_by": BBox(x=0.06, y=0.934, w=0.16, h=0.022),
}


def _title_block_box(d: ExtractedDrawing, field: str) -> "BBox | None":
    box = d.locations.get(field)
    if box and (box.w > 0 or box.h > 0):
        return box

    entity = d.title_block_entities.get(field)
    if entity and entity.bbox and (entity.bbox.w > 0 or entity.bbox.h > 0):
        return entity.bbox

    fallback = _TITLE_BLOCK_FALLBACK.get(field)
    if fallback and (fallback.w > 0 or fallback.h > 0):
        return fallback
    return None


def _union_boxes(*boxes: "BBox | None") -> "BBox | None":
    valid = [box for box in boxes if box and (box.w > 0 or box.h > 0)]
    if not valid:
        return None
    x0 = min(box.x for box in valid)
    y0 = min(box.y for box in valid)
    x1 = max(box.x + box.w for box in valid)
    y1 = max(box.y + box.h for box in valid)
    return BBox(x=x0, y=y0, w=x1 - x0, h=y1 - y0)


def _signoff_block_box(d: ExtractedDrawing) -> "BBox | None":
    boxes = [
        _title_block_box(d, field)
        for field in ("checked_by", "approved_by")
        if _blank(getattr(d.title_block, field))
    ]
    return _union_boxes(*boxes) if boxes else None


# --- small helpers -----------------------------------------------------------

# Matches multi-sheet numbering such as "Sheet 1 of 2", "SH 1/2", "Sht. 1 OF 3".
_SHEET_NUM_RE = re.compile(r"\bsh(?:eet|t)?\.?\s*\d+\s*(?:of|/)\s*\d+\b", re.IGNORECASE)


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _empty(seq) -> bool:
    return not seq or len(seq) == 0


def _text(d: ExtractedDrawing) -> str:
    return (d.raw_text or "").lower()


def _has_any(d: ExtractedDrawing, *needles: str) -> bool:
    t = _text(d)
    return any(n.lower() in t for n in needles)


def _undefined_gdt_datums(d: ExtractedDrawing) -> set[str]:
    defined = set(d.datums_defined or [])
    referenced = set(d.datums_referenced or [
        datum
        for g in d.gdt
        for datum in (g.datums_used or ([g.datum] if g.datum else []))
    ])
    return {datum for datum in referenced if datum not in defined}


_FORM_CHARACTERISTICS = {"flatness", "straightness", "circularity", "cylindricity"}


def _gdt_missing_modifier(d: ExtractedDrawing) -> bool:
    for g in d.gdt:
        if (g.characteristic or "").lower() in _FORM_CHARACTERISTICS:
            continue
        text = (g.raw or "").lower()
        if not any(tok in text for tok in ("mmc", "lmc", "ⓜ", "ⓛ", "(m)", "(l)")):
            return True
    return False


def _material_needs_condition_note(material: str | None) -> bool:
    text = (material or "").strip().lower()
    if not text:
        return False
    if any(token in text for token in ("pla", "abs", "nylon", "petg", "poly", "plastic", "rubber")):
        return False
    return any(token in text for token in (
        "al", "aluminum", "aluminium", "steel", "stainless", "ss",
        "4140", "4340", "17-4", "17 4", "inconel", "ti", "titanium",
        "brass", "bronze", "cast iron",
    ))


def _dimension_location_key(dim) -> str | None:
    if dim.location and dim.location.strip():
        return dim.location.strip().lower()
    if dim.bbox:
        cx = round(dim.bbox.x + (dim.bbox.w / 2), 2)
        cy = round(dim.bbox.y + (dim.bbox.h / 2), 2)
        return f"{cx}:{cy}"
    return None


def _has_duplicate_dimensions(d: ExtractedDrawing) -> bool:
    seen: set[tuple[str, str]] = set()
    for dim in d.dimensions:
        value = (dim.raw or dim.value or "").strip().lower()
        location = _dimension_location_key(dim)
        if not value or not location:
            continue
        key = (value, location)
        if key in seen:
            return True
        seen.add(key)
    return False


# --- the rule set ------------------------------------------------------------

RULES: list[Rule] = [
    # ===================== TITLE BLOCK (TB) =====================
    Rule("TB001", "Title Block", Severity.CRITICAL,
         "Material specification missing",
         "No material is specified in the title block.",
         "Add the material specification (e.g. Al 6061-T6) to the title block.",
         lambda d: _blank(d.title_block.material),
         location_key="material", keywords=("title block", "material", "ISO 7200"),
         group="Title Block", reference_standard="ISO 7200",
         expected_value="Material grade/specification", found_value_key="material",
         min_confidence=0.6),
    Rule("TB002", "Title Block", Severity.CRITICAL,
         "Drawing number missing",
         "The drawing/part number is not present in the title block.",
         "Assign and add a unique drawing number in the title block.",
         lambda d: _blank(d.title_block.drawing_number),
         location_key="drawing_number", keywords=("drawing number", "title block", "ISO 7200"),
         group="Title Block", reference_standard="ISO 7200",
         expected_value="Unique drawing number", found_value_key="drawing_number",
         min_confidence=0.6),
    Rule("TB003", "Title Block", Severity.CRITICAL,
         "Revision missing",
         "No revision/issue identifier is present.",
         "Add a revision letter or number and maintain a revision history.",
         lambda d: _blank(d.title_block.revision),
         location_key="revision", keywords=("revision", "title block", "ISO 7200"),
         group="Title Block", reference_standard="ISO 7200",
         expected_value="Revision letter (A/B/C) or number", found_value_key="revision",
         min_confidence=0.6),
    Rule("TB004", "Title Block", Severity.MAJOR,
         "Drawing title missing",
         "The descriptive title of the part is missing.",
         "Add a concise descriptive title to the title block.",
         lambda d: _blank(d.title_block.title) and not _has_any(d, "title"),
         location_key="title", keywords=("title", "title block", "ISO 7200"),
         group="Title Block", reference_standard="ISO 7200",
         expected_value="Descriptive part title", found_value_key="title",
         min_confidence=0.5),
    Rule("TB005", "Title Block", Severity.MAJOR,
         "Scale not stated",
         "Drawing scale is not declared in the title block.",
         "State the scale (e.g. 1:1, 1:2) in the title block.",
         lambda d: _blank(d.title_block.scale),
         location_key="scale", keywords=("scale", "title block", "ISO 5455"),
         group="Title Block", reference_standard="ISO 5455",
         expected_value="Scale ratio (e.g. 1:1)", found_value_key="scale",
         min_confidence=0.5),
    Rule("TB006", "Title Block", Severity.MAJOR,
         "Units not stated",
         "Drawing units (mm/inch) are not declared.",
         "Declare the unit of measurement in the title block or general notes.",
         lambda d: _blank(d.title_block.units),
         location_key="units", keywords=("units", "millimetre", "ISO 129"),
         group="Title Block", reference_standard="ISO 129",
         expected_value="Unit declaration (mm/inch)", found_value_key="units",
         min_confidence=0.5),
    Rule("TB007", "Title Block", Severity.MINOR,
         "Drawn-by field empty",
         "The 'drawn by' field is not filled in.",
         "Record the draughtsperson in the title block.",
         lambda d: _blank(d.title_block.drawn_by),
         location_key="drawn_by", keywords=("drawn by", "title block"),
         group="Approval Block", reference_standard="ISO 7200",
         expected_value="Draughtsperson name/initials", found_value_key="drawn_by",
         min_confidence=0.4),
    Rule("TB008", "Title Block", Severity.MAJOR,
         "Approval/sign-off block incomplete",
         "The CHK'D and/or APPV'D sign-off rows are incomplete.",
         "Complete the checked-by and approved-by sign-off rows before release.",
         lambda d: _blank(d.title_block.checked_by) or _blank(d.title_block.approved_by),
         keywords=("checked by", "approved by", "approval", "sign-off", "title block"),
         locator=_signoff_block_box,
         group="Approval Block", reference_standard="ISO 7200",
         expected_value="Checked-by and approved-by sign-off entries",
         min_confidence=0.4),
    Rule("TB009", "Title Block", Severity.MAJOR,
         "Date missing",
         "No creation/issue date is present.",
         "Add the issue date to the title block.",
         lambda d: _blank(d.title_block.date),
         location_key="date", keywords=("date", "title block"),
         group="Title Block", reference_standard="ISO 7200",
         expected_value="Issue date (YYYY-MM-DD)", found_value_key="date",
         min_confidence=0.4),
    Rule("TB010", "Title Block", Severity.MINOR,
         "Company/owner missing",
         "Owning company or organisation is not identified.",
         "Add the company name or logo to the title block.",
         lambda d: _blank(d.title_block.company),
         location_key="company", keywords=("company", "title block", "ISO 7200"),
         group="Title Block", reference_standard="ISO 7200",
         expected_value="Company name or logo", found_value_key="company",
         min_confidence=0.4, list_only=True),
    Rule("TB011", "Title Block", Severity.MINOR,
         "Non-standard revision format",
         "Revision identifier does not follow a clean A/B/C or numeric format.",
         "Use a standard revision scheme (alphabetic A, B, C or numeric).",
         lambda d: bool(d.title_block.revision)
                   and not re.fullmatch(r"[A-Z]{1,2}|\d{1,2}", d.title_block.revision.strip()),
         location_key="revision", keywords=("revision", "format"),
         group="Title Block", reference_standard="ISO 7200", min_confidence=0.6),
    Rule("TB012", "Title Block", Severity.MAJOR,
         "Manufacturing/QA sign-off incomplete",
         "The MFG and/or QA sign-off rows are incomplete.",
         "Complete the manufacturing and quality-assurance sign-off rows before release.",
         lambda d: _blank(d.title_block.mfg_by) or _blank(d.title_block.qa_by),
         keywords=("mfg", "qa", "sign-off", "title block"),
         group="Approval Block", reference_standard="ISO 7200",
         expected_value="MFG and QA sign-off entries",
         min_confidence=0.4),
    # Weight rule from fix.md (labelled TB011 there); renumbered to TB015 because
    # TB011 is already taken by the revision-format rule above.
    Rule("TB015", "Title Block", Severity.MINOR,
         "Weight not stated",
         "Part weight is not declared in the title block.",
         "State the weight in the title block if required by your drawing standard.",
         lambda d: _blank(d.title_block.weight),
         location_key="weight", keywords=("weight", "title block"),
         group="Title Block", reference_standard="ISO 7200",
         expected_value="Weight value", found_value_key="weight",
         min_confidence=0.4, list_only=True),

    # ===================== STANDARDS / FORMAT (ST) =====================
    Rule("ST001", "Standards", Severity.MAJOR,
         "Projection symbol missing",
         "No first- or third-angle projection symbol is shown.",
         "Add the projection-method symbol near the title block.",
         lambda d: _blank(d.projection_symbol),
         location_key="projection_symbol", keywords=("projection", "first angle", "third angle", "ISO 128"),
         group="Projection", reference_standard="ISO 128",
         expected_value="First-angle or third-angle symbol", min_confidence=0.5),
    Rule("ST002", "Standards", Severity.MAJOR,
         "General tolerance block missing",
         "No general/default tolerance note is present.",
         "Add a general tolerance block (e.g. per ISO 2768-m).",
         lambda d: _blank(d.tolerance_block) and not _has_any(d, "iso 2768", "general tolerance"),
         location_key="tolerance_block", keywords=("general tolerance", "ISO 2768"),
         group="Tolerances", reference_standard="ISO 2768",
         expected_value="General tolerance block (ISO 2768-m or equivalent)"),
    Rule("ST003", "Standards", Severity.MINOR,
         "No standards reference",
         "Drawing does not reference any applicable standard (ISO/ASME).",
         "Reference the governing drawing standard (e.g. ASME Y14.5, ISO 128).",
         lambda d: not _has_any(d, "iso", "asme", "din", "ansi"),
         keywords=("standards", "ASME Y14.5", "ISO 128"),
         group="Standards", list_only=True),
    Rule("ST004", "Standards", Severity.MINOR,
         "Third-angle assumed but not declared",
         "Projection method could not be confirmed from the symbol.",
         "Explicitly show the projection symbol to avoid ambiguity.",
         lambda d: d.projection_symbol is None and len(d.views) >= 2,
         location_key="projection_symbol", keywords=("projection", "ISO 128"),
         advisory=True, group="Projection", reference_standard="ISO 128"),
    Rule("ST005", "Standards", Severity.MINOR,
         "Sheet size not declared",
         "Sheet size (A0-A4) is not indicated.",
         "Indicate the sheet size in the title block area.",
         lambda d: not _has_any(d, "a0", "a1", "a2", "a3", "a4", "ansi a", "ansi b"),
         keywords=("sheet size", "ISO 5457"),
         group="Title Block", reference_standard="ISO 5457", list_only=True),

    # ===================== SHEET FORMAT (FMT) =====================
    Rule("FMT001", "Format", Severity.MAJOR,
         "Drawing border/frame missing",
         "The sheet has no drawing frame/border.",
         "Add a standard drawing frame and border zone.",
         lambda d: d.has_border is False,
         keywords=("border", "frame", "ISO 5457")),
    Rule("FMT002", "Format", Severity.MINOR,
         "No views detected",
         "No orthographic or pictorial views were identified.",
         "Ensure at least one clearly labelled view is present.",
         lambda d: _empty(d.views),
         keywords=("views", "orthographic", "ISO 128")),
    Rule("FMT003", "Format", Severity.MINOR,
         "Single view only",
         "Only one view is present; geometry may be under-defined.",
         "Provide sufficient views to fully define the part.",
         lambda d: len(d.views) == 1,
         keywords=("views", "orthographic")),
    Rule("FMT004", "Format", Severity.MINOR,
         "Section views unlabelled",
         "A section appears present but cutting-plane labels were not detected.",
         "Label section views and their cutting planes (e.g. Section A-A).",
         lambda d: _has_any(d, "section") and not any("section" in v.lower() for v in d.views),
         keywords=("section view", "cutting plane", "ISO 128")),

    # ===================== DIMENSIONING (DIM) =====================
    Rule("DIM001", "Dimensioning", Severity.CRITICAL,
         "No dimensions present",
         "The drawing carries no dimensions.",
         "Add the dimensions required to manufacture the part.",
         lambda d: _empty(d.dimensions),
         keywords=("dimensions", "ISO 129")),
    Rule("DIM002", "Dimensioning", Severity.MAJOR,
         "Dimensions without tolerances",
         "Some dimensions have neither a specific nor a general tolerance.",
         "Apply tolerances to all dimensions or rely on a general tolerance block.",
         lambda d: bool(d.dimensions)
                   and _blank(d.tolerance_block)
                   and all(_blank(x.tolerance) for x in d.dimensions),
         keywords=("tolerance", "ISO 2768", "ISO 129"),
         locator=lambda d: _first_box(d.dimensions)),
    Rule("DIM003", "Dimensioning", Severity.MINOR,
         "Few dimensions for part complexity",
         "Very few dimensions relative to the number of views.",
         "Verify the part is fully dimensioned.",
         lambda d: bool(d.dimensions) and len(d.dimensions) < len(d.views),
         keywords=("dimensions", "complete"), advisory=True),
    Rule("DIM004", "Dimensioning", Severity.MAJOR,
         "Mixed units suspected",
         "Both metric and imperial markers appear in dimension text.",
         "Use a single consistent unit system throughout.",
         lambda d: _has_any(d, "mm") and _has_any(d, '"', " in", "inch"),
         keywords=("units", "consistency", "ISO 129")),
    Rule("DIM005", "Dimensioning", Severity.MINOR,
         "Duplicate dimensions suspected",
         "Repeated identical dimension values may indicate double-dimensioning.",
         "Avoid redundant dimensioning of the same feature.",
         _has_duplicate_dimensions,
         keywords=("redundant", "double dimensioning"), advisory=True),
    Rule("DIM006", "Dimensioning", Severity.MINOR,
         "No datum/origin reference for dimensions",
         "Dimensions present but no datum reference detected.",
         "Establish dimensioning datums for consistent measurement.",
         lambda d: bool(d.dimensions) and _empty(d.datums_defined),
         keywords=("datum", "baseline dimensioning", "ASME Y14.5"),
         advisory=True),

    # ===================== GD&T (GDT) =====================
    Rule("GDT001", "GD&T", Severity.MAJOR,
         "GD&T uses undefined datums",
         "A GD&T callout references a datum that is not defined on the drawing.",
         "Define all referenced datums with datum feature symbols.",
         lambda d: bool(_undefined_gdt_datums(d)),
         keywords=("GD&T", "datum", "ASME Y14.5", "ISO 5459"),
         locator=_gdt_bad_datum_box,
         advisory=True),
    Rule("GDT002", "GD&T", Severity.MINOR,
         "Datums defined but unused",
         "Datum features are defined but no GD&T references them.",
         "Reference defined datums in geometric tolerances or remove them.",
         lambda d: bool(d.datums_defined) and bool(d.gdt) and not bool(d.datums_referenced),
         keywords=("datum", "GD&T", "ASME Y14.5"),
         locator=lambda d: _first_box(d.gdt)),
    Rule("GDT003", "GD&T", Severity.MINOR,
         "GD&T without tolerance value",
         "A geometric callout is missing its tolerance value.",
         "Provide a tolerance value for every geometric characteristic.",
         lambda d: any(not g.has_tolerance_value or _blank(g.tolerance) for g in d.gdt),
         keywords=("GD&T", "tolerance", "ISO 1101"),
         locator=_gdt_blank_tol_box),
    Rule("GDT004", "GD&T", Severity.MINOR,
         "No GD&T on a tolerance-critical part",
         "Tight tolerances exist but no geometric tolerancing is applied.",
         "Consider geometric tolerancing for form/orientation control.",
         lambda d: _empty(d.gdt) and any(x.tolerance for x in d.dimensions),
         keywords=("GD&T", "ISO 1101", "ASME Y14.5"),
         advisory=True),

    # ===================== SURFACE FINISH (SF) =====================
    Rule("SF001", "Surface Finish", Severity.MAJOR,
         "No surface finish specified",
         "No surface texture/roughness requirement is given.",
         "Specify surface finish (e.g. Ra 3.2) where it matters, or a general note.",
         lambda d: _empty(d.surface_finish) and not _has_any(d, "ra ", "surface", "roughness"),
         keywords=("surface finish", "roughness", "ISO 1302")),
    Rule("SF002", "Surface Finish", Severity.MINOR,
         "Surface finish lacks Ra/Rz parameter",
         "A finish symbol appears without a numeric Ra/Rz value.",
         "Quantify surface finish with an Ra or Rz value.",
         lambda d: bool(d.surface_finish)
                   and not any(re.search(r"r[az]\s*\d", s.lower()) for s in d.surface_finish),
         keywords=("surface finish", "Ra", "Rz", "ISO 1302"),
         locator=_sf_box),

    # ===================== NOTES / GENERAL (NT) =====================
    Rule("NT001", "Notes", Severity.MINOR,
         "No general notes",
         "The drawing has no general notes section.",
         "Add general notes covering finish, deburring, and standards.",
         lambda d: _empty(d.notes),
         keywords=("general notes", "manufacturing")),
    Rule("NT002", "Notes", Severity.MINOR,
         "No deburr / edge-break note",
         "No instruction to break sharp edges or deburr.",
         "Add a note such as 'Break all sharp edges' / 'Deburr'.",
         lambda d: not _has_any(d, "deburr", "break", "sharp edge", "burr"),
         keywords=("deburr", "edge break", "ISO 13715")),
    Rule("NT003", "Notes", Severity.MINOR,
         "No finish/coating note",
         "No surface treatment or coating instruction present.",
         "Specify any required coating/plating or state 'none'.",
         lambda d: not _has_any(d, "coat", "plat", "anodize", "anodise", "paint", "finish"),
         keywords=("coating", "plating", "finish")),
    Rule("NT004", "Notes", Severity.MINOR,
         "No interpretation/standard note",
         "No note declaring the GD&T interpretation standard.",
         "Add a note such as 'Interpret per ASME Y14.5'.",
         lambda d: bool(d.gdt) and not _has_any(d, "y14.5", "iso 1101", "interpret"),
         keywords=("interpretation", "ASME Y14.5", "ISO 8015")),

    # ===================== CONSISTENCY / CROSS-CHECK =====================
    Rule("XC001", "Consistency", Severity.MAJOR,
         "Revision present without revision note",
         "A revision is shown but no revision description/history is present.",
         "Maintain a revision block describing each change.",
         lambda d: bool(d.title_block.revision) and not _has_any(d, "rev", "revision", "change"),
         keywords=("revision history", "ECO", "change control")),
    Rule("XC002", "Consistency", Severity.MINOR,
         "Material stated but no heat-treatment note",
         "Material is specified but no heat-treat/temper condition is noted.",
         "State temper/heat-treatment where relevant (e.g. T6).",
         lambda d: _material_needs_condition_note(d.title_block.material)
                   and not _has_any(d, "t6", "t4", "anneal", "harden", "temper", "heat"),
         keywords=("heat treatment", "temper", "material")),
    Rule("XC003", "Consistency", Severity.MINOR,
         "No tolerancing standard for GD&T units",
         "GD&T present but units of the part not declared.",
         "Declare units so geometric tolerances are unambiguous.",
         lambda d: bool(d.gdt) and _blank(d.title_block.units),
         keywords=("units", "GD&T", "ISO 129")),
]


# ----- Programmatically extend to the full 55-rule checklist -----------------
# Additional granular title-block / format completeness checks. These keep each
# rule atomic (one concern, one finding) as required by the spec.

_EXTRA: list[Rule] = [
    Rule("TB013", "Title Block", Severity.MINOR,
         "Sheet number (n of m) missing",
         "Multi-sheet numbering (Sheet X of Y) not found.",
         "Add sheet numbering even for single-sheet drawings.",
         lambda d: _blank(d.title_block.sheet)
                   and not _has_any(d, "sheet", "sh ")
                   and not _SHEET_NUM_RE.search(d.raw_text or ""),
         location_key="sheet", found_value_key="sheet",
         keywords=("sheet number", "ISO 7200")),
    Rule("ST006", "Standards", Severity.MINOR,
         "No tolerancing principle declared",
         "Independency/envelope principle (ISO 8015) not stated.",
         "Declare the tolerancing principle (e.g. ISO 8015).",
         lambda d: bool(d.gdt) and not _has_any(d, "iso 8015", "independency", "envelope"),
         keywords=("ISO 8015", "tolerancing principle")),
    Rule("DIM007", "Dimensioning", Severity.MINOR,
         "Angular dimensions without tolerance",
         "Angular dimensions present without an explicit angular tolerance.",
         "Apply angular tolerances or cover them in the general block.",
         lambda d: any("°" in (x.raw or "") or "deg" in (x.raw or "").lower() for x in d.dimensions)
                   and _blank(d.tolerance_block),
         keywords=("angular tolerance", "ISO 2768"),
         locator=_angular_dim_box),
    Rule("DIM008", "Dimensioning", Severity.MINOR,
         "Hole/diameter without tolerance",
         "Diameter callouts present without fit/tolerance.",
         "Specify hole tolerances or fits (e.g. H7).",
         lambda d: any("Ã¸" in (x.raw or "").lower() or "dia" in (x.raw or "").lower()
                       for x in d.dimensions)
                   and all(_blank(x.tolerance) for x in d.dimensions)
                   and _blank(d.tolerance_block),
         keywords=("hole tolerance", "fit", "ISO 286"),
         locator=_hole_box),
    Rule("GDT005", "GD&T", Severity.MINOR,
         "No material condition modifier",
         "GD&T present but no MMC/LMC modifier where it may be appropriate.",
         "Review whether MMC/LMC modifiers apply to features of size.",
         _gdt_missing_modifier,
         keywords=("MMC", "LMC", "ASME Y14.5"),
         locator=lambda d: _first_box(d.gdt),
         advisory=True),
    Rule("SF003", "Surface Finish", Severity.MINOR,
         "No general surface-finish note",
         "Specific finishes given but no 'all surfaces' default.",
         "Add a default 'all over' surface-finish note.",
         lambda d: bool(d.surface_finish) and not _has_any(d, "all", "general", "unless"),
         keywords=("surface finish", "general note", "ISO 1302"),
         locator=_sf_box),
    Rule("NT005", "Notes", Severity.MINOR,
         "No 'unless otherwise specified' clause",
         "Default/UOS clause for general requirements is absent.",
         "Add a 'Unless otherwise specified' general clause.",
         lambda d: not _has_any(d, "unless otherwise", "uos", "u.o.s"),
         keywords=("unless otherwise specified", "general notes")),
    Rule("NT006", "Notes", Severity.MINOR,
         "No cleanliness/handling note",
         "No note on cleanliness, packaging or handling.",
         "Add handling/cleanliness notes if relevant to the part.",
         lambda d: settings.required_cleanliness_note and not _has_any(d, "clean", "packag", "handl"),
         keywords=("cleanliness", "handling")),
    Rule("FMT005", "Format", Severity.MINOR,
         "No zone/grid reference system",
         "Sheet has no alphanumeric zoning for feature location.",
         "Add zone grid references for larger sheets.",
         lambda d: d.has_border is True
                   and not _has_any(d, "zone")
                   and not any(c in (d.raw_text or "") for c in "ABCDEF")
                   and not any(str(n) in (d.raw_text or "") for n in range(1, 5)),
         keywords=("zone", "grid", "ISO 5457")),
    Rule("ST007", "Standards", Severity.MINOR,
         "Inconsistent decimal separator",
         "Mixed decimal separators are used on the same drawing.",
         "Use a single decimal separator convention consistently throughout the drawing.",
         lambda d: "." in d.decimal_styles_found and "," in d.decimal_styles_found,
         keywords=("decimal mark", "ISO 129")),
    Rule("DIM009", "Dimensioning", Severity.MINOR,
         "Reference dimensions not bracketed",
         "Possible reference dimensions not clearly marked as reference.",
         "Place reference dimensions in parentheses ( ).",
         lambda d: any("ref" in (x.raw or "").lower() and "(" not in (x.raw or "")
                       for x in d.dimensions),
         keywords=("reference dimension", "ASME Y14.5")),
    Rule("GDT006", "GD&T", Severity.MINOR,
         "Datum targets not specified",
         "Datums defined without datum target details where casting/forging.",
         "Specify datum targets for cast/forged datum surfaces.",
         lambda d: bool(d.datums_defined) and _has_any(d, "cast", "forg") and not _has_any(d, "target"),
         keywords=("datum target", "ASME Y14.5", "ISO 5459")),
    Rule("TB014", "Title Block", Severity.MINOR,
         "Projection symbol present but method ambiguous",
         "A projection indicator exists but first/third angle is unclear.",
         "Use the standard projection symbol unambiguously.",
         lambda d: _has_any(d, "projection") and _blank(d.projection_symbol),
         location_key="projection_symbol", keywords=("projection", "ISO 128")),
    Rule("NT007", "Notes", Severity.MINOR,
         "No inspection/QA note",
         "No inspection level or critical-characteristic note found.",
         "Add inspection requirements or mark critical characteristics.",
         lambda d: settings.required_inspection_note and not _has_any(d, "inspect", "critical", "cmm", "qa", "qc"),
         keywords=("inspection", "critical characteristic", "quality")),
    Rule("XC005", "Consistency", Severity.MINOR,
         "Material missing while finish specified",
         "A coating/finish is specified but base material is missing.",
         "Specify the base material before defining its finish.",
         lambda d: _blank(d.title_block.material)
                   and (bool(d.surface_finish) or _has_any(d, "coat", "plat", "anodi")),
         location_key="material", keywords=("material", "finish", "consistency")),
]

RULES.extend(_EXTRA)


def all_rules() -> list[Rule]:
    return list(RULES)


assert len({r.id for r in RULES}) == len(RULES), "Duplicate rule IDs detected"
