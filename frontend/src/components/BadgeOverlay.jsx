import { resolveCollisions } from '../utils/collision'

const BOX_COORD_MAX = 1000
const BADGE_STYLES = {
  badgeBg: '#c81f2d',
  badgeBorder: '#8f1420',
  badgeColor: '#fff',
  labelBg: 'rgba(255,255,255,0.96)',
  labelBorder: 'rgba(200,31,45,0.24)',
  labelColor: '#8f1420',
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}

function normalizeBox(box) {
  if (!Array.isArray(box) || box.length !== 4) return null

  const values = box.map(Number)
  if (values.some(value => !Number.isFinite(value))) return null

  const scaled = Math.max(...values) <= 1
    ? values.map(value => value * BOX_COORD_MAX)
    : values

  const [y1, x1, y2, x2] = scaled.map(value => clamp(value, 0, BOX_COORD_MAX))
  if (y2 <= y1 || x2 <= x1) return null

  return [y1, x1, y2, x2]
}

function getBadgePlacement(finding) {
  const [y1, x1, , x2] = finding.box_2d
  const offsetX = finding._offsetX || 0
  const offsetY = finding._offsetY || 0
  const preferLeft = offsetX < -20
  const preferRight = offsetX > 20
  const baseX = preferLeft ? x1 : preferRight ? x2 : (x1 + x2) / 2
  const nudgeX = clamp(offsetX * 0.22, -34, 34)
  const nudgeY = clamp(offsetY * 0.18, -18, 18)
  const badgeX = clamp(baseX + nudgeX, 18, 982)
  const badgeY = clamp(y1 - 12 + nudgeY, 18, 982)
  const labelOnLeft = preferLeft || badgeX > 880

  return { badgeX, badgeY, labelOnLeft }
}

export default function BadgeOverlay({ findings = [], activeId, onSelect }) {
  const normalized = findings
    .map(finding => ({ ...finding, box_2d: normalizeBox(finding.box_2d) }))
    .filter(finding => finding.box_2d)

  if (!normalized.length) return null

  const located = resolveCollisions(normalized)
  const visibleLocated = activeId
    ? located.filter(finding => finding.id === activeId)
    : located

  return (
    <div
      aria-label="Visual audit badge overlay"
      style={{ position: 'absolute', inset: 0, pointerEvents: 'none', zIndex: 8 }}
    >
      {visibleLocated.map(finding => {
        const { badgeX, badgeY, labelOnLeft } = getBadgePlacement(finding)
        const isActive = activeId === finding.id
        const stackCount = finding._stack?.length || 0
        const showTitle = isActive && !stackCount

        return (
          <div
            key={finding.id}
            style={{
              position: 'absolute',
              left: `${badgeX / 10}%`,
              top: `${badgeY / 10}%`,
              transform: isActive ? 'translate(-50%, -100%) scale(1.08)' : 'translate(-50%, -100%)',
              pointerEvents: 'none',
              opacity: activeId && !isActive ? 0.55 : 1,
              transition: 'transform var(--t-fast), opacity var(--t-fast)',
            }}
          >
            <button
              type="button"
              title={stackCount ? `${stackCount} findings here` : finding.title}
              aria-label={stackCount ? `${stackCount} findings in this area` : `Finding ${finding.id}: ${finding.title}`}
              onClick={(event) => {
                event.stopPropagation()
                onSelect(finding.id)
              }}
              style={{
                width: stackCount ? 34 : 28,
                height: stackCount ? 34 : 28,
                borderRadius: '999px',
                border: `2px solid ${BADGE_STYLES.badgeBorder}`,
                background: BADGE_STYLES.badgeBg,
                color: BADGE_STYLES.badgeColor,
                boxShadow: isActive
                  ? '0 0 0 3px rgba(255,255,255,0.9), 0 6px 14px rgba(143,20,32,0.34)'
                  : '0 2px 8px rgba(15,25,41,0.22)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontFamily: 'var(--mono)',
                fontSize: stackCount ? 11 : 12,
                fontWeight: 800,
                lineHeight: 1,
                cursor: 'pointer',
                pointerEvents: 'auto',
              }}
            >
              {stackCount ? `+${stackCount}` : finding.id}
            </button>
            {showTitle && (
              <div
                style={{
                  position: 'absolute',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  left: labelOnLeft ? 'auto' : 36,
                  right: labelOnLeft ? 36 : 'auto',
                  maxWidth: 180,
                  padding: '4px 9px',
                  borderRadius: '999px',
                  border: `1px solid ${BADGE_STYLES.labelBorder}`,
                  background: BADGE_STYLES.labelBg,
                  color: BADGE_STYLES.labelColor,
                  fontFamily: 'var(--mono)',
                  fontSize: 11,
                  fontWeight: 800,
                  lineHeight: 1.25,
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  boxShadow: '0 1px 6px rgba(15,25,41,0.15)',
                  pointerEvents: 'none',
                }}
              >
                {finding.title}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
