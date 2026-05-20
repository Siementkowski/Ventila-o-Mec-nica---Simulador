function Sparkline({ history, color, width = 80, height = 28 }) {
  const nums = (history ?? []).filter(v => typeof v === 'number')
  if (nums.length < 2) return <div style={{ width, height }} />

  const lo  = Math.min(...nums)
  const hi  = Math.max(...nums)
  const rng = hi - lo || 1

  const pts = nums.map((v, i) => {
    const x = (i / (nums.length - 1)) * width
    const y = height - 2 - ((v - lo) / rng) * (height - 4)
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')

  return (
    <svg width={width} height={height} style={{ display: 'block' }}>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.5" strokeLinejoin="round" opacity="0.75" />
    </svg>
  )
}

export default function VitalSign({
  label, value, unit,
  color = '#00ff88',
  history = [],
  criticalLow, criticalHigh,
  warnLow, warnHigh,
}) {
  const num = typeof value === 'number' ? value : null

  let displayColor = color
  let pulse = false
  if (num !== null) {
    if ((criticalLow  !== undefined && num < criticalLow) ||
        (criticalHigh !== undefined && num > criticalHigh)) {
      displayColor = 'var(--alarm-critical)'
      pulse = true
    } else if ((warnLow  !== undefined && num < warnLow) ||
               (warnHigh !== undefined && num > warnHigh)) {
      displayColor = 'var(--alarm-high)'
    }
  }

  return (
    <div className="vital-sign">
      <div className="vital-label">{label}</div>
      <div className={`vital-value ${pulse ? 'pulse-critical' : ''}`} style={{ color: displayColor }}>
        {num !== null ? num : '—'}
      </div>
      <div className="vital-unit">{unit}</div>
      <Sparkline history={history} color={displayColor} />
    </div>
  )
}
