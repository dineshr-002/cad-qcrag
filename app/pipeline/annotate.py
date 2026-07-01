"""Stage 6: professional CAD visual annotation.

Matches the expected output style:
- White background throughout (no dark panel)
- Numbered callout bubbles ON the drawing with short label text beside them
- Leader lines with arrowhead pointing to the exact feature
- Detailed findings stay in the app sidebar/report instead of being burned in
- Dashed highlight borders on title-block missing fields
- Grid references (A-F, 1-4) on callout items
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.models import BBox, ExtractedDrawing, Issue, Severity
from app.pipeline.boxes import BOX_COORD_MAX, sanitize_bbox
from app.pipeline.imaging import enhance_colored_annotations

_SEV_RGB = {
    Severity.CRITICAL: (206, 41, 41),
    Severity.MAJOR: (225, 126, 0),
    Severity.MINOR: (204, 168, 0),
}
_SEV_NAME = {
    Severity.CRITICAL: "Critical",
    Severity.MAJOR: "Major",
    Severity.MINOR: "Minor",
}
_SEV_ORDER = {
    Severity.CRITICAL: 0,
    Severity.MAJOR: 1,
    Severity.MINOR: 2,
}
_WHITE = (255, 255, 255)
_BLACK = (20, 20, 20)
_GRAY = (105, 105, 105)
_LGRAY = (214, 214, 214)
_PANEL_BG = (248, 249, 252)

_TB_FALLBACK: dict[str, BBox] = {
    "title": BBox(x=0.52, y=0.885, w=0.30, h=0.040),
    "drawing_number": BBox(x=0.52, y=0.930, w=0.25, h=0.035),
    "revision": BBox(x=0.87, y=0.855, w=0.10, h=0.030),
    "material": BBox(x=0.30, y=0.930, w=0.20, h=0.035),
    "scale": BBox(x=0.52, y=0.960, w=0.12, h=0.030),
    "date": BBox(x=0.24, y=0.895, w=0.08, h=0.025),
    "drawn_by": BBox(x=0.06, y=0.890, w=0.16, h=0.022),
    "checked_by": BBox(x=0.06, y=0.912, w=0.16, h=0.022),
    "approved_by": BBox(x=0.06, y=0.934, w=0.16, h=0.022),
    "company": BBox(x=0.06, y=0.855, w=0.20, h=0.030),
    "sheet": BBox(x=0.87, y=0.960, w=0.10, h=0.030),
    "projection_symbol": BBox(x=0.82, y=0.885, w=0.06, h=0.045),
    "tolerance_block": BBox(x=0.05, y=0.855, w=0.22, h=0.060),
    "units": BBox(x=0.52, y=0.960, w=0.10, h=0.030),
}


def _font(size: int, bold: bool = False):
    tries = ("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")
    for name in tries:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _tsz(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int]:
    bb = draw.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0], bb[3] - bb[1]


def _fit(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    if _tsz(draw, text, font)[0] <= max_w:
        return text
    trimmed = text
    while trimmed and _tsz(draw, trimmed + "...", font)[0] > max_w:
        trimmed = trimmed[:-1]
    return (trimmed + "...") if trimmed else "..."


def _to_px(box: BBox, width: int, height: int) -> tuple[float, float, float, float]:
    return (box.x * width, box.y * height, (box.x + box.w) * width, (box.y + box.h) * height)


def _box2d_to_bbox(box_2d) -> BBox | None:
    """Convert an issue's 0-1000 [y1, x1, y2, x2] box back to a normalized BBox.

    Stage 5b of the pipeline already resolved every locatable issue to a box_2d
    (either from its bbox or from the Gemini locator). Reusing it here keeps the
    burned-in annotation aligned with the interactive frontend overlay instead of
    re-deriving positions from hardcoded fallbacks.
    """
    if not isinstance(box_2d, (list, tuple)) or len(box_2d) != 4:
        return None
    try:
        y1, x1, y2, x2 = (float(v) for v in box_2d)
    except (TypeError, ValueError):
        return None
    return sanitize_bbox(BBox(
        x=x1 / BOX_COORD_MAX,
        y=y1 / BOX_COORD_MAX,
        w=(x2 - x1) / BOX_COORD_MAX,
        h=(y2 - y1) / BOX_COORD_MAX,
    ))


def _resolve_box(issue: Issue, drawing: ExtractedDrawing) -> BBox | None:
    box = sanitize_bbox(issue.bbox)
    if box is None:
        box = _box2d_to_bbox(issue.box_2d)
    if box is None and issue.location_key:
        box = sanitize_bbox(drawing.locations.get(issue.location_key))
    if box is None and issue.location_key:
        box = sanitize_bbox(_TB_FALLBACK.get(issue.location_key))
    return box


def _grid_ref(box: BBox | None) -> str:
    if box is None:
        return "-"
    cx = box.x + box.w / 2
    cy = box.y + box.h / 2
    col = chr(ord("A") + min(int(cx * 6), 5))
    row = str(min(int(cy * 4) + 1, 4))
    return f"{col}-{row}"


def _bubble(draw: ImageDraw.ImageDraw, cx: float, cy: float, text: str, color: tuple[int, int, int], radius: int, font):
    stroke = max(2, radius // 5)
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=_WHITE, outline=color, width=stroke)
    tw, th = _tsz(draw, text, font)
    draw.text((cx - tw / 2, cy - th / 2), text, fill=color, font=font)


def _leader(
    draw: ImageDraw.ImageDraw,
    bubble_x: float,
    bubble_y: float,
    target_x: float,
    target_y: float,
    color: tuple[int, int, int],
    bubble_radius: int,
):
    dx, dy = target_x - bubble_x, target_y - bubble_y
    dist = math.hypot(dx, dy)
    if dist < 2:
        return
    start_x = bubble_x + dx / dist * (bubble_radius + 2)
    start_y = bubble_y + dy / dist * (bubble_radius + 2)
    draw.line([(start_x, start_y), (target_x, target_y)], fill=color, width=2)
    angle = math.atan2(target_y - start_y, target_x - start_x)
    arrow_len = 9
    spread = 0.45
    p1 = (target_x - arrow_len * math.cos(angle - spread), target_y - arrow_len * math.sin(angle - spread))
    p2 = (target_x - arrow_len * math.cos(angle + spread), target_y - arrow_len * math.sin(angle + spread))
    draw.polygon([(target_x, target_y), p1, p2], fill=color)


def _dashed_rect(draw: ImageDraw.ImageDraw, rect, color: tuple[int, int, int], width: int = 2):
    x0, y0, x1, y1 = rect
    seg = 10
    gap = 6
    edges = [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    for lx0, ly0, lx1, ly1 in edges:
        length = math.hypot(lx1 - lx0, ly1 - ly0)
        if length <= 0:
            continue
        steps = int(length / (seg + gap))
        for idx in range(steps + 1):
            t0 = idx * (seg + gap) / length
            t1 = min((idx * (seg + gap) + seg) / length, 1.0)
            draw.line(
                [
                    (lx0 + (lx1 - lx0) * t0, ly0 + (ly1 - ly0) * t0),
                    (lx0 + (lx1 - lx0) * t1, ly0 + (ly1 - ly0) * t1),
                ],
                fill=color,
                width=width,
            )


def _place_bubble(rect, width: int, height: int, radius: int, used: list[tuple[float, float]], idx: int) -> tuple[float, float]:
    x0, y0, x1, y1 = rect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    margin = radius + 12
    candidates = [
        (x1 + margin, cy),
        (x0 - margin, cy),
        (cx, y0 - margin),
        (cx, y1 + margin),
        (x1 + margin, y0 - margin),
        (x0 - margin, y0 - margin),
        (x1 + margin, y1 + margin),
        (x0 - margin, y1 + margin),
    ]

    def clamp(x: float, y: float) -> tuple[float, float]:
        return (
            max(radius + 4, min(x, width - radius - 4)),
            max(radius + 4, min(y, height - radius - 4)),
        )

    for raw_x, raw_y in candidates:
        bx, by = clamp(raw_x, raw_y)
        if all(math.hypot(bx - px, by - py) > radius * 2.5 for px, py in used):
            return bx, by

    return clamp(x1 + margin, y0 - margin + idx * (radius * 2 + 8))


def _render_panel(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    issues: list[Issue],
    score: int,
    release_status: str,
):
    pad = max(10, width // 80)
    header_h = max(46, height // 18)
    panel_w = min(max(240, width // 3), width - pad * 2)
    x0 = width - panel_w - pad
    y0 = pad
    x1 = width - pad
    y1 = y0 + header_h
    body_font = _font(max(11, width // 90))
    title_font = _font(max(12, width // 72), bold=True)
    draw.rounded_rectangle([x0, y0, x1, y1], radius=8, fill=_PANEL_BG, outline=_LGRAY, width=1)
    draw.text((x0 + 12, y0 + 8), "Visual Audit", fill=_BLACK, font=title_font)
    summary = f"{release_status}  |  Score {score}  |  Findings {len(issues)}"
    draw.text((x0 + 12, y0 + header_h // 2), summary, fill=_GRAY, font=body_font)


def annotate(
    image: Image.Image,
    drawing: ExtractedDrawing,
    issues: list[Issue],
    out_path: str | Path,
    score: int = 0,
    release_status: str = "FAIL",
) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    base = image.convert("RGB")
    width, height = base.size
    canvas = Image.new("RGB", (width, height), _WHITE)
    canvas.paste(base, (0, 0))
    draw = ImageDraw.Draw(canvas)

    if not issues:
        canvas = enhance_colored_annotations(canvas)
        canvas.save(out_path)
        return str(out_path)

    font_size = max(11, min(width // 72, 16))
    bubble_radius = max(12, font_size)
    bubble_font = _font(font_size - 1, bold=True)
    label_font = _font(font_size)
    meta_font = _font(max(10, font_size - 2))

    ordered = sorted(
        issues,
        key=lambda issue: (
            _SEV_ORDER.get(issue.severity, 99),
            str(issue.title).lower(),
        ),
    )

    located: list[tuple[int, Issue, BBox]] = []
    for idx, issue in enumerate(ordered, start=1):
        box = _resolve_box(issue, drawing)
        if box is not None:
            located.append((idx, issue, box))

    for _, issue, box in located:
        rect = _to_px(box, width, height)
        _dashed_rect(draw, rect, _SEV_RGB.get(issue.severity, (60, 120, 220)), width=max(2, width // 650))

    used_positions: list[tuple[float, float]] = []
    for offset, (idx, issue, box) in enumerate(located):
        color = _SEV_RGB.get(issue.severity, (60, 120, 220))
        rect = _to_px(box, width, height)
        bx, by = _place_bubble(rect, width, height, bubble_radius, used_positions, offset)
        used_positions.append((bx, by))

        x0, y0, x1, y1 = rect
        tx = max(x0, min(bx, x1))
        ty = max(y0, min(by, y1))
        _leader(draw, bx, by, tx, ty, color, bubble_radius)
        _bubble(draw, bx, by, str(idx), color, bubble_radius, bubble_font)

        grid = _grid_ref(box)
        short_title = _fit(draw, issue.title, label_font, min(220, width // 4))
        meta = f"{_SEV_NAME.get(issue.severity, 'Issue')}  {grid}"
        title_w, title_h = _tsz(draw, short_title, label_font)
        meta_w, meta_h = _tsz(draw, meta, meta_font)
        label_w = max(title_w, meta_w) + 12
        label_h = title_h + meta_h + 10

        on_left = bx > width * 0.66
        if on_left:
            lx1 = bx - bubble_radius - 8
            lx0 = max(6, lx1 - label_w)
        else:
            lx0 = bx + bubble_radius + 8
            lx1 = min(width - 6, lx0 + label_w)
            lx0 = lx1 - label_w

        ly0 = max(6, min(by - label_h / 2, height - label_h - 6))
        ly1 = ly0 + label_h
        draw.rounded_rectangle([lx0, ly0, lx1, ly1], radius=6, fill=_WHITE, outline=_LGRAY, width=1)
        draw.text((lx0 + 6, ly0 + 4), short_title, fill=_BLACK, font=label_font)
        draw.text((lx0 + 6, ly0 + title_h + 6), meta, fill=color, font=meta_font)

    _render_panel(draw, width, height, ordered, score, release_status)

    canvas = enhance_colored_annotations(canvas)
    canvas.save(out_path)
    return str(out_path)
