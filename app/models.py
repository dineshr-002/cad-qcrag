"""Core data models for the CAD Drawing QC platform.

Design principles (per plan.md):
- Every extracted entity carries confidence + source + bbox
- Findings carry expected/found/confidence evidence
- NEEDS_REVIEW is a first-class verdict alongside PASS/FAIL
- DrawingType classification gates rule eligibility
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ── Enumerations ──────────────────────────────────────────────────────────────

class Severity(str, Enum):
    CRITICAL = "Critical"
    MAJOR    = "Major"
    MINOR    = "Minor"


class Verdict(str, Enum):
    """Per-finding verdict. NEEDS_REVIEW replaces blind FAIL for low-confidence."""
    FAIL         = "Fail"
    PASS         = "Pass"
    NEEDS_REVIEW = "Needs Review"
    SKIPPED      = "Skipped"


class DrawingType(str, Enum):
    """Drawing classification used to gate rule applicability."""
    PART       = "Part"
    ASSEMBLY   = "Assembly"
    WELDMENT   = "Weldment"
    SCHEMATIC  = "Schematic"
    UNKNOWN    = "Unknown"


# ── Geometry ──────────────────────────────────────────────────────────────────

class BBox(BaseModel):
    """Normalised bounding box (0–1) origin top-left."""
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0

    @property
    def is_empty(self) -> bool:
        return self.w == 0 and self.h == 0


# ── Structured extraction entities ───────────────────────────────────────────

class ExtractedEntity(BaseModel):
    """Base for every entity extracted from the drawing.

    Every field extracted by Gemini becomes one of these so downstream
    modules never touch raw OCR output.
    """
    id:            str
    type:          str
    value:         Optional[str]   = None
    bbox:          Optional[BBox]  = None
    confidence:    float           = 1.0   # 0–1; <0.5 → NEEDS_REVIEW
    page:          int             = 1
    source:        str             = "gemini"  # "gemini" | "vector" | "rule"
    relationships: list[str]       = Field(default_factory=list)  # ids of related entities


class TitleBlockEntity(BaseModel):
    """Structured title block — one ExtractedEntity per field."""
    drawing_number: Optional[ExtractedEntity] = None
    revision:       Optional[ExtractedEntity] = None
    title:          Optional[ExtractedEntity] = None
    material:       Optional[ExtractedEntity] = None
    scale:          Optional[ExtractedEntity] = None
    units:          Optional[ExtractedEntity] = None
    drawn_by:       Optional[ExtractedEntity] = None
    checked_by:     Optional[ExtractedEntity] = None
    approved_by:    Optional[ExtractedEntity] = None
    mfg_by:         Optional[ExtractedEntity] = None
    qa_by:          Optional[ExtractedEntity] = None
    date:           Optional[ExtractedEntity] = None
    company:        Optional[ExtractedEntity] = None
    standard:       Optional[ExtractedEntity] = None
    finish:         Optional[ExtractedEntity] = None
    tolerance_note: Optional[ExtractedEntity] = None
    sheet:          Optional[ExtractedEntity] = None
    weight:         Optional[ExtractedEntity] = None

    def get(self, field: str) -> Optional[ExtractedEntity]:
        return getattr(self, field, None)

    def value_of(self, field: str) -> Optional[str]:
        e = self.get(field)
        return e.value if e else None

    def confidence_of(self, field: str) -> float:
        e = self.get(field)
        return e.confidence if e else 0.0


# ── Legacy flat models (kept for backward compat with rules / annotator) ──────

class TitleBlock(BaseModel):
    """Flat title block — populated from TitleBlockEntity for rule engine."""
    drawing_number: Optional[str] = None
    revision:       Optional[str] = None
    title:          Optional[str] = None
    material:       Optional[str] = None
    scale:          Optional[str] = None
    units:          Optional[str] = None
    drawn_by:       Optional[str] = None
    checked_by:     Optional[str] = None
    approved_by:    Optional[str] = None
    mfg_by:         Optional[str] = None
    qa_by:          Optional[str] = None
    date:           Optional[str] = None
    company:        Optional[str] = None
    standard:       Optional[str] = None
    finish:         Optional[str] = None
    tolerance_note: Optional[str] = None
    sheet:          Optional[str] = None
    weight:         Optional[str] = None

    @classmethod
    def from_entity(cls, tb: TitleBlockEntity) -> "TitleBlock":
        return cls(**{f: tb.value_of(f) for f in cls.model_fields})


class Dimension(BaseModel):
    value:      Optional[str]  = None
    tolerance:  Optional[str]  = None
    raw:        Optional[str]  = None
    location:   Optional[str]  = None
    bbox:       Optional[BBox] = None
    confidence: float          = 1.0


class GDTFeature(BaseModel):
    symbol:         Optional[str]  = None
    characteristic: Optional[str]  = None
    # normalized name: "flatness" | "straightness" | "circularity" | "cylindricity" |
    # "profile_of_a_line" | "profile_of_a_surface" | "perpendicularity" | "angularity" |
    # "parallelism" | "position" | "concentricity" | "symmetry" |
    # "circular_runout" | "total_runout"
    tolerance:      Optional[str]  = None
    datum:          Optional[str]  = None
    datums_used:    list[str]      = Field(default_factory=list)
    has_tolerance_value: bool      = False
    # default flipped to False (fail-safe): only extract.py explicitly sets this True
    # when a numeric tolerance magnitude was actually observed.
    raw:            Optional[str]  = None
    bbox:           Optional[BBox] = None
    confidence:     float          = 1.0


class Feature(BaseModel):
    kind:       Optional[str]  = None
    label:      Optional[str]  = None
    bbox:       Optional[BBox] = None
    confidence: float          = 1.0


# ── Drawing (canonical CAD JSON) ──────────────────────────────────────────────

class ExtractedDrawing(BaseModel):
    """Canonical CAD JSON — the single source of truth downstream.

    No module may read raw OCR after this point. Everything consumes
    structured entities from this model.
    """
    # Classification
    drawing_type:    DrawingType        = DrawingType.UNKNOWN
    classification_confidence: float   = 0.0

    # Title block (structured + flat for rule engine)
    title_block_entities: TitleBlockEntity = Field(default_factory=TitleBlockEntity)
    title_block:          TitleBlock       = Field(default_factory=TitleBlock)

    # Drawing content
    views:               list[str]        = Field(default_factory=list)
    notes:               list[str]        = Field(default_factory=list)
    dimensions:          list[Dimension]  = Field(default_factory=list)
    gdt:                 list[GDTFeature] = Field(default_factory=list)
    surface_finish:      list[str]        = Field(default_factory=list)
    datums_defined:      list[str]        = Field(default_factory=list)
    datums_referenced:   list[str]        = Field(default_factory=list)
    projection_symbol:   Optional[str]   = None
    tolerance_block:     Optional[str]   = None
    has_border:          Optional[bool]  = None
    raw_text:            Optional[str]   = None

    # Geometry
    features:            list[Feature]   = Field(default_factory=list)
    surface_finish_boxes: list[BBox]     = Field(default_factory=list)
    locations:           dict[str, BBox] = Field(default_factory=dict)
    decimal_styles_found: list[str]      = Field(default_factory=list)
    chamfer_angles:      list[dict[str, str | None]] = Field(default_factory=list)

    # Extraction quality
    extraction_confidence: float = 1.0   # overall confidence


# ── Evidence & Findings ───────────────────────────────────────────────────────

class Evidence(BaseModel):
    """What the rule expected vs. what was found — attached to every Issue."""
    expected:    Optional[str]   = None
    found:       Optional[str]   = None
    confidence:  float           = 1.0
    source:      str             = "rule"
    entity_id:   Optional[str]   = None
    grid_ref:    Optional[str]   = None


class Issue(BaseModel):
    """A single QC finding with full evidence tracing."""
    id:           str
    rule_id:      str
    severity:     Severity
    category:     str
    title:        str
    detail:       str
    verdict:      Verdict                = Verdict.FAIL
    location_key: Optional[str]         = None
    bbox:         Optional[BBox]        = None
    box_2d:       Optional[list[float]] = None
    advisory:     bool                  = False
    references:   list[str]             = Field(default_factory=list)
    recommendation: Optional[str]       = None
    reason:       Optional[str]         = None
    risk:         Optional[str]         = None
    evidence:     Optional[Evidence]    = None
    group:        Optional[str]         = None


# ── Result ────────────────────────────────────────────────────────────────────

class QCResult(BaseModel):
    """Complete output bundle."""
    drawing_id:      str
    drawing_type:    DrawingType              = DrawingType.UNKNOWN
    release_status:  str                      # "PASS" | "FAIL" | "NEEDS_REVIEW"
    score:           int
    counts:          dict[str, int]           = Field(default_factory=dict)
    needs_review_count: int                   = 0
    issues:          list[Issue]              = Field(default_factory=list)
    extracted:       ExtractedDrawing
    references:      list[str]               = Field(default_factory=list)
    annotated_image_path: Optional[str]      = None
    downloads:       dict[str, str]          = Field(default_factory=dict)

    def to_public(self) -> dict[str, Any]:
        data = self.model_dump(mode="json")
        from app.pipeline.boxes import bbox_to_box_2d

        for issue in data.get("issues", []):
            if issue.get("box_2d") is None and issue.get("bbox"):
                issue["box_2d"] = bbox_to_box_2d(BBox(**issue["bbox"]))
        return data