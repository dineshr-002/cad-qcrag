// TODO: calibrate grid against the production CAD template image bounds.
const GRID = {
  cols: {
    4: [0, 0.25],
    3: [0.25, 0.5],
    2: [0.5, 0.75],
    1: [0.75, 1],
  },
  rows: {
    F: [0, 0.12],
    E: [0.12, 0.27],
    D: [0.27, 0.45],
    C: [0.45, 0.64],
    B: [0.64, 0.82],
    A: [0.82, 1],
  },
}

export const VALID_GRID_CELL = /^[A-Fa-f][1-4]$/

export function cellToPosition(cell) {
  if (!cell || !VALID_GRID_CELL.test(cell)) return null

  const row = cell[0].toUpperCase()
  const col = Number(cell[1])
  const rowBounds = GRID.rows[row]
  const colBounds = GRID.cols[col]
  if (!rowBounds || !colBounds) return null

  return {
    xPct: ((colBounds[0] + colBounds[1]) / 2) * 100,
    yPct: ((rowBounds[0] + rowBounds[1]) / 2) * 100,
  }
}

function normalizeCoord(value) {
  const n = Number(value)
  if (!Number.isFinite(n)) return null
  return n > 1 ? n / 1000 : n
}

export function bboxToGridCell(box) {
  if (!Array.isArray(box) || box.length !== 4) return null

  const [yminRaw, xminRaw, ymaxRaw, xmaxRaw] = box
  const ymin = normalizeCoord(yminRaw)
  const xmin = normalizeCoord(xminRaw)
  const ymax = normalizeCoord(ymaxRaw)
  const xmax = normalizeCoord(xmaxRaw)
  if ([ymin, xmin, ymax, xmax].some(v => v === null)) return null

  const cx = (xmin + xmax) / 2
  const cy = (ymin + ymax) / 2
  const row = Object.entries(GRID.rows).find(([, [start, end]]) => cy >= start && cy <= end)?.[0]
  const col = Object.entries(GRID.cols).find(([, [start, end]]) => cx >= start && cx <= end)?.[0]

  return row && col ? `${row}${col}` : null
}
