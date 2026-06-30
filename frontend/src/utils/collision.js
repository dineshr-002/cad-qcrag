const MIN_SEPARATION = 90
const LABEL_HALF_WIDTH = 75
const STACK_THRESHOLD = 4

const SEVERITY_RANK = {
  critical: 0,
  major: 1,
  minor: 2,
  review: 3,
}

function centerOf(box) {
  const [y1, x1, y2, x2] = box
  return { x: (x1 + x2) / 2, y: (y1 + y2) / 2 }
}

function distance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y)
}

function clusterByProximity(findings) {
  const points = findings.map(finding => ({
    finding,
    center: finding.box_2d ? centerOf(finding.box_2d) : null,
  }))
  const clusters = []
  const visited = new Set()

  points.forEach((point, startIndex) => {
    if (visited.has(startIndex) || !point.center) return

    const cluster = []
    const queue = [startIndex]
    visited.add(startIndex)

    while (queue.length) {
      const index = queue.shift()
      const current = points[index]
      if (!current?.center) continue
      cluster.push(current)

      points.forEach((candidate, candidateIndex) => {
        if (visited.has(candidateIndex) || !candidate.center) return
        if (distance(current.center, candidate.center) <= MIN_SEPARATION) {
          visited.add(candidateIndex)
          queue.push(candidateIndex)
        }
      })
    }

    clusters.push(cluster)
  })

  return clusters
}

export function resolveCollisions(findings) {
  const withBoxes = findings.filter(finding => finding.box_2d)
  const withoutBoxes = findings.filter(finding => !finding.box_2d)
  const clusters = clusterByProximity(withBoxes)

  const resolved = clusters.flatMap(cluster => {
    const count = cluster.length

    if (count <= STACK_THRESHOLD) {
      const radius = LABEL_HALF_WIDTH + count * 18
      return cluster.map((point, index) => {
        const angle = (index / count) * Math.PI * 2 - Math.PI / 2
        return {
          ...point.finding,
          _offsetX: Math.cos(angle) * radius,
          _offsetY: Math.sin(angle) * radius,
          _stack: null,
        }
      })
    }

    const sorted = [...cluster].sort((a, b) =>
      (SEVERITY_RANK[a.finding.severity] ?? 9) - (SEVERITY_RANK[b.finding.severity] ?? 9)
    )

    return [{
      ...sorted[0].finding,
      _offsetX: 0,
      _offsetY: -60,
      _stack: cluster.map(point => point.finding),
    }]
  })

  return [
    ...resolved,
    ...withoutBoxes.map(finding => ({ ...finding, _offsetX: 0, _offsetY: 0, _stack: null })),
  ]
}
