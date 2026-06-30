import { bboxToGridCell, VALID_GRID_CELL } from './grid'

const VALID_SEVERITIES = ['critical', 'major', 'minor', 'review']
const BOX_COORD_MAX = 1000

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}

function normalizeSeverity(value, status) {
  const severity = String(value || '').trim().toLowerCase()
  if (VALID_SEVERITIES.includes(severity)) return severity
  if (String(status || '').toLowerCase().includes('warning')) return 'minor'
  return 'review'
}

function normalizeCell(value, box) {
  const candidate = String(value || '').trim().toUpperCase()
  if (VALID_GRID_CELL.test(candidate)) return candidate
  return bboxToGridCell(box)
}

function normalizeBox2d(value) {
  if (!Array.isArray(value) || value.length !== 4) return null
  const numbers = value.map(Number)
  if (numbers.some(v => !Number.isFinite(v))) return null
  const max = Math.max(...numbers)
  const box = max <= 1 ? numbers.map(v => v * 1000) : numbers
  const [y1, x1, y2, x2] = box.map(coord => clamp(coord, 0, BOX_COORD_MAX))
  return y2 > y1 && x2 > x1 ? [y1, x1, y2, x2] : null
}

export function normalizeIssueFindings(issues = []) {
  return issues.map((issue, index) => {
    const evidence = issue.evidence && typeof issue.evidence === 'object' ? issue.evidence : {}
    const box2d = normalizeBox2d(issue.box_2d || issue.box2d)
    const gridCell = normalizeCell(
      issue.grid_cell || evidence.grid_ref || issue.drawing_location || issue.location_key,
      box2d,
    )

    return {
      id: index + 1,
      source_id: issue.issue_id || issue.id || issue.check_id || index + 1,
      title: issue.title || issue.report_category || issue.category || 'Untitled issue',
      description: issue.exact_issue || issue.detail || issue.reason || (typeof issue.evidence === 'string' ? issue.evidence : '') || 'Review required.',
      rule: issue.rule_snippet || issue.rule || issue.check_id || issue.rule_id || '',
      grid_cell: gridCell,
      box_2d: box2d,
      severity: normalizeSeverity(issue.severity, issue.status),
      suggested_fix: issue.suggested_fix || issue.recommendation || '',
      status: issue.status || issue.verdict || '',
      raw: issue,
    }
  })
}

export function parseQCResponse(rawLLMOutput) {
  try {
    const clean = String(rawLLMOutput || '')
      .replace(/```json\s*/gi, '')
      .replace(/```\s*/g, '')
      .trim()
    const data = JSON.parse(clean)
    return {
      ok: true,
      data: {
        summary: data.summary || '',
        findings: normalizeIssueFindings(data.findings || []),
      },
    }
  } catch (err) {
    return { ok: false, error: err.message, raw: rawLLMOutput }
  }
}
