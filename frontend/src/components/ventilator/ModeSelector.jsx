const MODES = ['VCV', 'PCV', 'PSV', 'SIMV']

export default function ModeSelector({ currentMode, onModeChange, disabled = false }) {
  return (
    <div style={{ display: 'flex', gap: 6 }}>
      {MODES.map(mode => {
        const active = mode === currentMode
        return (
          <button
            key={mode}
            onClick={() => !disabled && onModeChange(mode)}
            style={{
              position: 'relative',
              padding: '6px 12px',
              background: active ? 'var(--bg-button-active)' : 'var(--bg-button)',
              border: `1px solid ${active ? 'var(--knob-fill)' : 'var(--border-panel)'}`,
              borderRadius: 3,
              color: active ? 'var(--text-value)' : 'var(--text-label)',
              fontFamily: 'var(--font-mono)',
              fontSize: 11,
              letterSpacing: 1,
              cursor: disabled ? 'not-allowed' : 'pointer',
              opacity: disabled ? 0.5 : 1,
              transition: 'all 0.15s',
              boxShadow: active ? `0 0 8px var(--knob-fill)` : 'none',
              paddingLeft: 20,
            }}
          >
            {/* LED indicator */}
            <span style={{
              position: 'absolute', left: 6, top: '50%', transform: 'translateY(-50%)',
              width: 6, height: 6, borderRadius: '50%',
              background: active ? 'var(--led-green)' : 'var(--led-off)',
              boxShadow: active ? '0 0 4px var(--led-green)' : 'none',
              transition: 'all 0.15s',
            }} />
            {mode}
          </button>
        )
      })}
    </div>
  )
}
