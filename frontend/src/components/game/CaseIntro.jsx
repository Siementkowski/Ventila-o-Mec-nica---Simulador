import { useState, useEffect } from 'react'

const INTRO_DELAY = 10  // seconds before button unlocks

// ── Schematic chest X-ray SVG ─────────────────────────────────────────────────
function ChestXray({ pathology }) {
  // Base anatomy colors
  const bg      = '#050a0a'
  const bone    = '#c8c8b0'
  const lungL   = '#1a1a1a'
  const heart   = '#2a1a1a'
  const opacity = '#e0e0e0'

  // Pathology overlays
  const isSdra   = pathology === 'sdra'
  const isDpoc   = pathology === 'dpoc' || pathology === 'asma'
  const isPosOp  = pathology === 'pos_op'

  // DPOC: bigger lung fields, flatter diaphragm
  const diaphY   = isDpoc ? 155 : 140
  const lungTop  = isDpoc ?  38 :  45

  return (
    <svg viewBox="0 0 200 185" width="180" height="165" className="case-xray-svg">
      <rect width="200" height="185" fill={bg} />

      {/* Spine */}
      <rect x="96" y="10" width="8" height="165" rx="2" fill={bone} opacity="0.5" />

      {/* Ribs (simplified — 5 pairs) */}
      {[30, 50, 68, 86, 104].map((y, i) => (
        <g key={i}>
          <path d={`M100,${y} Q60,${y - 8} 28,${y + 10}`} fill="none" stroke={bone} strokeWidth="2.5" opacity="0.55" />
          <path d={`M100,${y} Q140,${y - 8} 172,${y + 10}`} fill="none" stroke={bone} strokeWidth="2.5" opacity="0.55" />
        </g>
      ))}

      {/* Left lung field */}
      <path
        d={`M100,${lungTop} Q65,${lungTop} 30,60 Q18,90 22,${diaphY} Q55,${diaphY + 5} 100,${diaphY}`}
        fill={lungL} stroke={bone} strokeWidth="1" opacity="0.7"
      />

      {/* Right lung field */}
      <path
        d={`M100,${lungTop} Q135,${lungTop} 170,60 Q182,90 178,${diaphY} Q145,${diaphY + 5} 100,${diaphY}`}
        fill={lungL} stroke={bone} strokeWidth="1" opacity="0.7"
      />

      {/* Heart silhouette */}
      <ellipse cx="86" cy="105" rx="28" ry="32" fill={heart} opacity="0.9" />

      {/* Trachea */}
      <rect x="97" y="10" width="6" height="40" rx="2" fill="none" stroke={bone} strokeWidth="1.5" opacity="0.6" />
      <line x1="97" y1="45" x2="72" y2="60" stroke={bone} strokeWidth="1.5" opacity="0.5" />
      <line x1="103" y1="45" x2="128" y2="60" stroke={bone} strokeWidth="1.5" opacity="0.5" />

      {/* Diaphragm */}
      <path d={`M22,${diaphY} Q100,${diaphY + 15} 178,${diaphY}`} fill="none" stroke={bone} strokeWidth="2" opacity="0.6" />

      {/* ── Pathology overlays ── */}

      {/* SDRA: bilateral diffuse opacities */}
      {isSdra && (<>
        <rect x="24" y="55" width="70" height="80" rx="6" fill={opacity} opacity="0.35" />
        <rect x="106" y="55" width="70" height="80" rx="6" fill={opacity} opacity="0.35" />
        <rect x="30" y="60" width="58" height="68" rx="4" fill={opacity} opacity="0.25" />
        <rect x="112" y="60" width="58" height="68" rx="4" fill={opacity} opacity="0.25" />
        <text x="100" y="178" textAnchor="middle" fontSize="9" fill="#ffdd00" fontFamily="monospace">
          SDRA — opacidades bilaterais difusas
        </text>
      </>)}

      {/* DPOC/Asma: hyperinflation marker */}
      {isDpoc && (<>
        <text x="100" y="178" textAnchor="middle" fontSize="9" fill="#aaaaff" fontFamily="monospace">
          hiperinsuflação — diafragma rebaixado
        </text>
        <line x1="18" y1={diaphY} x2="182" y2={diaphY} stroke="#aaaaff" strokeWidth="1" strokeDasharray="4 3" opacity="0.5" />
      </>)}

      {/* Pós-op: basal atelectasis right */}
      {isPosOp && (<>
        <rect x="106" y="120" width="65" height="25" rx="3" fill={opacity} opacity="0.3" />
        <text x="100" y="178" textAnchor="middle" fontSize="9" fill="#ffaa44" fontFamily="monospace">
          atelectasia basal direita
        </text>
      </>)}

      {/* TCE: normal CXR */}
      {pathology === 'tce' && (
        <text x="100" y="178" textAnchor="middle" fontSize="9" fill="#00ff88" fontFamily="monospace">
          RX de tórax sem alterações agudas
        </text>
      )}
    </svg>
  )
}

// ── Difficulty dots ───────────────────────────────────────────────────────────
function DifficultyBadge({ difficulty }) {
  const map = { basico: 1, intermediario: 2, avancado: 3 }
  const n   = map[difficulty] ?? 2
  const colors = { basico: '#00ff88', intermediario: '#ffaa00', avancado: '#ff4444' }
  const labels = { basico: 'Iniciante', intermediario: 'Intermediário', avancado: 'Avançado' }
  return (
    <div className="difficulty-badge">
      {[1, 2, 3].map(i => (
        <span key={i} className="diff-dot" style={{ background: i <= n ? colors[difficulty] : '#333' }} />
      ))}
      <span className="diff-label" style={{ color: colors[difficulty] }}>{labels[difficulty]}</span>
    </div>
  )
}

// ── Vitals row ────────────────────────────────────────────────────────────────
function InitialVitals({ vitals, pathology }) {
  if (!vitals) return null
  const pf = vitals.pao2 && (pathology === 'sdra')
    ? `P/F = ${Math.round(vitals.pao2 / 0.21)}` : null
  return (
    <div className="intro-vitals">
      <div className="intro-vitals-title">GASOMETRIA NA ADMISSÃO</div>
      <div className="intro-vitals-grid">
        <div><span className="iv-label">SpO2</span><span className="iv-val">{vitals.spo2?.toFixed(1)}%</span></div>
        <div><span className="iv-label">PaO2</span><span className="iv-val">{vitals.pao2} mmHg</span></div>
        <div><span className="iv-label">PaCO2</span><span className="iv-val">{vitals.paco2} mmHg</span></div>
        <div><span className="iv-label">pH</span><span className="iv-val">{vitals.ph?.toFixed(3)}</span></div>
        <div><span className="iv-label">HCO3</span><span className="iv-val">{vitals.hco3} mEq/L</span></div>
        <div><span className="iv-label">FC</span><span className="iv-val">{vitals.hr} bpm</span></div>
        <div><span className="iv-label">PA</span><span className="iv-val">{vitals.sbp}/{vitals.dbp}</span></div>
        {pf && <div style={{ gridColumn: '1/-1' }}><span className="iv-label">P/F</span><span className="iv-val" style={{ color: 'var(--alarm-high)' }}>{pf}</span></div>}
      </div>
    </div>
  )
}

// ── CaseIntro ────────────────────────────────────────────────────────────────
export default function CaseIntro({ caseDetail, onStart }) {
  const [countdown, setCountdown] = useState(INTRO_DELAY)

  useEffect(() => {
    if (countdown <= 0) return
    const t = setTimeout(() => setCountdown(c => c - 1), 1000)
    return () => clearTimeout(t)
  }, [countdown])

  if (!caseDetail) return null
  const { name, pathology, difficulty, narrative_intro, clinical_context, patient, initial_vitals } = caseDetail

  return (
    <div className="case-intro">
      <div className="intro-header">
        <div>
          <div className="intro-hospital">HOSPITAL UNIVERSITÁRIO — UTI ADULTO</div>
          <div className="intro-case-name">{name}</div>
        </div>
        <DifficultyBadge difficulty={difficulty} />
      </div>

      <div className="intro-body">
        {/* Left: prontuário */}
        <div className="intro-chart">

          {/* Patient identity */}
          <div className="intro-section">
            <div className="intro-section-title">IDENTIFICAÇÃO DO PACIENTE</div>
            <div className="intro-patient-row">
              <span>{patient?.sex === 'M' ? 'Masculino' : 'Feminino'}</span>
              <span>{patient?.age} anos</span>
              <span>{patient?.weight_kg} kg</span>
              <span>{patient?.height_cm} cm</span>
              <span>PIB: {patient?.ibw_kg?.toFixed(1)} kg</span>
            </div>
          </div>

          {/* History */}
          <div className="intro-section">
            <div className="intro-section-title">HISTÓRIA CLÍNICA</div>
            <div className="intro-text">{narrative_intro}</div>
          </div>

          {/* Clinical context */}
          {clinical_context && (
            <div className="intro-section">
              <div className="intro-section-title">CONTEXTO CLÍNICO</div>
              <div className="intro-text" style={{ color: 'var(--text-label)' }}>{clinical_context}</div>
            </div>
          )}

          <InitialVitals vitals={initial_vitals} pathology={pathology} />
        </div>

        {/* Right: X-ray + start button */}
        <div className="intro-sidebar">
          <div className="intro-xray-label">RX TÓRAX</div>
          <ChestXray pathology={pathology} />

          <div style={{ flex: 1 }} />

          {countdown > 0 ? (
            <div className="intro-countdown">
              Leia o prontuário<br />
              <span className="countdown-num">{countdown}s</span>
            </div>
          ) : (
            <button className="btn-primary intro-start-btn" onClick={onStart}>
              ▶ INICIAR ATENDIMENTO
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
