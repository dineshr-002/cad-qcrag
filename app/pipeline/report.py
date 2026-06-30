"""Downloadable outputs: QC Report PDF, Annotated PDF, structured JSON.

The annotated image itself is produced in annotate.py; here we package the
findings into human- and machine-readable deliverables.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models import QCResult, Severity

_SEV_COLOR = {
    "Critical": colors.HexColor("#DC1E1E"),
    "Major": colors.HexColor("#E68C00"),
    "Minor": colors.HexColor("#2870D2"),
}


def write_json(result: QCResult, out_path: str | Path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result.to_public(), indent=2), encoding="utf-8")
    return str(out_path)


def build_qc_report_pdf(result: QCResult, out_path: str | Path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out_path), pagesize=A4,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            leftMargin=16 * mm, rightMargin=16 * mm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=18)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13, spaceBefore=10)
    body = styles["BodyText"]
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.grey)

    flow = []
    status_color = colors.HexColor("#1B8A3A") if result.release_status == "PASS" else colors.HexColor("#DC1E1E")
    flow.append(Paragraph("CAD Drawing QC Report", h1))
    flow.append(Paragraph(f"Drawing: <b>{result.extracted.title_block.drawing_number or '—'}</b> "
                          f"&nbsp;&nbsp; Rev: <b>{result.extracted.title_block.revision or '—'}</b> "
                          f"&nbsp;&nbsp; Material: <b>{result.extracted.title_block.material or '—'}</b>", small))
    flow.append(Spacer(1, 8))

    # Status + score banner
    banner = Table([[
        Paragraph(f'<font color="white"><b>RELEASE: {result.release_status}</b></font>',
                  ParagraphStyle("b", parent=body, fontSize=13, alignment=1)),
        Paragraph(f'<b>QC Score: {result.score}/100</b>',
                  ParagraphStyle("s", parent=body, fontSize=13, alignment=1)),
    ]], colWidths=[85 * mm, 85 * mm])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), status_color),
        ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#EEEEEE")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    flow.append(banner)

    # Issue summary
    c = result.counts
    flow.append(Paragraph("Issue Summary", h2))
    summary = Table([["Critical", "Major", "Minor"],
                     [str(c.get("Critical", 0)), str(c.get("Major", 0)), str(c.get("Minor", 0))]],
                    colWidths=[57 * mm] * 3)
    summary.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTSIZE", (0, 1), (-1, 1), 16),
        ("TEXTCOLOR", (0, 0), (0, 0), _SEV_COLOR["Critical"]),
        ("TEXTCOLOR", (1, 0), (1, 0), _SEV_COLOR["Major"]),
        ("TEXTCOLOR", (2, 0), (2, 0), _SEV_COLOR["Minor"]),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F4F4F4")),
    ]))
    flow.append(summary)

    # Annotated drawing
    if result.annotated_image_path and Path(result.annotated_image_path).exists():
        flow.append(Paragraph("Annotated Drawing", h2))
        with Image.open(result.annotated_image_path) as im:
            iw, ih = im.size
        max_w = 175 * mm
        max_h = 225 * mm   # keep within the page frame (legend makes the image tall)
        w = min(max_w, float(iw))
        h = w * ih / iw
        if h > max_h:       # too tall -> scale down to fit height
            h = max_h
            w = h * iw / ih
        flow.append(RLImage(result.annotated_image_path, width=w, height=h))

    # Detailed findings
    flow.append(Paragraph("Detailed Findings", h2))
    if not result.issues:
        flow.append(Paragraph("No issues detected. ✓", body))
    for n, issue in enumerate(result.issues, start=1):
        sev = _SEV_COLOR.get(issue.severity.value, colors.black)
        flow.append(Paragraph(
            f'[{n}] <font color="#{sev.hexval()[2:]}"><b>{issue.severity.value}</b></font> '
            f'· {issue.rule_id} — <b>{issue.title}</b>', body))
        rows = []
        if issue.reason:
            rows.append(["Reason", issue.reason])
        if issue.risk:
            rows.append(["Risk", issue.risk])
        if issue.recommendation:
            rows.append(["Recommendation", issue.recommendation])
        if issue.references:
            rows.append(["References", "; ".join(issue.references)])
        if rows:
            t = Table([[Paragraph(f"<b>{k}</b>", small), Paragraph(v, small)] for k, v in rows],
                      colWidths=[28 * mm, 147 * mm])
            t.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#DDDDDD")),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            flow.append(t)
        flow.append(Spacer(1, 4))

    # Engineering references
    if result.references:
        flow.append(Paragraph("Engineering References (retrieved via RAG)", h2))
        for ref in result.references:
            flow.append(Paragraph(f"• {ref}", small))

    doc.build(flow)
    return str(out_path)


def build_annotated_pdf(annotated_image_path: str | Path, out_path: str | Path) -> str:
    """Wrap the annotated drawing image in a single-page PDF."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(annotated_image_path) as im:
        rgb = im.convert("RGB")
        rgb.save(out_path, "PDF", resolution=200.0)
    return str(out_path)
