export function clipRect(rect, naturalSize, margin = 1) {
  if (!rect || !naturalSize?.w || !naturalSize?.h) return null

  const x = Math.max(margin, rect.x)
  const y = Math.max(margin, rect.y)
  const x2 = Math.min(naturalSize.w - margin, rect.x + rect.w)
  const y2 = Math.min(naturalSize.h - margin, rect.y + rect.h)

  return {
    x,
    y,
    w: Math.max(2, x2 - x),
    h: Math.max(2, y2 - y),
  }
}

export function isVisible(rect, naturalSize) {
  if (!rect || !naturalSize?.w || !naturalSize?.h) return false

  return (
    rect.x + rect.w > 0 &&
    rect.y + rect.h > 0 &&
    rect.x < naturalSize.w &&
    rect.y < naturalSize.h
  )
}
