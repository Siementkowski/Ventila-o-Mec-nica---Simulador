import { useVentilatorStore } from '../../store/ventilatorStore'

// ── ABG interpretation ────────────────────────────────────────────────────────
function interpretABG(pH, paco2, hco3) {
  const acid = pH < 7.35, alk = pH > 7.45
  const hiCO2 = paco2 > 45, loCO2 = paco2 < 35
  const loHCO3 = hco3 < 22, hiHCO3 = hco3 > 26

  // All normal
  if (!acid && !alk && !hiCO2 && !loCO2 && !loHCO3 && !hiHCO3) return 'Normal'

  if (acid) {
    if (hiCO2) {
      const expectedHCO3 = 24 + ((paco2 - 40) / 10)  // acute: +1/10mmHg
      return hiHCO3
        ? 'Acidose respiratória parcialmente compensada'
        : 'Acidose respiratória não compensada'
    }
    if (loHCO3) {
      // Winter's: expected PaCO2 = 1.5×HCO3 + 8
      const expCO2 = 1.5 * hco3 + 8
      if (Math.abs(paco2 - expCO2) <= 2) return 'Acidose metabólica compensada'
      if (paco2 < expCO2 + 4)            return 'Acidose metabólica parcialmente compensada'
      return 'Acidose metabólica não compensada'
    }
    return 'Acidose mista'
  }

  if (alk) {
    if (loCO2) {
      const expectedHCO3 = 24 - ((40 - paco2) / 10) * 2  // acute: -2/10mmHg
      return loHCO3
        ? 'Alcalose respiratória parcialmente compensada'
        : 'Alcalose respiratória não compensada'
    }
    if (hiHCO3) {
      // Expected CO2: 0.7×HCO3 + 21
      const expCO2 = 0.7 * hco3 + 21
      return paco2 >= expCO2 - 2
        ? 'Alcalose metabólica compensada'
        : 'Alcalose metabólica parcialmente compensada'
    }
    return 'Alcalose mista'
  }

  // pH normal but values abnormal — compensated state
  if (hiCO2 && hiHCO3) return 'Acidose respiratória compensada'
  if (loCO2 && loHCO3) return 'Alcalose respiratória compensada'
  if (hiCO2)           return 'Acidose respiratória — em compensação'
  if (loCO2)           return 'Alcalose respiratória — em compensação'
  return '—'
}

function interpColor(text) {
  if (!text || text === 'Normal' || text === '—') return 'var(--text-white)'
  if (text.startsWith('Acid')) return 'var(--alarm-high)'
  if (text.startsWith('Alc'))  return '#88aaff'
  return 'var(--text-white)'
}

// ── Single ABG row ────────────────────────────────────────────────────────────
function GasRow({ label, value, unit, low, high, critLow, critHigh, decimals = 1 }) {
  const num   = typeof value === 'number' ? value : null
  let color   = 'var(--text-white)'
  let pulse   = false

  if (num !== null) {
    if ((critLow  !== undefined && num < critLow) ||
        (critHigh !== undefined && num > critHigh)) {
      color = 'var(--alarm-critical)'; pulse = true
    } else if ((low  !== undefined && num < low) ||
               (high !== undefined && num > high)) {
      color = 'var(--alarm-high)'
    }
  }

  return (
    <div className="gas-row">
      <span className="gas-label">{label}</span>
      <span className={`gas-value ${pulse ? 'pulse-critical' : ''}`} style={{ color }}>
        {num !== null ? num.toFixed(decimals) : '—'}
      </span>
      <span className="gas-unit">{unit}</span>
      <span className="gas-range">
        {low !== undefined && high !== undefined ? `${low}–${high}` : ''}
      </span>
    </div>
  )
}

// ── GasometryPanel ────────────────────────────────────────────────────────────
export default function GasometryPanel() {
  const { vitals, params } = useVentilatorStore()

  const pH    = typeof vitals.ph    === 'number' ? vitals.ph    : null
  const pao2  = typeof vitals.pao2  === 'number' ? vitals.pao2  : null
  const paco2 = typeof vitals.paco2 === 'number' ? vitals.paco2 : null
  const hco3  = typeof vitals.hco3  === 'number' ? vitals.hco3  : null

  // Simplified BE (Siggaard-Andersen approximation)
  const be = (pH !== null && hco3 !== null)
    ? +((hco3 - 24.4 + 14.6 * (pH - 7.4)).toFixed(1))
    : null

  // P/F ratio
  const pf = (pao2 !== null && params.fio2 > 0)
    ? Math.round(pao2 / (params.fio2 / 100))
    : null

  const interpretation = (pH && paco2 && hco3) ? interpretABG(pH, paco2, hco3) : '—'

  const pfLabel = pf == null ? null
    : pf < 100  ? 'SDRA grave'
    : pf < 200  ? 'SDRA moderada'
    : pf < 300  ? 'SDRA leve'
    : null

  return (
    <div className="gasometry-panel">
      <div className="gas-header">GASOMETRIA ARTERIAL</div>

      <div className="gas-values">
        <GasRow label="pH"    value={pH}            unit=""      low={7.35} high={7.45} critLow={7.20} critHigh={7.60} decimals={2} />
        <GasRow label="PaO₂"  value={pao2}           unit="mmHg"  low={80}   high={100}  critLow={55}                  decimals={0} />
        <GasRow label="PaCO₂" value={paco2}          unit="mmHg"  low={35}   high={45}   critLow={20}   critHigh={70}  decimals={0} />
        <GasRow label="HCO₃"  value={hco3}           unit="mEq/L" low={22}   high={26}                                decimals={1} />
        <GasRow label="BE"     value={be}             unit="mEq/L" low={-2}   high={2}    critLow={-8}   critHigh={8}  decimals={1} />
        <GasRow label="SpO₂"  value={vitals.spo2}    unit="%"     low={94}   high={100}  critLow={90}                 decimals={0} />
      </div>

      {pf !== null && (
        <div className="gas-pf-row">
          <span className="gas-label">P/F</span>
          <span className="gas-value" style={{
            color: pf < 100 ? 'var(--alarm-critical)' : pf < 200 ? 'var(--alarm-high)' : 'var(--text-value)',
          }}>
            {pf}
          </span>
          {pfLabel && <span className="gas-pf-tag">{pfLabel}</span>}
        </div>
      )}

      <div className="gas-divider" />

      <div className="gas-interpretation">
        <div className="gas-section-title">INTERPRETAÇÃO</div>
        <div className="gas-interp-text" style={{ color: interpColor(interpretation) }}>
          {interpretation}
        </div>
      </div>

    </div>
  )
}
