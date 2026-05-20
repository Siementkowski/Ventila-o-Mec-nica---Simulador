import { useRef, useEffect, useCallback } from 'react'

const WAVES = [
  { key: 'pressure', label: 'Pressão (cmH₂O)', color: '#ffdd00', min: -2, max: 50 },
  { key: 'flow',     label: 'Fluxo (L/min)',   color: '#00ff88', min: -40, max: 80 },
  { key: 'volume',   label: 'Volume (ml)',      color: '#00aaff', min: -20, max: 700 },
]

const HISTORY_SECONDS = 12

// Generate one respiratory cycle worth of synthetic waveform points
function generateCycle(type, ppeak, pplat, peep, mode, ieRatio, pts) {
  const tInsp = Math.round(pts * ieRatio)
  const tExp  = pts - tInsp
  const out   = new Float32Array(pts)

  if (type === 'pressure') {
    for (let i = 0; i < pts; i++) {
      if (i < tInsp) {
        const t = i / tInsp
        if (t < 0.15)      out[i] = peep + (ppeak - peep) * (t / 0.15)
        else if (t < 0.3)  out[i] = ppeak - (ppeak - pplat) * ((t - 0.15) / 0.15)
        else               out[i] = pplat
      } else {
        const te = (i - tInsp) / tExp
        const tau = 0.3
        out[i] = peep + (pplat - peep) * Math.exp(-te / tau)
      }
    }
  } else if (type === 'flow') {
    const peakFlow = mode === 'VCV' ? 60 : 50
    for (let i = 0; i < pts; i++) {
      if (i < tInsp) {
        out[i] = mode === 'VCV'
          ? peakFlow
          : peakFlow * Math.exp(-(i / tInsp) * 2.5)  // decelerating in PCV/PSV
      } else {
        const te = (i - tInsp) / tExp
        out[i] = -peakFlow * 0.6 * Math.exp(-te * 3)
      }
    }
  } else { // volume
    let vol = 0
    const tidal = pplat > 0 ? (pplat - peep) * 30 + 200 : 400  // rough estimate
    for (let i = 0; i < pts; i++) {
      if (i < tInsp) {
        vol = tidal * (i / tInsp)
      } else {
        const te = (i - tInsp) / tExp
        vol = tidal * Math.exp(-te * 3)
      }
      out[i] = vol
    }
  }
  return out
}

export default function WaveformDisplay({ readings, mode, params }) {
  const canvasRef = useRef(null)
  const animRef   = useRef(null)
  const stateRef  = useRef({
    posX: 0,          // current cursor X in pixels
    lastTs: 0,
  })

  const ppeak  = readings?.ppeak  ?? 20
  const pplat  = readings?.pplat  ?? 18
  const peep   = params?.peep     ?? 5
  const rr     = params?.respiratoryRate ?? 14
  const ieRatio = params?.ieRatio ?? 0.333

  const drawWaves = useCallback(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    const W = canvas.width
    const H = canvas.height
    const stripH = H / WAVES.length

    const now = performance.now()
    const dt  = now - (stateRef.current.lastTs || now)
    stateRef.current.lastTs = now

    const pxPerSec = W / HISTORY_SECONDS
    const cyclePx  = pxPerSec * (60 / rr)
    const ptsPerCycle = Math.max(20, Math.round(cyclePx))

    // Advance cursor
    stateRef.current.posX = (stateRef.current.posX + dt * pxPerSec / 1000) % W

    // Clear
    ctx.fillStyle = '#080810'
    ctx.fillRect(0, 0, W, H)

    // Grid lines
    ctx.strokeStyle = '#1a1a30'
    ctx.lineWidth = 1
    for (let x = 0; x < W; x += pxPerSec) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke()
    }
    for (let i = 0; i < WAVES.length; i++) {
      const y = stripH * i + stripH / 2
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke()
    }

    // Cursor line
    ctx.strokeStyle = '#2a2a4a'
    ctx.lineWidth = 2
    const curX = stateRef.current.posX
    ctx.beginPath(); ctx.moveTo(curX, 0); ctx.lineTo(curX, H); ctx.stroke()

    // Draw each waveform
    WAVES.forEach(({ key, color, min, max }, waveIdx) => {
      const y0 = waveIdx * stripH
      const cycle = generateCycle(key, ppeak, pplat, peep, mode, ieRatio, ptsPerCycle)

      ctx.strokeStyle = color
      ctx.lineWidth = 1.5
      ctx.beginPath()

      let started = false
      for (let px = 0; px < W; px++) {
        // Which point in the cycle does this pixel correspond to?
        const offsetPx = (px - curX + W) % W  // distance behind cursor
        const cyclePos = ((W - offsetPx) / cyclePx) % 1
        const sampleIdx = Math.floor(cyclePos * ptsPerCycle)
        const val = cycle[sampleIdx] ?? 0

        const norm = (val - min) / (max - min)
        const py = y0 + stripH - norm * stripH * 0.8 - stripH * 0.1

        if (!started) { ctx.moveTo(px, py); started = true }
        else ctx.lineTo(px, py)
      }
      ctx.stroke()

      // Label
      ctx.fillStyle = color
      ctx.font = '9px var(--font-mono, monospace)'
      ctx.fillText(WAVES[waveIdx].label, 4, y0 + 12)
    })

    animRef.current = requestAnimationFrame(drawWaves)
  }, [ppeak, pplat, peep, rr, mode, ieRatio])

  useEffect(() => {
    animRef.current = requestAnimationFrame(drawWaves)
    return () => cancelAnimationFrame(animRef.current)
  }, [drawWaves])

  // Resize canvas to match element size
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ro = new ResizeObserver(() => {
      canvas.width  = canvas.offsetWidth
      canvas.height = canvas.offsetHeight
    })
    ro.observe(canvas)
    canvas.width  = canvas.offsetWidth
    canvas.height = canvas.offsetHeight
    return () => ro.disconnect()
  }, [])

  return (
    <canvas
      ref={canvasRef}
      style={{ width: '100%', height: '100%', display: 'block' }}
    />
  )
}
