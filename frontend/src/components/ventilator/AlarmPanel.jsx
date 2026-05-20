import { useState, useEffect, useRef } from 'react'

const LEVEL_CONFIG = {
  CRITICAL: { color: 'var(--alarm-critical)', blink: true,  icon: '⚠' },
  HIGH:     { color: 'var(--alarm-high)',     blink: false, icon: '⚠' },
  MEDIUM:   { color: 'var(--alarm-medium)',   blink: false, icon: 'ℹ' },
  LOW:      { color: 'var(--alarm-low)',       blink: false, icon: 'ℹ' },
}

export default function AlarmPanel({ alarms = [] }) {
  const [silenced, setSilenced] = useState(false)
  const [blink, setBlink]       = useState(true)
  const silenceTimer = useRef(null)

  // Blink at 1Hz for critical alarms
  useEffect(() => {
    const id = setInterval(() => setBlink(b => !b), 500)
    return () => clearInterval(id)
  }, [])

  const silenceAlarms = () => {
    setSilenced(true)
    clearTimeout(silenceTimer.current)
    silenceTimer.current = setTimeout(() => setSilenced(false), 120_000)
  }

  // Re-trigger if new critical alarm arrives while silenced
  useEffect(() => {
    const hasCritical = alarms.some(a => a.level === 'CRITICAL')
    if (hasCritical) setSilenced(false)
  }, [alarms])

  const sorted = [...alarms].sort((a, b) => {
    const order = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3 }
    return (order[a.level] ?? 9) - (order[b.level] ?? 9)
  })

  const topLevel = sorted[0]?.level

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      gap: 8,
      padding: '4px 12px',
      background: sorted.length > 0 ? 'rgba(255,34,0,0.06)' : 'transparent',
      borderBottom: `1px solid ${sorted.length > 0 ? 'var(--alarm-critical)' : 'var(--border-dim)'}`,
      minHeight: 36,
      overflow: 'hidden',
    }}>
      {sorted.length === 0 ? (
        <span style={{ fontSize: 10, color: 'var(--text-label)', letterSpacing: 1 }}>
          — SEM ALARMES —
        </span>
      ) : (
        <>
          {/* Alarm list */}
          <div style={{ display: 'flex', gap: 8, flex: 1, flexWrap: 'nowrap', overflow: 'hidden' }}>
            {sorted.slice(0, 4).map((alarm, i) => {
              const cfg = LEVEL_CONFIG[alarm.level] || LEVEL_CONFIG.LOW
              const isBlink = cfg.blink && !silenced && blink
              return (
                <span
                  key={`${alarm.code}-${i}`}
                  style={{
                    display: 'flex', alignItems: 'center', gap: 4,
                    fontSize: 10,
                    color: silenced ? 'var(--text-label)' : (isBlink ? 'transparent' : cfg.color),
                    whiteSpace: 'nowrap',
                    transition: 'color 0.1s',
                  }}
                >
                  <span style={{ fontSize: 11 }}>{cfg.icon}</span>
                  {alarm.message}
                </span>
              )
            })}
            {sorted.length > 4 && (
              <span style={{ fontSize: 10, color: 'var(--text-label)' }}>
                +{sorted.length - 4} mais
              </span>
            )}
          </div>

          {/* Silence button */}
          <button
            onClick={silenceAlarms}
            disabled={silenced}
            style={{
              padding: '3px 10px',
              background: 'transparent',
              border: `1px solid ${silenced ? 'var(--border-dim)' : 'var(--alarm-high)'}`,
              borderRadius: 3,
              color: silenced ? 'var(--text-label)' : 'var(--alarm-high)',
              fontSize: 9,
              letterSpacing: 1,
              cursor: silenced ? 'not-allowed' : 'pointer',
              flexShrink: 0,
              fontFamily: 'var(--font-mono)',
            }}
          >
            {silenced ? 'SILENCIADO' : 'SILENCIAR'}
          </button>
        </>
      )}
    </div>
  )
}
