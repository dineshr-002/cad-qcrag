"""Shared helpers for validating and converting drawing bounding boxes."""
from __future__ import annotations

from app.models import BBox

BOX_COORD_MAX = 1000.0
MAX_TIGHT_BOX_AREA_FRAC = 0.12


def _clamp(value: float, min_value: float, max_value: float) -> float:
    return min(max_value, max(min_value, value))


def sanitize_bbox(box: BBox | None, max_area_frac: float = MAX_TIGHT_BOX_AREA_FRAC) -> BBox | None:
    """Clamp a normalized bbox to the page and drop implausibly large regions."""
    if box is None:
        return None

    x0 = _clamp(float(box.x), 0.0, 1.0)
    y0 = _clamp(float(box.y), 0.0, 1.0)
    x1 = _clamp(float(box.x + box.w), 0.0, 1.0)
    y1 = _clamp(float(box.y + box.h), 0.0, 1.0)
    if x1 <= x0 or y1 <= y0:
        return None

    sanitized = BBox(x=x0, y=y0, w=x1 - x0, h=y1 - y0)
    if sanitized.w * sanitized.h > max_area_frac:
        return None
    return sanitized


def bbox_to_box_2d(box: BBox | None, max_area_frac: float = MAX_TIGHT_BOX_AREA_FRAC) -> list[float] | None:
    """Convert a normalized bbox to the 0-1000 frontend format after validation."""
    sanitized = sanitize_bbox(box, max_area_frac=max_area_frac)
    if sanitized is None:
        return None

    return [
        sanitized.y * BOX_COORD_MAX,
        sanitized.x * BOX_COORD_MAX,
        (sanitized.y + sanitized.h) * BOX_COORD_MAX,
        (sanitized.x + sanitized.w) * BOX_COORD_MAX,
    ]


def sanitize_box_2d(box: list[float] | None, max_area_frac: float = MAX_TIGHT_BOX_AREA_FRAC) -> list[float] | None:
    """Clamp a 0-1000 locator box and drop implausibly large regions."""
    if not isinstance(box, list) or len(box) != 4:
        return None

    try:
        values = [float(value) for value in box]
    except (TypeError, ValueError):
        return None

    if max(values) <= 1.0:
        values = [value * BOX_COORD_MAX for value in values]

    y1, x1, y2, x2 = [_clamp(value, 0.0, BOX_COORD_MAX) for value in values]
    if y2 <= y1 or x2 <= x1:
        return None

    area_frac = ((y2 - y1) / BOX_COORD_MAX) * ((x2 - x1) / BOX_COORD_MAX)
    if area_frac > max_area_frac:
        return None

    return [y1, x1, y2, x2]
