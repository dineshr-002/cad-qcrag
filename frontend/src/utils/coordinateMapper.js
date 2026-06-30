const BOX_MAX = 1000

export function normalizeBox(raw) {
  if (!Array.isArray(raw) || raw.length !== 4) return null

  const values = raw.map(Number)
  if (values.some(value => !Number.isFinite(value))) return null

  const max = Math.max(...values)
  const scaled = max <= 1 ? values.map(value => value * BOX_MAX) : values
  const [y1, x1, y2, x2] = scaled.map(value => Math.max(0, Math.min(BOX_MAX, value)))

  if (y2 <= y1 || x2 <= x1) return null

  return { y1, x1, y2, x2 }
}

export function toPixelRect(normalized, naturalSize) {
  if (!normalized || !naturalSize?.w || !naturalSize?.h) return null

  const scaleX = naturalSize.w / BOX_MAX
  const scaleY = naturalSize.h / BOX_MAX

  return {
    x: normalized.x1 * scaleX,
    y: normalized.y1 * scaleY,
    w: (normalized.x2 - normalized.x1) * scaleX,
    h: (normalized.y2 - normalized.y1) * scaleY,
  }
}

export function boxToPixelRect(raw, naturalSize) {
  return toPixelRect(normalizeBox(raw), naturalSize)
}
