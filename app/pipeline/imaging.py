"""Input handling: turn an uploaded PDF or image into a PIL image for analysis."""
from __future__ import annotations

import io
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageEnhance


def load_as_image(path: str | Path, dpi: int = 200) -> Image.Image:
    """Load a drawing file as an RGB PIL image.

    PDFs are rendered (first page) at the given DPI. Raster images are opened
    directly. Returns an RGB image suitable for both Gemini and annotation.
    """
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        doc = fitz.open(path)
        try:
            page = doc.load_page(0)
            zoom = dpi / 72.0
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            img = Image.open(io.BytesIO(pix.tobytes("png")))
        finally:
            doc.close()
    else:
        img = Image.open(path)

    return img.convert("RGB")


def enhance_colored_annotations(
    image: Image.Image,
    *,
    saturation_threshold: int = 40,
    saturation_boost: float = 1.9,
    brightness_boost: float = 1.16,
    contrast_boost: float = 1.08,
) -> Image.Image:
    """Brighten existing colored QC marks without changing monochrome drawing content.

    The enhancement is applied only where pixels are sufficiently saturated,
    which keeps black/white geometry, dimensions, text, and title-block content
    visually stable while making audit-colored marks clearer.
    """
    rgb = image.convert("RGB")
    hsv = rgb.convert("HSV")
    h_band, s_band, v_band = hsv.split()

    sat_floor = max(0, min(int(saturation_threshold), 255))
    sat_range = max(1, 255 - sat_floor)

    mask_lut = [
        0 if sat <= sat_floor else min(255, int(((sat - sat_floor) / sat_range) * 255))
        for sat in range(256)
    ]
    sat_lut = [
        sat if sat <= sat_floor else min(255, int(sat_floor + ((sat - sat_floor) * saturation_boost)))
        for sat in range(256)
    ]
    val_lut = [
        min(255, int(val * brightness_boost))
        for val in range(256)
    ]

    mask = s_band.point(mask_lut)
    boosted = Image.merge(
        "HSV",
        (
            h_band,
            s_band.point(sat_lut),
            v_band.point(val_lut),
        ),
    ).convert("RGB")

    if contrast_boost != 1.0:
        boosted = ImageEnhance.Contrast(boosted).enhance(contrast_boost)

    return Image.composite(boosted, rgb, mask)
