function isMergeCandidate(a, b) {
  const aKey = [
    String(a.highlight.status || '').toLowerCase(),
    String(a.highlight.severity || '').toLowerCase(),
    String(a.highlight.label || '').toLowerCase(),
  ].join('|')
  const bKey = [
    String(b.highlight.status || '').toLowerCase(),
    String(b.highlight.severity || '').toLowerCase(),
    String(b.highlight.label || '').toLowerCase(),
  ].join('|')

  return aKey === bKey
}

function near(a, b, gap) {
  return (
    a.x - gap < b.x + b.w &&
    a.x + a.w + gap > b.x &&
    a.y - gap < b.y + b.h &&
    a.y + a.h + gap > b.y
  )
}

function union(a, b) {
  const x = Math.min(a.x, b.x)
  const y = Math.min(a.y, b.y)
  const x2 = Math.max(a.x + a.w, b.x + b.w)
  const y2 = Math.max(a.y + a.h, b.y + b.h)

  return { x, y, w: x2 - x, h: y2 - y }
}

export function mergeRects(rects, gap = 16) {
  if (!rects.length) return []

  let work = [...rects]
  let changed = true

  while (changed) {
    changed = false
    const next = []
    const used = new Set()

    for (let i = 0; i < work.length; i += 1) {
      if (used.has(i)) continue

      let current = work[i]

      for (let j = i + 1; j < work.length; j += 1) {
        if (used.has(j)) continue
        if (!near(current, work[j], gap)) continue

        current = union(current, work[j])
        used.add(j)
        changed = true
      }

      next.push(current)
      used.add(i)
    }

    work = next
  }

  return work
}

const SEVERITY_RANK = {
  critical: 0,
  major: 1,
  minor: 2,
  review: 3,
}

export function mergeHighlights(items, gap = 16) {
  if (!items.length) return []

  let work = items.map(item => ({ ...item }))
  let changed = true

  while (changed) {
    changed = false
    const next = []
    const used = new Set()

    for (let i = 0; i < work.length; i += 1) {
      if (used.has(i)) continue

      let current = work[i]

      for (let j = i + 1; j < work.length; j += 1) {
        if (used.has(j)) continue
        if (!isMergeCandidate(current, work[j])) continue
        if (!near(current.pixRect, work[j].pixRect, gap)) continue

        const currentRank = SEVERITY_RANK[String(current.highlight.severity || '').toLowerCase()] ?? 9
        const candidateRank = SEVERITY_RANK[String(work[j].highlight.severity || '').toLowerCase()] ?? 9
        const primary = currentRank <= candidateRank ? current : work[j]

        current = {
          pixRect: union(current.pixRect, work[j].pixRect),
          highlight: {
            ...primary.highlight,
            _mergedIds: [
              ...(current.highlight._mergedIds ?? [current.highlight.id]),
              ...(work[j].highlight._mergedIds ?? [work[j].highlight.id]),
            ].filter(value => value != null),
          },
          rawPixRect: current.rawPixRect,
        }

        used.add(j)
        changed = true
      }

      next.push(current)
      used.add(i)
    }

    work = next
  }

  return work
}
