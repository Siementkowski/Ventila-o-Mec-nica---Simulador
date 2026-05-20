import { useEffect, useRef } from 'react'
import { useGameStore } from '../../store/gameStore'

function tickToTime(tick) {
  if (!tick) return 'T+00:00'
  const m = Math.floor(tick / 60).toString().padStart(2, '0')
  const s = (tick % 60).toString().padStart(2, '0')
  return `T+${m}:${s}`
}

function severityIcon(sev) {
  switch ((sev ?? '').toLowerCase()) {
    case 'critical':  return '🔴'
    case 'high':
    case 'warning':   return '⚠'
    case 'medium':    return '●'
    default:          return '○'
  }
}

export default function ClinicalNotes() {
  const { narrativeQueue } = useGameStore()
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [narrativeQueue.length])

  return (
    <div className="clinical-notes">
      <div className="cn-header">EVOLUÇÃO CLÍNICA</div>

      <div className="cn-feed">
        {narrativeQueue.length === 0 ? (
          <div className="cn-empty">Aguardando evolução clínica…</div>
        ) : (
          narrativeQueue.map((ev, i) => {
            const sev = (ev.severity ?? 'info').toLowerCase()
            const isCrit = sev === 'critical'
            return (
              <div key={i} className={`cn-event cn-sev-${sev} ${isCrit ? 'pulse-critical' : ''}`}>
                <div className="cn-event-header">
                  <span className="cn-icon">{severityIcon(sev)}</span>
                  <span className="cn-time">{tickToTime(ev.tick)}</span>
                </div>
                <div className="cn-message">{ev.message}</div>
              </div>
            )
          })
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
