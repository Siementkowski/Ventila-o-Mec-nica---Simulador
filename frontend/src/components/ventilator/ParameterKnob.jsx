import { useRef, useState, useCallback, useEffect } from 'react'

const SIZE = 72
const CENTER = SIZE / 2
const RADIUS = 28
const START_ANGLE = 135   // degrees — bottom-left
const END_ANGLE   = 405   // degrees — bottom-right (270° sweep)
const SWEEP       = END_ANGLE - START_ANGLE

function polarToXY(angleDeg, r) {
  const rad = (angleDeg - 90) * (Math.PI / 180)
  return { x: CENTER + r * Math.cos(rad), y: CENTER + r * Math.sin(rad) }
}

function describeArc(startDeg, endDeg, r) {
  const s = polarToXY(startDeg, r)
  const e = polarToXY(endDeg, r)
  const large = endDeg - startDeg > 180 ? 1 : 0
  return `M ${s.x} ${s.y} A ${r} ${r} 0 ${large} 1 ${e.x} ${e.y}`
}

function valueToAngle(value, min, max) {
  const frac = Math.max(0, Math.min(1, (value - min) / (max - min)))
  return START_ANGLE + frac * SWEEP
}

export default function ParameterKnob({
  label, value, min, max, step = 1, unit = '',
  onChange, disabled = false,
  warnBelow = null, warnAbove = null,
  formatDisplay = null,
}) {
  const dragRef = useRef(null)
  const [editing, setEditing] = useState(false)
  const [inputVal, setInputVal] = useState('')

  const fillAngle = valueToAngle(value, min, max)
  const isWarning = (warnBelow !== null && value < warnBelow) ||
                    (warnAbove !== null && value > warnAbove)

  const trackColor = disabled ? '#333344' : 'var(--knob-track)'
  const fillColor  = disabled ? '#334455'
                   : isWarning ? 'var(--alarm-high)'
                   : 'var(--knob-fill)'
  const textColor  = disabled ? '#555566' : isWarning ? 'var(--alarm-high)' : 'var(--text-value)'

  // ── Drag interaction ──────────────────────────────────────────────────
  const onMouseDown = useCallback((e) => {
    if (disabled || editing) return
    e.preventDefault()
    const startY = e.clientY
    const startVal = value

    const onMove = (me) => {
      const delta = startY - me.clientY  // drag up = positive
      const range = max - min
      const sensitivity = range / 120    // 120px = full range
      const raw = startVal + delta * sensitivity
      const snapped = Math.round(raw / step) * step
      const clamped = Math.max(min, Math.min(max, snapped))
      onChange?.(clamped)
    }

    const onUp = () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }

    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
  }, [disabled, editing, value, min, max, step, onChange])

  // ── Touch support ─────────────────────────────────────────────────────
  const onTouchStart = useCallback((e) => {
    if (disabled || editing) return
    const startY = e.touches[0].clientY
    const startVal = value

    const onMove = (te) => {
      const delta = startY - te.touches[0].clientY
      const range = max - min
      const sensitivity = range / 120
      const raw = startVal + delta * sensitivity
      const snapped = Math.round(raw / step) * step
      onChange?.(Math.max(min, Math.min(max, snapped)))
    }

    const onEnd = () => {
      window.removeEventListener('touchmove', onMove)
      window.removeEventListener('touchend', onEnd)
    }

    window.addEventListener('touchmove', onMove, { passive: true })
    window.addEventListener('touchend', onEnd)
  }, [disabled, editing, value, min, max, step, onChange])

  // ── Double-click: direct input ────────────────────────────────────────
  const onDblClick = useCallback(() => {
    if (disabled) return
    setInputVal(String(value))
    setEditing(true)
  }, [disabled, value])

  const commitInput = useCallback(() => {
    const n = parseFloat(inputVal)
    if (!isNaN(n)) {
      const clamped = Math.max(min, Math.min(max, Math.round(n / step) * step))
      onChange?.(clamped)
    }
    setEditing(false)
  }, [inputVal, min, max, step, onChange])

  const displayValue = formatDisplay ? formatDisplay(value) : value

  return (
    <div
      style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center',
        gap: 2, cursor: disabled ? 'not-allowed' : 'ns-resize', opacity: disabled ? 0.4 : 1,
      }}
      onMouseDown={onMouseDown}
      onTouchStart={onTouchStart}
      onDoubleClick={onDblClick}
    >
      {/* Unit above */}
      <span style={{ fontSize: 9, color: 'var(--text-label)', letterSpacing: 1, textTransform: 'uppercase', height: 12 }}>
        {unit}
      </span>

      {/* SVG knob */}
      <svg width={SIZE} height={SIZE} style={{ flexShrink: 0 }}>
        {/* Background circle */}
        <circle cx={CENTER} cy={CENTER} r={RADIUS + 4} fill="var(--bg-knob)" />

        {/* Track arc */}
        <path
          d={describeArc(START_ANGLE, END_ANGLE, RADIUS)}
          fill="none" stroke={trackColor} strokeWidth={4} strokeLinecap="round"
        />

        {/* Fill arc */}
        {!disabled && (
          <path
            d={describeArc(START_ANGLE, fillAngle, RADIUS)}
            fill="none" stroke={fillColor} strokeWidth={4} strokeLinecap="round"
          />
        )}

        {/* Indicator dot */}
        {(() => {
          const dot = polarToXY(fillAngle, RADIUS)
          return (
            <circle
              cx={dot.x} cy={dot.y} r={3}
              fill={disabled ? '#334455' : 'var(--knob-indicator)'}
            />
          )
        })()}

        {/* Center value */}
        {editing ? (
          <foreignObject x={8} y={CENTER - 12} width={SIZE - 16} height={24}>
            <input
              type="number"
              value={inputVal}
              onChange={e => setInputVal(e.target.value)}
              onBlur={commitInput}
              onKeyDown={e => { if (e.key === 'Enter') commitInput(); if (e.key === 'Escape') setEditing(false) }}
              autoFocus
              style={{
                width: '100%', background: 'transparent', border: 'none',
                color: textColor, fontFamily: 'var(--font-mono)', fontSize: 13,
                textAlign: 'center', outline: 'none',
              }}
            />
          </foreignObject>
        ) : (
          <text
            x={CENTER} y={CENTER + 5}
            textAnchor="middle"
            fill={textColor}
            fontSize={13}
            fontFamily="var(--font-mono)"
            fontWeight="bold"
          >
            {displayValue}
          </text>
        )}
      </svg>

      {/* Label below */}
      <span style={{ fontSize: 9, color: 'var(--text-label)', letterSpacing: 0.5, textAlign: 'center', maxWidth: SIZE }}>
        {label}
      </span>
    </div>
  )
}
