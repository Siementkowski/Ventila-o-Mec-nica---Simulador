import { useGameStore } from '../../store/gameStore'

function fmtTime(ticks) {
  if (!ticks) return '—'
  const m = Math.floor(ticks / 60)
  const s = ticks % 60
  return `${m}m ${s.toString().padStart(2, '0')}s`
}

// SpO2 sparkline timeline using patientHistory
function Spo2Timeline({ history }) {
  if (!history || history.length < 2) return null

  const values = history.map(h => h.spo2).filter(v => typeof v === 'number')
  if (values.length < 2) return null

  const W = 560, H = 80
  const min = Math.max(70, Math.min(...values) - 2)
  const max = Math.min(100, Math.max(...values) + 1)
  const rng = max - min || 1

  const pts = values.map((v, i) => {
    const x = (i / (values.length - 1)) * W
    const y = H - 4 - ((v - min) / rng) * (H - 8)
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')

  // Color segments: red below 94, yellow 94-97, green above
  const color = v => v < 90 ? '#ff2200' : v < 94 ? '#ffaa00' : '#00ff88'
  const lastVal = values[values.length - 1]

  return (
    <div className="fb-timeline-wrap">
      <div className="fb-timeline-label">SpO₂ ao longo do tempo</div>
      <svg width={W} height={H} className="fb-timeline-svg">
        {/* Reference lines */}
        {[90, 94, 100].map(ref => {
          const y = H - 4 - ((ref - min) / rng) * (H - 8)
          return (
            <g key={ref}>
              <line x1={0} y1={y} x2={W} y2={y} stroke="#333355" strokeWidth="1" strokeDasharray="4 3" />
              <text x={W - 2} y={y - 2} fill="#555577" fontSize="9" textAnchor="end">{ref}%</text>
            </g>
          )
        })}
        <polyline points={pts} fill="none" stroke={color(lastVal)} strokeWidth="2" strokeLinejoin="round" />
        {/* Critical threshold fill */}
        <clipPath id="below90">
          <rect x="0" y={H - 4 - ((90 - min) / rng) * (H - 8)} width={W} height={H} />
        </clipPath>
        <polyline points={pts} fill="none" stroke="#ff2200" strokeWidth="2.5" clipPath="url(#below90)" />
      </svg>
    </div>
  )
}

// Single feedback item card
function FeedbackItem({ item }) {
  return (
    <div className={`fb-item ${item.is_correct ? 'fb-correct' : 'fb-error'}`}>
      <div className="fb-item-icon">{item.is_correct ? '✓' : '✗'}</div>
      <div className="fb-item-body">
        <div className="fb-item-title">{item.title}</div>
        <div className="fb-item-category">{item.category}</div>
        {item.explanation && <div className="fb-item-text">{item.explanation}</div>}
        {item.impact && <div className="fb-item-impact">Impacto: {item.impact}</div>}
        {item.refs?.length > 0 && (
          <div className="fb-item-refs">{item.refs.join(' · ')}</div>
        )}
      </div>
    </div>
  )
}

// Literature reference block
function RefBlock({ refKey, ref }) {
  return (
    <div className="fb-ref">
      <div className="fb-ref-title">{ref.title}</div>
      <div className="fb-ref-journal">{ref.journal}</div>
      <div className="fb-ref-summary">{ref.summary}</div>
      {ref.doi && (
        <div className="fb-ref-doi">DOI: {ref.doi}</div>
      )}
    </div>
  )
}

export default function FeedbackScreen({ feedbackData, gameOverInfo, caseId, onRestart, onMenu }) {
  const { patientHistory } = useGameStore()

  const isVictory = gameOverInfo?.result === 'victory'
  const score     = feedbackData?.overall_score
  const duration  = feedbackData?.duration_ticks ?? 0

  const correct = (feedbackData?.items ?? []).filter(i => i.is_correct)
  const errors  = (feedbackData?.items ?? []).filter(i => !i.is_correct)
  const refs    = feedbackData?.references ?? {}

  return (
    <div className="feedback-screen">
      {/* Header */}
      <div className="fb-header">
        <div className="fb-header-left">
          <div className="fb-case-label">ANÁLISE DO CASO</div>
          <div className="fb-case-name">{caseId?.replace(/_/g, ' ').toUpperCase()}</div>
        </div>
        <div className="fb-result-badge" style={{
          color: isVictory ? 'var(--led-green)' : 'var(--alarm-critical)',
          borderColor: isVictory ? 'var(--led-green)' : 'var(--alarm-critical)',
        }}>
          {isVictory ? '✓ PACIENTE ESTABILIZADO' : '✗ FALHA CLÍNICA'}
        </div>
        <div className="fb-stats">
          <div><span className="fb-stat-label">TEMPO</span><span className="fb-stat-val">{fmtTime(duration)}</span></div>
          {score != null && (
            <div><span className="fb-stat-label">SCORE</span>
              <span className="fb-stat-val" style={{ color: score >= 70 ? 'var(--led-green)' : score >= 40 ? 'var(--alarm-high)' : 'var(--alarm-critical)' }}>
                {score.toFixed(0)}/100
              </span>
            </div>
          )}
        </div>
      </div>

      <div className="fb-body">
        {/* Timeline */}
        <div className="fb-timeline-section">
          <Spo2Timeline history={patientHistory} />
        </div>

        {/* Columns */}
        <div className="fb-columns">
          {/* Errors */}
          <div className="fb-col">
            <div className="fb-col-title fb-col-error">✗ PONTOS DE MELHORIA ({errors.length})</div>
            {errors.length === 0
              ? <div className="fb-empty">Nenhum erro identificado</div>
              : errors.map((item, i) => <FeedbackItem key={i} item={item} />)
            }
          </div>

          {/* Correct */}
          <div className="fb-col">
            <div className="fb-col-title fb-col-correct">✓ ACERTOS ({correct.length})</div>
            {correct.length === 0
              ? <div className="fb-empty">—</div>
              : correct.map((item, i) => <FeedbackItem key={i} item={item} />)
            }
          </div>
        </div>

        {/* References */}
        {Object.keys(refs).length > 0 && (
          <div className="fb-refs-section">
            <div className="fb-refs-title">PARA ESTUDAR</div>
            <div className="fb-refs-list">
              {Object.entries(refs).map(([k, r]) => <RefBlock key={k} refKey={k} ref={r} />)}
            </div>
          </div>
        )}

        {/* No feedback fallback */}
        {!feedbackData && (
          <div className="fb-empty" style={{ padding: 32, textAlign: 'center' }}>
            Análise não disponível — backend offline?
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="fb-footer">
        <button className="btn-primary" onClick={onRestart}>↩ TENTAR NOVAMENTE</button>
        <button className="btn-ghost" onClick={onMenu}>NOVO CASO</button>
      </div>
    </div>
  )
}
