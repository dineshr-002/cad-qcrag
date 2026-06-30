const SEVERITY_META = {
  critical: { label: 'Critical', bg: 'var(--error-dim)', color: 'var(--error)', dot: 'var(--error)' },
  major:    { label: 'Major', bg: 'var(--warn-dim)', color: 'var(--warn)', dot: 'var(--warn)' },
  minor:    { label: 'Minor', bg: 'rgba(240,211,58,0.18)', color: '#806700', dot: '#ba9500' },
  review:   { label: 'Review', bg: 'var(--info-dim)', color: 'var(--info)', dot: 'var(--info)' },
}

export default function SummaryHeader({ findings = [], annotatedImageUrl, drawingId }) {
  const counts = findings.reduce((acc, finding) => {
    acc[finding.severity] = (acc[finding.severity] || 0) + 1
    return acc
  }, {})

  return (
    <div style={{ padding: '14px 14px 12px', borderBottom: '1px solid var(--border)' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, marginBottom: 10 }}>
        <div>
          <div style={{
            fontFamily: 'var(--display)',
            fontSize: 13,
            fontWeight: 700,
            color: 'var(--text-hi)',
            letterSpacing: '0.06em',
            textTransform: 'uppercase',
          }}>
            Visual Audit
          </div>
          <div style={{ fontFamily: 'var(--mono)', fontSize: 11, color: 'var(--text-faint)', marginTop: 2 }}>
            {findings.length} issue{findings.length !== 1 ? 's' : ''}
          </div>
        </div>

        {annotatedImageUrl && (
          <a
            href={annotatedImageUrl}
            download={`annotated_${drawingId || 'drawing'}.png`}
            style={{
              fontFamily: 'var(--mono)',
              fontSize: 10,
              fontWeight: 700,
              color: 'var(--accent)',
              textDecoration: 'none',
              background: 'var(--accent-dim)',
              border: '1px solid var(--accent)',
              borderRadius: 'var(--r-sm)',
              padding: '4px 8px',
              letterSpacing: '0.06em',
              textTransform: 'uppercase',
            }}
          >
            Save
          </a>
        )}
      </div>

      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
        {Object.entries(SEVERITY_META).map(([key, meta]) => counts[key] ? (
          <span
            key={key}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              padding: '3px 8px',
              borderRadius: 'var(--r-xs)',
              background: meta.bg,
              color: meta.color,
              fontFamily: 'var(--mono)',
              fontSize: 10,
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
            }}
          >
            <span style={{ width: 7, height: 7, borderRadius: '50%', background: meta.dot }} />
            {counts[key]} {meta.label}
          </span>
        ) : null)}
      </div>
    </div>
  )
}
