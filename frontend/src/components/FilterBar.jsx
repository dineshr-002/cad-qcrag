const OPTIONS = [
  { key: 'critical', label: 'Critical', color: 'var(--error)' },
  { key: 'major', label: 'Major', color: 'var(--warn)' },
  { key: 'minor', label: 'Minor', color: '#ba9500' },
  { key: 'review', label: 'Review', color: 'var(--info)' },
]

export default function FilterBar({ filters, onToggle, onShowAll, visibleCount = 0, totalCount = 0, allActive = false }) {
  return (
    <div style={{ padding: '10px 14px', borderBottom: '1px solid var(--border)' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, marginBottom: 8 }}>
        <span style={{
          fontFamily: 'var(--mono)',
          fontSize: 10,
          fontWeight: 700,
          letterSpacing: '0.08em',
          textTransform: 'uppercase',
          color: 'var(--text-faint)',
        }}>
          Visible {visibleCount} of {totalCount}
        </span>
      </div>

      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
        <button
          type="button"
          onClick={onShowAll}
          style={{
            padding: '4px 9px',
            borderRadius: 'var(--r-sm)',
            border: `1px solid ${allActive ? 'var(--accent)' : 'var(--border)'}`,
            background: allActive ? 'var(--panel)' : 'transparent',
            color: allActive ? 'var(--accent)' : 'var(--text-faint)',
            fontFamily: 'var(--mono)',
            fontSize: 10,
            fontWeight: 700,
            letterSpacing: '0.06em',
            textTransform: 'uppercase',
            cursor: 'pointer',
          }}
        >
          All
        </button>

        {OPTIONS.map(option => {
          const active = filters[option.key]
          return (
            <button
              key={option.key}
              type="button"
              onClick={() => onToggle(option.key)}
              style={{
                padding: '4px 9px',
                borderRadius: 'var(--r-sm)',
                border: `1px solid ${active ? option.color : 'var(--border)'}`,
                background: active ? 'var(--panel)' : 'transparent',
                color: active ? option.color : 'var(--text-faint)',
                fontFamily: 'var(--mono)',
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.06em',
                textTransform: 'uppercase',
                cursor: 'pointer',
              }}
            >
              {option.label}
            </button>
          )
        })}
      </div>
    </div>
  )
}
