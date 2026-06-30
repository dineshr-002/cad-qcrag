const DEFAULTS = {
  minX: 6,
  maxX: 22,
  ratioX: 0.12,
  minY: 6,
  maxY: 18,
  ratioY: 0.16,
}

export function expandRect(rect, options = {}) {
  if (!rect) return null

  const settings = { ...DEFAULTS, ...options }
  const padX = options.fixedX != null
    ? options.fixedX
    : Math.min(settings.maxX, Math.max(settings.minX, rect.w * settings.ratioX))
  const padY = options.fixedY != null
    ? options.fixedY
    : Math.min(settings.maxY, Math.max(settings.minY, rect.h * settings.ratioY))

  return {
    x: rect.x - padX,
    y: rect.y - padY,
    w: rect.w + (padX * 2),
    h: rect.h + (padY * 2),
  }
}

export function expandUniform(rect, amount) {
  return expandRect(rect, { fixedX: amount, fixedY: amount })
}
