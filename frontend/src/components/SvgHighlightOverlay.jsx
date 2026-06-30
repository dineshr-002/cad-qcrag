import { boxToPixelRect } from '../utils/coordinateMapper'

const CIRCLE_R = 12
const OFFSET_DIST = 68
const MIN_SPACING = 34
const LABEL_FONT = 11
const LABEL_GAP = 6
const LINE_W = 1.2
const DASH_RECT_PAD = 4
const DASH_PATTERN = '5 3'
const MAX_LABEL_LEN = 40

const RED = '#c81f2d'
const RED_DARK = '#9b1422'
const RED_DASH = 'rgba(200, 31, 45, 0.50)'
const RED_FILL_LIGHT = 'rgba(200, 31, 45, 0.05)'
const WHITE = '#ffffff'
const HEADER_COLOR = '#1a1a1a'

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}

function truncate(value, maxLength) {
  if (!value) return ''

  const text = String(value)
  return text.length > maxLength
    ? `${text.slice(0, maxLength - 1)}...`
    : text
}

function bestDirection(rect, width, height) {
  const spaceLeft = rect.x
  const spaceRight = width - (rect.x + rect.w)
  const spaceTop = rect.y
  const spaceBottom = height - (rect.y + rect.h)
  const maxSpace = Math.max(spaceLeft, spaceRight, spaceTop, spaceBottom)

  if (maxSpace === spaceTop) return { dx: -0.25, dy: -1 }
  if (maxSpace === spaceLeft) return { dx: -1, dy: -0.3 }
  if (maxSpace === spaceRight) return { dx: 1, dy: -0.3 }
  return { dx: 0.25, dy: 1 }
}

function nearestEdgePoint(pointX, pointY, rect) {
  return {
    x: clamp(pointX, rect.x, rect.x + rect.w),
    y: clamp(pointY, rect.y, rect.y + rect.h),
  }
}

function circleEdge(centerX, centerY, targetX, targetY) {
  const angle = Math.atan2(targetY - centerY, targetX - centerX)

  return {
    x: centerX + Math.cos(angle) * CIRCLE_R,
    y: centerY + Math.sin(angle) * CIRCLE_R,
  }
}

function pushApart(group, maxHeight) {
  if (group.length < 2) return

  for (let pass = 0; pass < 6; pass += 1) {
    group.sort((a, b) => a.callY - b.callY)
    let changed = false

    for (let index = 1; index < group.length; index += 1) {
      const gap = group[index].callY - group[index - 1].callY
      if (gap < MIN_SPACING) {
        group[index].callY = group[index - 1].callY + MIN_SPACING
        changed = true
      }
    }

    if (!changed) break
  }

  const last = group[group.length - 1]
  if (last && last.callY > maxHeight - CIRCLE_R - 4) {
    const overflow = last.callY - (maxHeight - CIRCLE_R - 4)
    group.forEach(callout => {
      callout.callY = Math.max(CIRCLE_R + 4, callout.callY - overflow)
    })
  }
}

function computeCallouts(items, width, height) {
  const callouts = items.map(item => {
    const rect = item.pixRect
    const centerX = rect.x + (rect.w / 2)
    const centerY = rect.y + (rect.h / 2)
    const direction = bestDirection(rect, width, height)
    const sizeBonus = Math.max(0, 40 - Math.min(rect.w, rect.h)) * 0.3
    const distance = OFFSET_DIST + sizeBonus

    let callX = centerX + direction.dx * distance
    let callY = centerY + direction.dy * distance

    const margin = CIRCLE_R + 4
    callX = clamp(callX, margin, width - margin)
    callY = clamp(callY, margin, height - margin)

    return {
      ...item,
      callX,
      callY,
      labelOnRight: callX < width * 0.78,
    }
  })

  const leftGroup = callouts.filter(callout => callout.callX < callout.pixRect.x + (callout.pixRect.w / 2))
  const rightGroup = callouts.filter(callout => callout.callX >= callout.pixRect.x + (callout.pixRect.w / 2))

  pushApart(leftGroup, height)
  pushApart(rightGroup, height)

  return callouts
}

function Callout({ callout, isActive, onSelect, showDashedRects }) {
  const { highlight, pixRect, callX, callY, labelOnRight } = callout
  const target = nearestEdgePoint(callX, callY, pixRect)
  const distance = Math.hypot(target.x - callX, target.y - callY)
  const start = distance > CIRCLE_R + 4
    ? circleEdge(callX, callY, target.x, target.y)
    : { x: callX, y: callY }
  const showLine = distance > CIRCLE_R + 8

  const label = truncate(highlight.label || highlight.title || '', MAX_LABEL_LEN)
  const numberText = String(highlight.id ?? '')
  const textX = labelOnRight ? callX + CIRCLE_R + LABEL_GAP : callX - CIRCLE_R - LABEL_GAP
  const textAnchor = labelOnRight ? 'start' : 'end'

  const dashX = pixRect.x - DASH_RECT_PAD
  const dashY = pixRect.y - DASH_RECT_PAD
  const dashW = pixRect.w + (DASH_RECT_PAD * 2)
  const dashH = pixRect.h + (DASH_RECT_PAD * 2)

  const circleStroke = isActive ? '#fff' : RED_DARK
  const circleStrokeWidth = isActive ? 3 : 1.5

  return (
    <g style={{ cursor: onSelect ? 'pointer' : 'default' }}>
      {showDashedRects && (
        <rect
          x={dashX}
          y={dashY}
          width={dashW}
          height={dashH}
          fill={RED_FILL_LIGHT}
          stroke={RED_DASH}
          strokeWidth={1.2}
          strokeDasharray={DASH_PATTERN}
          rx={2}
        />
      )}

      {showLine && (
        <line
          x1={start.x}
          y1={start.y}
          x2={target.x}
          y2={target.y}
          stroke={RED}
          strokeWidth={LINE_W}
          strokeLinecap="round"
        />
      )}

      <circle
        cx={callX}
        cy={callY}
        r={CIRCLE_R}
        fill={RED}
        stroke={circleStroke}
        strokeWidth={circleStrokeWidth}
        style={{ pointerEvents: 'auto' }}
        onClick={onSelect ? event => { event.stopPropagation(); onSelect(highlight.id) } : undefined}
      />
      <text
        x={callX}
        y={callY}
        textAnchor="middle"
        dominantBaseline="central"
        fontSize={numberText.length > 1 ? 10 : 11.5}
        fontFamily="Arial, Helvetica, sans-serif"
        fontWeight="700"
        fill={WHITE}
        style={{ pointerEvents: 'none' }}
      >
        {numberText}
      </text>

      {label && (
        <>
          <text
            x={textX}
            y={callY + 1}
            textAnchor={textAnchor}
            dominantBaseline="central"
            fontSize={LABEL_FONT}
            fontFamily="Arial, Helvetica, sans-serif"
            fontWeight="700"
            fontStyle="italic"
            fill="none"
            stroke={WHITE}
            strokeWidth={3.5}
            strokeLinejoin="round"
            style={{ pointerEvents: 'none' }}
          >
            {label}
          </text>
          <text
            x={textX}
            y={callY + 1}
            textAnchor={textAnchor}
            dominantBaseline="central"
            fontSize={LABEL_FONT}
            fontFamily="Arial, Helvetica, sans-serif"
            fontWeight="700"
            fontStyle="italic"
            fill={RED}
            style={{ pointerEvents: 'none' }}
          >
            {label}
          </text>
        </>
      )}
    </g>
  )
}

export default function SvgHighlightOverlay({
  highlights = [],
  naturalSize,
  activeId = null,
  onSelect = null,
  showHeader = true,
  showDashedRects = true,
  debugMode = false,
}) {
  if (!highlights.length || !naturalSize?.w || !naturalSize?.h) return null

  const width = naturalSize.w
  const height = naturalSize.h

  const items = highlights
    .map(highlight => {
      const pixRect = boxToPixelRect(highlight.box_2d, naturalSize)
      if (!pixRect) return null
      return { highlight, pixRect }
    })
    .filter(Boolean)

  if (!items.length) return null

  const callouts = computeCallouts(items, width, height)

  return (
    <svg
      aria-label="Visual audit findings overlay"
      style={{
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
        overflow: 'visible',
        zIndex: 5,
      }}
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
    >
      {showHeader && (
        <text
          x={width - 16}
          y={28}
          textAnchor="end"
          fontSize={12}
          fontFamily="Arial, Helvetica, sans-serif"
          fontWeight="700"
          letterSpacing="0.08em"
          fill={HEADER_COLOR}
        >
          VISUAL AUDIT FINDINGS
        </text>
      )}

      {debugMode && items.map(({ pixRect }, index) => (
        <rect
          key={`dbg-${index}`}
          x={pixRect.x}
          y={pixRect.y}
          width={pixRect.w}
          height={pixRect.h}
          fill="none"
          stroke="#60a5fa"
          strokeWidth={1}
          strokeDasharray="3 2"
          opacity={0.6}
        />
      ))}

      {callouts.map((callout, index) => (
        <Callout
          key={callout.highlight.id ?? index}
          callout={callout}
          isActive={activeId === callout.highlight.id}
          onSelect={onSelect}
          showDashedRects={showDashedRects}
        />
      ))}
    </svg>
  )
}
