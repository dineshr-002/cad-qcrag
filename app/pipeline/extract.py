"""Stage 1-2: Drawing processing + engineering extraction via Gemini vision.

Sends the rendered drawing image to Gemini with a strict JSON schema prompt and
parses the result into an ExtractedDrawing. Locations (bounding boxes) are
requested in normalised 0-1 coordinates so the annotator can place markers.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import google.generativeai as genai
from PIL import Image

from app.config import settings
from app.models import (
    BBox,
    Dimension,
    DrawingType,
    ExtractedDrawing,
    ExtractedEntity,
    Feature,
    GDTFeature,
    TitleBlock,
    TitleBlockEntity,
)

EXTRACTION_PROMPT = """You are a senior mechanical drafting checker analysing an
engineering CAD drawing. Extract every piece of engineering information visible.

IMPORTANT: For every title block field include a confidence score (0.0-1.0):
- 1.0 = clearly visible, unambiguous text
- 0.7 = readable but partially obscured or small
- 0.4 = inferred or low legibility
- 0.0 = field cell visible but empty/blank

Also classify the drawing type: "Part", "Assembly", "Weldment", or "Schematic".

Return ONLY a single JSON object, no markdown fences:

{
  "drawing_type": "Part"|"Assembly"|"Weldment"|"Schematic",
  "drawing_type_confidence": 0.0-1.0,
  "title_block": {
    "drawing_number": {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "revision":       {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "title":          {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "material":       {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "scale":          {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "units":          {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "drawn_by":       {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "checked_by":     {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "approved_by":    {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "mfg_by":         {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "qa_by":          {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "date":           {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "company":        {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "standard":       {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "finish":         {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "tolerance_note": {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "sheet":          {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}},
    "weight":         {"value": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}}
  },
  "views": [string],
  "notes": [string],
  "dimensions": [
    {"value": string, "tolerance": string|null, "raw": string, "location": string|null, "confidence": 0.0-1.0,
     "bbox": {"x":0,"y":0,"w":0,"h":0}}
  ],
  "gdt": [
    {"symbol": string, "characteristic": string|null, "tolerance": string|null, "datum": string|null,
     "datums_used": [string], "has_tolerance_value": boolean, "raw": string, "confidence": 0.0-1.0,
     "bbox": {"x":0,"y":0,"w":0,"h":0}}
  ],
  "surface_finish": [string],
  "surface_finish_boxes": [{"x":0,"y":0,"w":0,"h":0}],
  "features": [
    {"kind": string, "label": string|null, "confidence": 0.0-1.0, "bbox": {"x":0,"y":0,"w":0,"h":0}}
  ],
  "datums_defined": [string],
  "datums_referenced": [string],
  "projection_symbol": "first_angle"|"third_angle"|null,
  "tolerance_block": string|null,
  "has_border": boolean,
  "decimal_styles_found": [string],
  "chamfer_angles": [{"value": string, "location": string|null}],
  "raw_text": string,
  "locations": {
    "title_block":      {"x":0,"y":0,"w":0,"h":0},
    "material":         {"x":0,"y":0,"w":0,"h":0},
    "revision":         {"x":0,"y":0,"w":0,"h":0},
    "drawing_number":   {"x":0,"y":0,"w":0,"h":0},
    "title":            {"x":0,"y":0,"w":0,"h":0},
    "scale":            {"x":0,"y":0,"w":0,"h":0},
    "units":            {"x":0,"y":0,"w":0,"h":0},
    "date":             {"x":0,"y":0,"w":0,"h":0},
    "drawn_by":         {"x":0,"y":0,"w":0,"h":0},
    "checked_by":       {"x":0,"y":0,"w":0,"h":0},
    "approved_by":      {"x":0,"y":0,"w":0,"h":0},
    "company":          {"x":0,"y":0,"w":0,"h":0},
    "standard":         {"x":0,"y":0,"w":0,"h":0},
    "finish":           {"x":0,"y":0,"w":0,"h":0},
    "sheet":            {"x":0,"y":0,"w":0,"h":0},
    "weight":           {"x":0,"y":0,"w":0,"h":0},
    "projection_symbol":{"x":0,"y":0,"w":0,"h":0},
    "tolerance_block":  {"x":0,"y":0,"w":0,"h":0}
  }
}

Rules:
- Use null value when a field is genuinely absent. confidence=0.0 when cell is empty/visible but blank.
- confidence=1.0 only when text is clearly legible and unambiguous.
- Coordinates are normalised 0-1 fractions of image width/height, origin top-left.
- Every bbox must tightly enclose its specific item. All-zero bbox = genuinely unlocatable.
- For datums_defined: include only datum letters that visibly have datum feature symbols on the drawing.
- For datums_referenced: include only datum letters that appear inside GD&T feature control frames.
- Do not infer missing datum symbols from referenced letters alone.
- characteristic: name the GD&T symbol type in plain English — one of: flatness, straightness,
  circularity, cylindricity, profile_of_a_line, profile_of_a_surface, perpendicularity,
  angularity, parallelism, position, concentricity, symmetry, circular_runout, total_runout.
- If multiple identical values exist on different features, use location to distinguish them.
- title vs drawing_number: these are DIFFERENT cells. drawing_number is the value in the cell
  labeled "DWG NO." / "DWG. NO." / "PART NO." — typically an alphanumeric identifier.
  title is the value in the cell labeled "TITLE:" — typically a descriptive name/function.
  Font size or visual prominence is NOT a reliable signal — always assign by which label's
  cell the text physically sits in, even if one field uses much larger text than the other.
  If a drawing has NO separate "TITLE:" cell and the DWG NO. cell holds the only name-like
  text, put that value in drawing_number and leave title null. Never duplicate the same
  value into both fields.
- gdt.tolerance: extract ONLY the leading numeric magnitude of the tolerance value (e.g. "0.3"
  from "0.3CZ", "0.2" from "0.2"), even if followed by zone qualifiers (CZ = composite zone),
  material-condition modifiers (Ⓜ/Ⓛ/Ⓢ), or datum references. Do not leave tolerance null just
  because the FCF contains additional symbols after the number. has_tolerance_value must be
  true whenever any numeric tolerance magnitude is visible in the FCF, regardless of
  accompanying modifiers or datum letters.
- surface_finish: each entry must be the FULL finish callout as one string, including the
  parameter (Ra/Rz/Ry) AND its numeric value together (e.g. "Rz 2.5", "Ra 3.2"), never split
  the symbol and its value into separate array entries. If a finish symbol has no numeric
  value at all, still include it as its own string (e.g. "finish symbol, no value").
- raw_text: concatenate ALL visible text on the sheet verbatim, exactly as printed — preserve
  original word order, casing, and punctuation. Do not paraphrase, summarize, reorder words,
  or "clean up" phrasing (e.g. keep "UNLESS SPECIFIED OTHERWISE" exactly as printed, do not
  normalize it to "unless otherwise specified"). Include title block labels, notes, dimension
  text, and callouts.
- datums_defined: include a letter ONLY if a triangular datum-feature symbol is anchored
  directly on a feature's surface, edge, or extension line — NOT on a dimension line, leader
  line, or general annotation/detail-view label. If the anchor point is ambiguous or unclear,
  exclude the letter from datums_defined.
"""


def _configure() -> None:
    if not settings.resolved_api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is not set. Add it to your .env file to enable extraction."
        )
    genai.configure(api_key=settings.resolved_api_key)


def _strip_json(text: str) -> str:
    """Remove accidental markdown fences and locate the JSON object."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.lstrip().startswith("json"):
            text = text.lstrip()[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    return text.strip()


def _bbox(box) -> BBox | None:
    """Parse a normalised bbox dict; return None when absent or all-zero."""
    if not isinstance(box, dict):
        return None
    x = float(box.get("x", 0) or 0)
    y = float(box.get("y", 0) or 0)
    w = float(box.get("w", 0) or 0)
    h = float(box.get("h", 0) or 0)
    if x == 0 and y == 0 and w == 0 and h == 0:
        return None
    return BBox(x=x, y=y, w=w, h=h)


def _tb_entity(field: str, raw: dict | None, field_key: str) -> ExtractedEntity | None:
    """Parse a structured title block field into an ExtractedEntity."""
    if not isinstance(raw, dict):
        # Legacy flat format: raw is a string value
        if raw is not None:
            return ExtractedEntity(id=f"TB_{field_key.upper()}", type=field_key,
                                   value=str(raw), confidence=1.0)
        return None
    value = raw.get("value")
    conf  = float(raw.get("confidence", 1.0))
    box   = _bbox(raw.get("bbox"))
    return ExtractedEntity(
        id=f"TB_{field_key.upper()}",
        type=field_key,
        value=value,
        bbox=box,
        confidence=conf,
        source="gemini",
    )


def _clean_datum(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip().upper()
    if not text:
        return None
    text = text.replace("DATUM", "").strip()
    m = text[:1]
    return m if m.isalpha() else None


_NUM_RE = re.compile(r"\d+(\.\d+)?")


def _dedupe_letters(values) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values or []:
        letter = _clean_datum(value)
        if letter and letter not in seen:
            seen.add(letter)
            result.append(letter)
    return result


def _parse(payload: dict) -> ExtractedDrawing:
    raw_tb = payload.get("title_block") or {}

    # ── Build structured TitleBlockEntity ────────────────────────────────────
    tb_fields = ["drawing_number", "revision", "title", "material", "scale",
                 "units", "drawn_by", "checked_by", "approved_by", "mfg_by", "qa_by",
                 "date", "company", "standard", "finish", "tolerance_note",
                 "sheet", "weight"]
    tb_entities_kwargs: dict = {}
    flat_kwargs: dict = {}
    for f in tb_fields:
        raw_field = raw_tb.get(f)
        entity = _tb_entity(f, raw_field, f)
        tb_entities_kwargs[f] = entity
        flat_kwargs[f] = entity.value if entity else None

    tb_entities = TitleBlockEntity(**tb_entities_kwargs)
    title_block  = TitleBlock(**flat_kwargs)

    # ── Drawing type classification ───────────────────────────────────────────
    raw_type = (payload.get("drawing_type") or "Unknown").strip()
    try:
        drawing_type = DrawingType(raw_type)
    except ValueError:
        drawing_type = DrawingType.UNKNOWN
    type_conf = float(payload.get("drawing_type_confidence", 0.0))

    dimensions = [
        Dimension(value=d.get("value"), tolerance=d.get("tolerance"),
                  raw=d.get("raw"), location=d.get("location"),
                  bbox=_bbox(d.get("bbox")),
                  confidence=float(d.get("confidence", 1.0)))
        for d in (payload.get("dimensions") or [])
        if isinstance(d, dict)
    ]
    gdt = [
        GDTFeature(symbol=g.get("symbol"), characteristic=g.get("characteristic"),
                   tolerance=g.get("tolerance"), datum=g.get("datum"),
                   datums_used=_dedupe_letters(g.get("datums_used") or [g.get("datum")]),
                   has_tolerance_value=bool(
                       g.get("has_tolerance_value")
                       or g.get("tolerance")
                       or _NUM_RE.search(g.get("raw") or "")
                       # fallback: pull a numeric magnitude straight out of the raw FCF text
                       # in case Gemini left tolerance null on a composite-zone callout
                       # (e.g. "0.3CZ") but the number is still visibly present in raw.
                   ),
                   raw=g.get("raw"),
                   bbox=_bbox(g.get("bbox")),
                   confidence=float(g.get("confidence", 1.0)))
        for g in (payload.get("gdt") or [])
        if isinstance(g, dict)
    ]

    # ── Overall extraction confidence = mean of tb + dimension + GD&T conf ────
    confidences = [e.confidence for e in tb_entities_kwargs.values() if e is not None]
    confidences += [dim.confidence for dim in dimensions]
    confidences += [g.confidence for g in gdt]
    extraction_confidence = sum(confidences) / len(confidences) if confidences else 1.0

    features = [
        Feature(kind=f.get("kind"), label=f.get("label"),
                bbox=_bbox(f.get("bbox")),
                confidence=float(f.get("confidence", 1.0)))
        for f in (payload.get("features") or [])
        if isinstance(f, dict)
    ]
    sf_boxes = [b for b in (_bbox(x) for x in (payload.get("surface_finish_boxes") or [])) if b]

    locations: dict = {}
    for key, box in (payload.get("locations") or {}).items():
        parsed = _bbox(box)
        if parsed is not None:
            locations[key] = parsed
    # Also pull bbox from structured tb entities into locations
    for f in tb_fields:
        e = tb_entities_kwargs.get(f)
        if e and e.bbox and not e.bbox.is_empty and f not in locations:
            locations[f] = e.bbox

    datums_defined = _dedupe_letters(payload.get("datums_defined") or [])
    datums_referenced = _dedupe_letters(payload.get("datums_referenced") or [
        datum
        for g in gdt
        for datum in (g.datums_used or ([g.datum] if g.datum else []))
    ])
    decimal_styles_found = [s for s in (payload.get("decimal_styles_found") or []) if str(s) in {".", ","}]
    chamfer_angles = []
    for item in (payload.get("chamfer_angles") or []):
        if isinstance(item, dict):
            value = item.get("value")
            location = item.get("location")
            if value is not None:
                chamfer_angles.append({
                    "value": str(value),
                    "location": None if location is None else str(location),
                })

    return ExtractedDrawing(
        drawing_type=drawing_type,
        classification_confidence=type_conf,
        title_block_entities=tb_entities,
        title_block=title_block,
        views=[str(v) for v in (payload.get("views") or [])],
        notes=[str(n) for n in (payload.get("notes") or [])],
        dimensions=dimensions,
        gdt=gdt,
        surface_finish=[str(s) for s in (payload.get("surface_finish") or [])],
        surface_finish_boxes=sf_boxes,
        features=features,
        datums_defined=datums_defined,
        datums_referenced=datums_referenced,
        projection_symbol=payload.get("projection_symbol"),
        tolerance_block=payload.get("tolerance_block"),
        has_border=payload.get("has_border"),
        decimal_styles_found=decimal_styles_found,
        chamfer_angles=chamfer_angles,
        raw_text=payload.get("raw_text"),
        locations=locations,
        extraction_confidence=extraction_confidence,
    )


def extract_drawing(image: Image.Image) -> ExtractedDrawing:
    """Run Gemini vision extraction on a drawing image."""
    _configure()
    model = genai.GenerativeModel(settings.gemini_extraction_model or settings.gemini_model)
    response = model.generate_content(
        [EXTRACTION_PROMPT, image],
        generation_config={
            "temperature": 0,
            "top_p": 1,
            "top_k": 1,
            "response_mime_type": "application/json",
        },
    )
    raw = _strip_json(response.text or "{}")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Gemini returned unparseable JSON: {exc}\n---\n{raw[:1000]}")
    return _parse(payload)


def _locator_prompt(
    issue_title: str,
    issue_category: str,
    *,
    location_hint: str | None = None,
    issue_detail: str | None = None,
    evidence_hint: str | None = None,
) -> str:
    context_lines = [
        "You are analyzing a CAD engineering drawing.",
        "",
        "Locate this specific feature on the drawing:",
        f'Feature name: "{issue_title}"',
        f'Feature type: "{issue_category}"',
    ]
    if issue_detail:
        context_lines.append(f'Issue detail: "{issue_detail}"')
    if location_hint:
        context_lines.append(f'Location hint: "{location_hint}"')
    if evidence_hint:
        context_lines.append(f'Observed extracted text/value: "{evidence_hint}"')

    context_lines.extend([
        "",
        "Return ONLY this JSON object. No markdown, no prose:",
        '{"box_2d": [y1, x1, y2, x2]}',
        "",
        "Rules:",
        "- Coordinates are normalized from 0 to 1000.",
        "- y1, x1 are the top-left corner of the feature.",
        "- y2, x2 are the bottom-right corner of the feature.",
        "- Use the location hint and observed text/value when provided.",
        "- If the feature is in the title block, return the exact title-block cell, not the whole title-block area.",
        '- If the feature cannot be located with confidence, return {"box_2d": null}.',
    ])
    return "\n".join(context_lines)


def locate_issue_on_drawing(
    image: Image.Image,
    issue_title: str,
    issue_category: str,
    *,
    location_hint: str | None = None,
    issue_detail: str | None = None,
    evidence_hint: str | None = None,
) -> list[float] | None:
    """Locate one known issue on the drawing as [y1, x1, y2, x2] in 0-1000 coords.

    This does not decide whether an issue exists. The deterministic rule engine
    already did that; this call only asks Gemini to locate the known issue.
    """
    prompt = _locator_prompt(
        issue_title,
        issue_category,
        location_hint=location_hint,
        issue_detail=issue_detail,
        evidence_hint=evidence_hint,
    )
    try:
        _configure()
        model = genai.GenerativeModel(settings.gemini_locator_model or settings.gemini_model)
        response = model.generate_content(
            [prompt, image],
            generation_config={
                "temperature": 0,
                "top_p": 1,
                "top_k": 1,
                "response_mime_type": "application/json",
            },
        )
        raw = _strip_json(response.text or "{}")
        data = json.loads(raw)
        box = data.get("box_2d")
        if (
            isinstance(box, list)
            and len(box) == 4
            and all(isinstance(v, (int, float)) and 0 <= float(v) <= 1000 for v in box)
        ):
            y1, x1, y2, x2 = [float(v) for v in box]
            if y2 > y1 and x2 > x1:
                return [y1, x1, y2, x2]
    except Exception:
        return None
    return None