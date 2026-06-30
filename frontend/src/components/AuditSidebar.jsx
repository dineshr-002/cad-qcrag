import { useEffect, useRef } from 'react'

const SEVERITY_META = {
  critical: { label: 'Critical', bg: 'var(--error-dim)', color: 'var(--error)', dot: 'var(--error)' },
  major:    { label: 'Major', bg: 'var(--warn-dim)', color: 'var(--warn)', dot: 'var(--warn)' },
  minor:    { label: 'Minor', bg: 'rgba(240,211,58,0.18)', color: '#806700', dot: '#ba9500' },
  review:   { label: 'Review', bg: 'var(--info-dim)', color: 'var(--info)', dot: 'var(--info)' },
}

function SeverityLegend() {
  return (
    <div style={{
      flexShrink: 0,
      padding: '10px 14px',
      borderTop: '1px solid var(--border)',
      background: 'var(--panel-hi)',
      display: 'flex',
      flexWrap: 'wrap',
      gap: '8px 14px',
    }}>
      <span style={{
        width: '100%',
        fontFamily: 'var(--mono)',
        fontSize: 9,
        fontWeight: 800,
        letterSpacing: '0.1em',
        textTransform: 'uppercase',
        color: 'var(--text-faint)',
        marginBottom: 2,
      }}>
        Severity Legend
      </span>
      {Object.entries(SEVERITY_META).map(([key, meta]) => (
        <span key={key} style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
          <span style={{ width: 8, height: 8, borderRadius: '50%', background: meta.dot, flexShrink: 0 }} />
          <span style={{ fontFamily: 'var(--mono)', fontSize: 10, color: 'var(--text-dim)' }}>{meta.label}</span>
        </span>
      ))}
    </div>
  )
}

export default function AuditSidebar({ findings = [], activeId, onSelect }) {
  const itemRefs = useRef({})

  useEffect(() => {
    if (activeId && itemRefs.current[activeId]) {
      itemRefs.current[activeId].scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }, [activeId])

  if (!findings.length) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', minHeight: 0, flex: 1 }}>
        <div style={{
          margin: 14,
          padding: 20,
          border: '1px dashed var(--border)',
          borderRadius: 'var(--r-sm)',
          color: 'var(--text-faint)',
          fontFamily: 'var(--mono)',
          fontSize: 11,
          textAlign: 'center',
          textTransform: 'uppercase',
          letterSpacing: '0.08em',
        }}>
          No findings match the selected filters.
        </div>
        <div style={{ flex: 1 }} />
        <SeverityLegend />
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: 0, flex: 1, overflow: 'hidden' }}>
      <div style={{ overflowY: 'auto', minHeight: 0, padding: 10, flex: 1 }}>
        {findings.map(finding => {
          const meta = SEVERITY_META[finding.severity] || SEVERITY_META.review
          const isActive = activeId === finding.id

          return (
            <button
              key={finding.id}
              type="button"
              ref={el => { itemRefs.current[finding.id] = el }}
              onClick={() => onSelect(finding.id)}
              style={{
                width: '100%',
                textAlign: 'left',
                border: `1px solid ${isActive ? meta.color : 'var(--border-lo)'}`,
                borderLeft: `3px solid ${meta.dot}`,
                borderRadius: 'var(--r-sm)',
                background: isActive ? meta.bg : 'var(--panel)',
                padding: 10,
                marginBottom: 7,
                boxShadow: isActive ? `0 0 0 2px ${meta.bg}` : 'var(--shadow-xs)',
                cursor: 'pointer',
                transition: 'background var(--t-fast), border-color var(--t-fast), box-shadow var(--t-fast)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
                <span style={{
                  width: 22,
                  height: 22,
                  borderRadius: '50%',
                  background: meta.dot,
                  color: finding.severity === 'minor' ? '#412402' : '#fff',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                  fontFamily: 'var(--mono)',
                  fontSize: 10,
                  fontWeight: 800,
                }}>
                  {finding.id}
                </span>
                <span style={{ minWidth: 0, flex: 1 }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <strong style={{ fontFamily: 'var(--mono)', fontSize: 12, color: 'var(--text-hi)', lineHeight: 1.35, flex: 1 }}>
                      {finding.title}
                    </strong>
                    <span style={{
                      flexShrink: 0,
                      padding: '2px 6px',
                      borderRadius: 'var(--r-xs)',
                      background: meta.bg,
                      color: meta.color,
                      fontFamily: 'var(--mono)',
                      fontSize: 9,
                      fontWeight: 800,
                      textTransform: 'uppercase',
                      letterSpacing: '0.06em',
                    }}>
                      {meta.label}
                    </span>
                  </span>
                  <span style={{ display: 'block', marginTop: 6, fontFamily: 'var(--mono)', fontSize: 11, color: 'var(--text-dim)', lineHeight: 1.55 }}>
                    {finding.description}
                  </span>
                  {finding.suggested_fix && (
                    <span style={{ display: 'block', marginTop: 6, fontFamily: 'var(--mono)', fontSize: 10, color: 'var(--text-faint)', lineHeight: 1.5 }}>
                      Fix: {finding.suggested_fix}
                    </span>
                  )}
                  <span style={{ display: 'block', marginTop: 6, fontFamily: 'var(--mono)', fontSize: 10, color: 'var(--text-faint)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                    {finding.box_2d ? 'Located on drawing' : (finding.grid_cell ? `Grid ${finding.grid_cell}` : 'List only')}{finding.rule ? ` Â· ${finding.rule}` : ''}
                  </span>
                </span>
              </div>
            </button>
          )
        })}
      </div>
      <SeverityLegend />
    </div>
  )
}
