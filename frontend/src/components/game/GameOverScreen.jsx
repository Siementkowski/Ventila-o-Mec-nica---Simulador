import { useEffect, useRef } from 'react'

// Flatline ECG canvas
function FlatlineCanvas() {
  const ref = useRef(null)
  useEffect(() => {
    const c = ref.current
    if (!c) return
    const ctx = c.getContext('2d')
    const W = c.width, H = c.height
    const mid = H / 2

    // Draw a brief QRS then flatline
    ctx.fillStyle = '#050510'
    ctx.fillRect(0, 0, W, H)

    ctx.strokeStyle = '#ff2200'
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(0, mid)
    ctx.lineTo(W * 0.3, mid)          // flat before
    ctx.lineTo(W * 0.35, mid - 30)    // Q spike
    ctx.lineTo(W * 0.4, mid + 20)
    ctx.lineTo(W * 0.42, mid - 5)
    ctx.lineTo(W * 0.45, mid)          // back to flat
    ctx.lineTo(W, mid)                 // flatline
    ctx.stroke()
  }, [])
  return <canvas ref={ref} width={500} height={80} className="flatline-canvas" />
}

export default function GameOverScreen({ result, caseId, onViewFeedback, onRestart, onMenu }) {
  const isDefeat  = result?.result !== 'victory'
  const reason    = result?.reason || result?.message || 'Falha clínica'

  return (
    <div className="gameover-screen">
      {/* Monitor backdrop */}
      <div className="gameover-monitor">
        <div className="gameover-alarms">
          {['ALARME CRÍTICO', 'CÓDIGO AZUL', 'SUPORTE DE VIDA'].map(t => (
            <span key={t} className="gameover-alarm-tag pulse-critical">{t}</span>
          ))}
        </div>

        <FlatlineCanvas />

        <div className="gameover-vitals-row">
          {[['SpO₂', '--'], ['FC', '--'], ['PA', '--/--']].map(([l, v]) => (
            <div key={l} className="gameover-vital">
              <span className="gv-label">{l}</span>
              <span className="gv-value pulse-critical">–––</span>
            </div>
          ))}
        </div>
      </div>

      {/* Result card */}
      <div className="gameover-card">
        <div className="gameover-result-icon">✗</div>
        <div className="gameover-title">FALHA CLÍNICA</div>
        <div className="gameover-reason">{reason}</div>

        <div className="gameover-actions">
          <button className="btn-primary" onClick={onViewFeedback}>
            ANÁLISE DO CASO
          </button>
          <button className="btn-secondary" onClick={onRestart}>
            TENTAR NOVAMENTE
          </button>
          <button className="btn-ghost" onClick={onMenu}>
            MENU
          </button>
        </div>
      </div>
    </div>
  )
}
