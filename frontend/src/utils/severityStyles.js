export const STYLES = {
  critical: {
    fill: 'rgba(220, 38, 38, 0.18)',
    stroke: '#d92525',
    sw: 2.5,
    swActive: 4,
    glow: 'rgba(217, 37, 37, 0.45)',
    labelBg: '#c01824',
    labelColor: '#fff',
    pulse: 'hvPulseStrong',
    pulseDur: '1.1s',
  },
  major: {
    fill: 'rgba(220, 38, 38, 0.18)',
    stroke: '#d92525',
    sw: 2.5,
    swActive: 4,
    glow: 'rgba(217, 37, 37, 0.4)',
    labelBg: '#c01824',
    labelColor: '#fff',
    pulse: 'hvPulseStrong',
    pulseDur: '1.2s',
  },
  minor: {
    fill: 'rgba(245, 158, 11, 0.14)',
    stroke: '#f59e0b',
    sw: 1.8,
    swActive: 3,
    glow: 'rgba(245, 158, 11, 0.32)',
    labelBg: '#b45309',
    labelColor: '#fff',
    pulse: 'hvPulseSoft',
    pulseDur: '1.8s',
  },
  review: {
    fill: 'rgba(59, 130, 246, 0.13)',
    stroke: '#3b82f6',
    sw: 1.8,
    swActive: 3,
    glow: 'rgba(59, 130, 246, 0.28)',
    labelBg: '#1d4ed8',
    labelColor: '#fff',
    pulse: 'hvPulseSoft',
    pulseDur: '2s',
  },
  valid: {
    fill: 'rgba(52, 211, 153, 0.13)',
    stroke: '#34d399',
    sw: 1.8,
    swActive: 3,
    glow: 'rgba(52, 211, 153, 0.28)',
    labelBg: '#127a56',
    labelColor: '#fff',
    pulse: 'hvPulseSoft',
    pulseDur: '2s',
  },
}

const DEFAULT_STYLE = STYLES.critical

export function getStyle(highlight) {
  if (!highlight) return DEFAULT_STYLE
  if (String(highlight.status || '').toLowerCase() === 'valid') return STYLES.valid

  const severity = String(highlight.severity || '').toLowerCase()
  return STYLES[severity] ?? DEFAULT_STYLE
}

export function strokeWidth(style, active) {
  return active ? style.swActive : style.sw
}
