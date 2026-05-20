import { useRef, useEffect } from 'react'
import { useVentilatorStore } from '../../store/ventilatorStore'
import { useGameStore }        from '../../store/gameStore'
import VitalSign               from './VitalSigns'

// ── Scrolling ECG canvas ──────────────────────────────────────────────────────
function EcgCanvas({ heartRate = 75 }) {
  const canvasRef = useRef(null)
  const hrRef     = useRef(heartRate)
  const animRef   = useRef(null)

  useEffect(() => { hrRef.current = heartRate }, [heartRate])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const W = canvas.width, H = canvas.height
    const ctx = canvas.getContext('2d')

    // Off-screen buffer for scrolling
    const buf  = document.createElement('canvas')
    buf.width  = W; buf.height = H
    const bctx = buf.getContext('2d')
    bctx.fillStyle = '#050510'
    bctx.fillRect(0, 0, W, H)

    const mid = H / 2
    const amp = H * 0.38
    const speed = 2   // px per frame

    // Returns ECG amplitude [0,1] for phase t∈[0,1]
    function ecgAmp(t) {
      if (t < 0.05)        return 0
      if (t < 0.15)        return Math.sin((t - 0.05) / 0.1  * Math.PI) * 0.18
      if (t < 0.35)        return 0
      if (t < 0.40)        return -Math.sin((t - 0.35) / 0.05 * Math.PI) * 0.12
      if (t < 0.50)        return Math.sin((t - 0.40) / 0.10 * Math.PI) * 1.0
      if (t < 0.55)        return -Math.sin((t - 0.50) / 0.05 * Math.PI) * 0.18
      if (t < 0.56)        return 0
      if (t < 0.76)        return Math.sin((t - 0.56) / 0.20 * Math.PI) * 0.28
      return 0
    }

    let beatPx = 0
    let lastY  = mid

    function frame() {
      const pxPerBeat = Math.max(40, (60 / hrRef.current) * 60 * speed)

      // Scroll buffer left
      bctx.drawImage(buf, -speed, 0)
      bctx.fillStyle = '#050510'
      bctx.fillRect(W - speed, 0, speed + 1, H)

      // Draw new strip on right edge
      for (let i = 0; i < speed; i++) {
        const t = (beatPx % pxPerBeat) / pxPerBeat
        const y = mid - ecgAmp(t) * amp

        bctx.beginPath()
        bctx.strokeStyle = '#00ff44'
        bctx.lineWidth   = 1.5
        bctx.moveTo(W - speed + i,     lastY)
        bctx.lineTo(W - speed + i + 1, y)
        bctx.stroke()

        lastY = y
        beatPx++
      }

      ctx.drawImage(buf, 0, 0)
      animRef.current = requestAnimationFrame(frame)
    }

    animRef.current = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(animRef.current)
  }, []) // only runs once; hrRef tracks live HR

  return <canvas ref={canvasRef} width={300} height={56} className="ecg-canvas" />
}

// ── PatientMonitor ────────────────────────────────────────────────────────────
export default function PatientMonitor() {
  const { vitals }         = useVentilatorStore()
  const { patientHistory } = useGameStore()

  const hist = (key) => patientHistory.map(h => h[key]).filter(v => typeof v === 'number')

  const hasBP  = typeof vitals.bpSystolic === 'number' && typeof vitals.bpDiastolic === 'number'
  const bpText = hasBP ? `${vitals.bpSystolic}/${vitals.bpDiastolic}` : '—/—'
  const map    = hasBP ? Math.round((vitals.bpSystolic + 2 * vitals.bpDiastolic) / 3) : null

  const hrNum  = typeof vitals.heartRate === 'number' ? vitals.heartRate : 75

  return (
    <div className="patient-monitor">
      {/* SpO2 */}
      <VitalSign
        label="SpO₂" value={vitals.spo2} unit="%"
        color="#00ff88" history={hist('spo2')}
        criticalLow={90} warnLow={94}
      />

      {/* ECG + FC */}
      <div className="monitor-ecg-block">
        <div className="vital-sign" style={{ borderRight: 'none', minWidth: 80 }}>
          <div className="vital-label">FC</div>
          <div className={`vital-value ${hrNum < 40 || hrNum > 180 ? 'pulse-critical' : ''}`}
            style={{ color: hrNum < 40 || hrNum > 180 ? 'var(--alarm-critical)'
                           : hrNum < 50 || hrNum > 120 ? 'var(--alarm-high)'
                           : '#00ff44' }}>
            {typeof vitals.heartRate === 'number' ? vitals.heartRate : '—'}
          </div>
          <div className="vital-unit">bpm</div>
          <div style={{ height: 28 }} />
        </div>
        <div className="ecg-strip">
          <div className="vital-label" style={{ marginBottom: 4 }}>ECG</div>
          <EcgCanvas heartRate={hrNum} />
        </div>
      </div>

      {/* PA */}
      <div className="vital-sign">
        <div className="vital-label">PA</div>
        <div className="vital-value" style={{ color: '#00ccff', fontSize: '1.5rem' }}>{bpText}</div>
        <div className="vital-unit">{map ? `(${map}) mmHg` : 'mmHg'}</div>
        <div style={{ height: 28 }} />
      </div>

      {/* Temp */}
      <VitalSign
        label="Temp" value={vitals.temperature} unit="°C"
        color="#ffaa44" history={hist('temperature')}
        warnHigh={38.5} criticalHigh={39.5}
      />

      {/* FR */}
      <VitalSign
        label="FR" value={vitals.respiratoryRate} unit="rpm"
        color="#aaaaff" history={hist('respiratoryRate')}
        criticalLow={5} warnLow={8} warnHigh={30} criticalHigh={40}
      />
    </div>
  )
}
