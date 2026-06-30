"""Builds the RAG corpus: rule chunks + chunked QC-reference passages.

Per rag.md:
  * Rule chunks give the deterministic, rule_id-keyed retrieval (Step 7).
  * PDF passage chunks supply supporting standards context for hybrid search
    (Step 8). Each chunk carries metadata for filtered retrieval (Step 5).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import fitz

from app.pipeline.rules import all_rules
from app.rag import standards as std

QC_REFERENCE_PDF = "CAD_Drawing_QC_Reference (1).pdf"


@dataclass
class Document:
    id: str
    text: str
    metadata: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Rule chunks                                                                  #
# --------------------------------------------------------------------------- #

def _rule_standards(rule) -> list[str]:
    codes: list[str] = []
    for kw in rule.keywords:
        for code in std.extract_codes(kw):
            if code not in codes:
                codes.append(code)
    return codes


def build_rule_documents() -> list[Document]:
    docs: list[Document] = []
    for rule in all_rules():
        codes = _rule_standards(rule)
        refs = [std.title_for(c) for c in codes] or ["CAD Drawing QC Reference (55 Rules)"]
        text = (
            f"Rule {rule.id} — {rule.title}\n"
            f"Category: {rule.category}\n"
            f"Severity: {rule.severity.value}\n"
            f"Requirement: {rule.detail}\n"
            f"Recommended correction: {rule.recommendation}\n"
            f"Applicable standards: {', '.join(refs)}"
        )
        docs.append(
            Document(
                id=f"rule::{rule.id}",
                text=text,
                metadata={
                    "source": "rulebook",
                    "rule_id": rule.id,
                    "category": rule.category,
                    "severity": rule.severity.value,
                    "standards": codes,
                    "title": rule.title,
                },
            )
        )
    return docs


# --------------------------------------------------------------------------- #
# QC reference PDF chunks                                                      #
# --------------------------------------------------------------------------- #

_SECTION_RE = re.compile(r"^\s*\d+\W+([A-Z][A-Za-z].{2,80})$")


def _clean(text: str) -> str:
    # The export uses replacement chars for section/bullet/degree glyphs.
    text = text.replace("�", " ").replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text


def _read_pdf(path: str | Path) -> str:
    doc = fitz.open(path)
    try:
        return "\n".join(doc.load_page(i).get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def build_pdf_documents(
    path: str | Path = QC_REFERENCE_PDF,
    target_chars: int = 1800,
    overlap_chars: int = 200,
) -> list[Document]:
    if not Path(path).exists():
        return []

    raw = _clean(_read_pdf(path))
    lines = [ln.strip() for ln in raw.splitlines()]

    # Group lines into paragraphs while tracking the current section heading.
    blocks: list[tuple[str, str]] = []  # (section, paragraph)
    section = "General"
    buf: list[str] = []

    def flush():
        if buf:
            blocks.append((section, " ".join(buf).strip()))
            buf.clear()

    for ln in lines:
        if not ln:
            flush()
            continue
        m = _SECTION_RE.match(ln)
        if m:
            flush()
            section = m.group(1).strip()
            continue
        buf.append(ln)
    flush()

    # Pack paragraphs into ~target_chars chunks, keeping section context.
    docs: list[Document] = []
    cur_section = None
    cur: list[str] = []
    size = 0
    idx = 0

    def emit():
        nonlocal idx, cur, size
        if not cur:
            return
        body = " ".join(cur).strip()
        codes = std.extract_codes(body) or std.extract_codes(cur_section or "")
        docs.append(
            Document(
                id=f"pdf::{idx:03d}",
                text=f"[{cur_section}] {body}",
                metadata={
                    "source": "qc_reference",
                    "section": cur_section,
                    "standards": codes,
                },
            )
        )
        idx += 1
        # carry overlap tail
        tail = body[-overlap_chars:]
        cur = [tail] if overlap_chars else []
        size = len(tail)

    for sec, para in blocks:
        if cur_section is None:
            cur_section = sec
        if sec != cur_section and cur:
            emit()
            cur_section = sec
            cur, size = [], 0
        cur.append(para)
        size += len(para)
        if size >= target_chars:
            emit()

    emit()
    return docs


def build_corpus(pdf_path: str | Path = QC_REFERENCE_PDF) -> list[Document]:
    return build_rule_documents() + build_pdf_documents(pdf_path)
