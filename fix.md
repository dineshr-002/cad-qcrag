A. Remove the redundant datums field (fixes the datum-D false positive)
models.py — line ~178:
pythondatums:              list[str]        = Field(default_factory=list)   # ← DELETE this line
datums_defined:      list[str]        = Field(default_factory=list)
datums_referenced:   list[str]        = Field(default_factory=list)
Keep only datums_defined and datums_referenced — they're the only two concepts your rules actually distinguish between. datums is currently just a mirror of datums_defined (set that way in extract.py line 294), so it can never carry different information; keeping it invites exactly the kind of accidental or fallback that caused datum D to be treated as "defined."
extract.py — remove lines 264, 294 accordingly:
pythondatums_defined = _dedupe_letters(payload.get("datums_defined") or [])   # no more "or datums" fallback
...
return ExtractedDrawing(
    ...
    datums_defined=datums_defined,
    datums_referenced=datums_referenced,
    # datums=... ← DELETE this line
    ...
)
Also delete "datums": [string] from the JSON schema block (line 75) — Gemini shouldn't be asked to fill a field you're throwing away.
rules.py — every place that does d.datums_defined or d.datums becomes just d.datums_defined:

_undefined_gdt_datums (line 183)
_gdt_bad_datum_box (line 109)
GDT002 predicate (line 453)
GDT006 predicate (line 624)

This will make pydantic (or your IDE) immediately flag any other stale reference to .datums you missed — that's a feature, not a nuisance.

B. Add a characteristic field to GDTFeature (fixes the GDT005 flatness false positive)
models.py — extend GDTFeature:
pythonclass GDTFeature(BaseModel):
    symbol:         Optional[str]  = None
    characteristic: Optional[str]  = None   # ← ADD: "flatness" | "position" | "profile" | "perpendicularity" | ...
    tolerance:      Optional[str]  = None
    datum:          Optional[str]  = None
    datums_used:    list[str]      = Field(default_factory=list)
    has_tolerance_value: bool      = True
    raw:            Optional[str]  = None
    bbox:           Optional[BBox] = None
    confidence:     float          = 1.0
extract.py — add to the JSON schema (line 66-68):
python"gdt": [
    {"symbol": string, "characteristic": string|null, "tolerance": string|null, "datum": string|null,
     "datums_used": [string], "has_tolerance_value": boolean, "raw": string, "confidence": 0.0-1.0,
     "bbox": {"x":0,"y":0,"w":0,"h":0}}
],
Add a Rules: line so Gemini fills it with a normalized name, not the raw symbol glyph:
- characteristic: name the GD&T symbol type in plain English — one of: flatness, straightness,
  circularity, cylindricity, profile_of_a_line, profile_of_a_surface, perpendicularity,
  angularity, parallelism, position, concentricity, symmetry, circular_runout, total_runout.
And populate it in _parse() (line 234-240):
pythongdt = [
    GDTFeature(symbol=g.get("symbol"), characteristic=g.get("characteristic"),
               tolerance=g.get("tolerance"), datum=g.get("datum"),
               ...
rules.py — this is exactly what my GDT005 fix from last turn needs; now g.characteristic is a real field instead of a guess:
python_FORM_CHARACTERISTICS = {"flatness", "straightness", "circularity", "cylindricity"}

def _gdt_missing_modifier(d: ExtractedDrawing) -> bool:
    for g in d.gdt:
        if (g.characteristic or "").lower() in _FORM_CHARACTERISTICS:
            continue
        text = (g.raw or "").lower()
        if not any(tok in text for tok in ("mmc", "lmc", "ⓜ", "ⓛ", "(m)", "(l)")):
            return True
    return False

C. Add weight, mfg_by, qa_by, sheet to the title block models
models.py — TitleBlockEntity already has sheet (line 82) but it's an orphan: nothing in extract.py populates it, and TitleBlock (the flat model rules actually read) doesn't have it at all. Fix both models together:
pythonclass TitleBlockEntity(BaseModel):
    drawing_number: Optional[ExtractedEntity] = None
    revision:       Optional[ExtractedEntity] = None
    title:          Optional[ExtractedEntity] = None
    material:       Optional[ExtractedEntity] = None
    scale:          Optional[ExtractedEntity] = None
    units:          Optional[ExtractedEntity] = None
    drawn_by:       Optional[ExtractedEntity] = None
    checked_by:     Optional[ExtractedEntity] = None
    approved_by:    Optional[ExtractedEntity] = None
    mfg_by:         Optional[ExtractedEntity] = None   # ← ADD
    qa_by:          Optional[ExtractedEntity] = None   # ← ADD
    date:           Optional[ExtractedEntity] = None
    company:        Optional[ExtractedEntity] = None
    standard:       Optional[ExtractedEntity] = None
    finish:         Optional[ExtractedEntity] = None
    tolerance_note: Optional[ExtractedEntity] = None
    sheet:          Optional[ExtractedEntity] = None
    weight:         Optional[ExtractedEntity] = None   # ← ADD

class TitleBlock(BaseModel):
    drawing_number: Optional[str] = None
    revision:       Optional[str] = None
    title:          Optional[str] = None
    material:       Optional[str] = None
    scale:          Optional[str] = None
    units:          Optional[str] = None
    drawn_by:       Optional[str] = None
    checked_by:     Optional[str] = None
    approved_by:    Optional[str] = None
    mfg_by:         Optional[str] = None   # ← ADD
    qa_by:          Optional[str] = None   # ← ADD
    date:           Optional[str] = None
    company:        Optional[str] = None
    standard:       Optional[str] = None
    finish:         Optional[str] = None
    tolerance_note: Optional[str] = None
    sheet:          Optional[str] = None   # ← ADD
    weight:         Optional[str] = None   # ← ADD
TitleBlock.from_entity needs no change — it already iterates cls.model_fields dynamically, so the new fields flow through automatically once TitleBlockEntity has matching names.
extract.py:

Schema block (line 44-59): add mfg_by, qa_by, weight entries in the same {"value":..., "confidence":..., "bbox":...} shape, and add sheet.
tb_fields list (line 199-201):

pythontb_fields = ["drawing_number", "revision", "title", "material", "scale",
             "units", "drawn_by", "checked_by", "approved_by", "mfg_by", "qa_by",
             "date", "company", "standard", "finish", "tolerance_note",
             "sheet", "weight"]

locations schema block (line 84-102): add "sheet" (already present at line 99, good) and "weight".

rules.py — now you can write real rules instead of the TB013 regex workaround:
pythonRule("TB011", "Title Block", Severity.MINOR,
     "Weight not stated",
     "Part weight is not declared in the title block.",
     "State the weight in the title block if required by your drawing standard.",
     lambda d: _blank(d.title_block.weight),
     location_key="weight", keywords=("weight", "title block"),
     group="Title Block", reference_standard="ISO 7200",
     expected_value="Weight value", found_value_key="weight",
     min_confidence=0.4, list_only=True),

Rule("TB012", "Title Block", Severity.MAJOR,
     "Manufacturing/QA sign-off incomplete",
     "The MFG and/or QA sign-off rows are incomplete.",
     "Complete the manufacturing and quality-assurance sign-off rows before release.",
     lambda d: _blank(d.title_block.mfg_by) or _blank(d.title_block.qa_by),
     keywords=("mfg", "qa", "sign-off", "title block"),
     group="Approval Block", reference_standard="ISO 7200",
     expected_value="MFG and QA sign-off entries",
     min_confidence=0.4),
And now TB013's sheet check can read the structured field first, falling back to the regex only if extraction genuinely returned nothing:
pythonRule("TB013", "Title Block", Severity.MINOR,
     "Sheet number (n of m) missing",
     "Multi-sheet numbering (Sheet X of Y) not found.",
     "Add sheet numbering even for single-sheet drawings.",
     lambda d: _blank(d.title_block.sheet)
               and not _has_any(d, "sheet", "sh ")
               and not _SHEET_NUM_RE.search(d.raw_text or ""),
     location_key="sheet", found_value_key="sheet",
     keywords=("sheet number", "ISO 7200")),

D. GDTFeature.has_tolerance_value defaults to True at the model level — silent masking risk
models.py line 128:
pythonhas_tolerance_value: bool  = True
This default is only safe because extract.py always explicitly sets it during parsing. But it's a landmine for any other code path that constructs a GDTFeature directly (tests, manual annotation, future features) — it'll silently assume a tolerance value exists unless someone remembers to override it. Flip the default to the safe direction:
pythonhas_tolerance_value: bool = False

E. Blend GD&T/dimension confidence into overall extraction_confidence
No model change needed here — ExtractedDrawing.extraction_confidence (line 189) is already a plain float, it's extract.py's computation (line 214-215) that's narrow. Just apply fix #7 from last turn.

Suggested apply order

models.py changes (A, B, C field additions, D default flip) — nothing downstream compiles cleanly until these land
extract.py — wire the new/removed fields through _parse(), update the prompt schema + Rules: section
rules.py — swap in the new characteristic-aware GDT005, drop .datums fallbacks, add TB011/TB012, upgrade TB013
validate.py — only the earlier GDT001 dynamic-detail tweak, independent of these model changes