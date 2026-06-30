"""Catalog of engineering standards referenced by the QC rulebook.

Used to (a) resolve short codes found in rule keywords to full titles and
(b) provide authoritative reference strings for the RAG layer. These are the
primary sources enumerated in rag.md.
"""
from __future__ import annotations

import re

# code -> human-readable title
STANDARDS: dict[str, str] = {
    "ASME Y14.5": "ASME Y14.5 — Dimensioning and Tolerancing (GD&T)",
    "ASME Y14.100": "ASME Y14.100 — Engineering Drawing Practices",
    "ISO 1101": "ISO 1101 — Geometrical tolerancing (form, orientation, location, run-out)",
    "ISO 7200": "ISO 7200 — Title blocks of technical product documentation",
    "ISO 286": "ISO 286 — System of limits and fits for linear sizes",
    "ISO 1302": "ISO 1302 — Indication of surface texture",
    "ISO 5459": "ISO 5459 — Datums and datum systems for GD&T",
    "ISO 8015": "ISO 8015 — Fundamentals, concepts, principles and rules (tolerancing principle)",
    "ISO 128": "ISO 128 — General principles of presentation (views, projection)",
    "ISO 129": "ISO 129 — Presentation of dimensions and tolerances",
    "ISO 2768": "ISO 2768 — General tolerances for linear/angular dimensions",
    "ISO 5455": "ISO 5455 — Scales on technical drawings",
    "ISO 5457": "ISO 5457 — Sizes and layout of drawing sheets",
    "ISO 13715": "ISO 13715 — Edges of undefined shape (burrs/edge break)",
}

# Recognises codes like "ISO 7200", "ASME Y14.5", "ISO 2768-m" inside free text.
_CODE_RE = re.compile(r"\b(ASME\s+Y14\.\d+|ISO\s+\d{2,4}(?:-\w+)?)\b", re.IGNORECASE)


def normalize(code: str) -> str:
    """Normalise a raw code to the catalog key (strip suffix, fix spacing/case)."""
    code = re.sub(r"\s+", " ", code).strip().upper()
    code = code.replace("ASME Y", "ASME Y").replace("ISO", "ISO")
    base = re.sub(r"-\w+$", "", code)  # ISO 2768-m -> ISO 2768
    # Title-case the ASME Y prefix portion correctly
    base = base.replace("ASME Y14", "ASME Y14")
    return base


def title_for(code: str) -> str:
    key = normalize(code)
    return STANDARDS.get(key, key)


def extract_codes(text: str) -> list[str]:
    """Pull standard codes out of free text, normalised and de-duplicated."""
    out: list[str] = []
    for m in _CODE_RE.findall(text or ""):
        key = normalize(m)
        if key in STANDARDS and key not in out:
            out.append(key)
    return out
