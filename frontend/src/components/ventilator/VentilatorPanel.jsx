import ModeSelector    from './ModeSelector'
import ParameterKnob   from './ParameterKnob'
import WaveformDisplay from './WaveformDisplay'
import AlarmPanel      from './AlarmPanel'
import { useVentilatorStore } from '../../store/ventilatorStore'
import { useVentilator }      from '../../hooks/useVentilator'

// I:E knob: stored as ie_ratio fraction, displayed as "1:X"
const IE_STEPS = [0.5, 0.4, 0.333, 0.286, 0.25, 0.222, 0.2]  // 1:1 to 1:4
function snapIE(raw) {
  return IE_STEPS.reduce((a, b) => Math.abs(b - raw) < Math.abs(a - raw) ? b : a)
}

export default function VentilatorPanel({ sendVentilatorUpdate }) {
  const { currentMode, params, readings, alarms } = useVentilatorStore()
  const { isParamActive, changeMode, changeParam, formatIERatio } =
    useVentilator(sendVentilatorUpdate)

  return (
    <div className="ventilator-panel">
      {/* ── Header ─────────────────────────────────────────────────── */}
      <div className="vent-header">
        <div>
          <div className="vent-logo">MINDRAY</div>
          <div className="vent-subtitle">SV — VENTILATOR SIMULATOR</div>
        </div>

        <ModeSelector
          currentMode={currentMode}
          onModeChange={changeMode}
        />

        <div style={{ minWidth: 200 }}>
          <AlarmPanel alarms={alarms} />
        </div>
      </div>

      {/* ── Body ───────────────────────────────────────────────────── */}
      <div className="vent-body">
        {/* Waveforms */}
        <WaveformDisplay readings={readings} mode={currentMode} params={params} />

        {/* Controls column */}
        <div className="vent-controls">

          {/* Set parameters */}
          <div className="controls-section">
            <div className="controls-section-title">Parâmetros Ajustados</div>
            <div className="knobs-grid">
              <ParameterKnob
                label="Vol. Corrente"
                unit="ml"
                value={params.tidalVolume}
                min={200} max={900} step={10}
                disabled={!isParamActive('tidalVolume')}
                onChange={v => changeParam('tidalVolume', v)}
              />
              <ParameterKnob
                label="Freq. Resp."
                unit="rpm"
                value={params.respiratoryRate}
                min={4} max={40} step={1}
                disabled={!isParamActive('respiratoryRate')}
                onChange={v => changeParam('respiratoryRate', v)}
              />
              <ParameterKnob
                label="PEEP"
                unit="cmH₂O"
                value={params.peep}
                min={0} max={24} step={1}
                warnAbove={18}
                disabled={!isParamActive('peep')}
                onChange={v => changeParam('peep', v)}
              />
              <ParameterKnob
                label="FiO₂"
                unit="%"
                value={params.fio2}
                min={21} max={100} step={1}
                warnAbove={80}
                disabled={!isParamActive('fio2')}
                onChange={v => changeParam('fio2', v)}
              />
              <ParameterKnob
                label="P. Insp"
                unit="cmH₂O"
                value={params.pinsp}
                min={5} max={40} step={1}
                disabled={!isParamActive('pinsp')}
                onChange={v => changeParam('pinsp', v)}
              />
              <ParameterKnob
                label="P. Suporte"
                unit="cmH₂O"
                value={params.psupport}
                min={0} max={30} step={1}
                disabled={!isParamActive('psupport')}
                onChange={v => changeParam('psupport', v)}
              />
            </div>

            {/* I:E ratio — special row */}
            <div style={{ marginTop: 10, display: 'flex', justifyContent: 'center' }}>
              <ParameterKnob
                label="Relação I:E"
                unit=""
                value={params.ieRatio}
                min={0.2} max={0.5} step={0.001}
                disabled={!isParamActive('ieRatio')}
                formatDisplay={formatIERatio}
                onChange={v => changeParam('ieRatio', snapIE(v))}
              />
            </div>
          </div>

          {/* Measured readings */}
          <div className="controls-section" style={{ flex: 1 }}>
            <div className="controls-section-title">Valores Medidos</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4 }}>
              <ReadingCell label="P. Pico"   value={readings.ppeak}           unit="cmH₂O" warn={readings.ppeak > 45} />
              <ReadingCell label="P. Platô"  value={readings.pplat}           unit="cmH₂O" warn={readings.pplat > 30} />
              <ReadingCell label="Driving P" value={readings.drivingPressure} unit="cmH₂O" warn={readings.drivingPressure > 15} />
              <ReadingCell label="Auto-PEEP" value={readings.autoPeep}        unit="cmH₂O" warn={readings.autoPeep > 5} />
              <ReadingCell label="VM"        value={readings.mvExhaled}       unit="L/min" />
              <ReadingCell label="Compliânc" value={readings.compliance}      unit="ml/cmH₂O" />
            </div>
          </div>

        </div>
      </div>

      {/* ── Readings bar (bottom) ───────────────────────────────────── */}
      <VitalsBar />
    </div>
  )
}

function VitalsBar() {
  const { vitals } = useVentilatorStore()
  const spo2warn = typeof vitals.spo2 === 'number' && vitals.spo2 < 94
  const paco2warn = typeof vitals.paco2 === 'number' && (vitals.paco2 > 60 || vitals.paco2 < 25)
  const phwarn = typeof vitals.ph === 'number' && (vitals.ph < 7.30 || vitals.ph > 7.55)

  return (
    <div className="readings-bar">
      <ReadingCell label="SpO₂"   value={vitals.spo2}           unit="%"     warn={spo2warn} />
      <ReadingCell label="PaO₂"   value={vitals.pao2}           unit="mmHg" />
      <ReadingCell label="PaCO₂"  value={vitals.paco2}          unit="mmHg"  warn={paco2warn} />
      <ReadingCell label="pH"     value={vitals.ph}             unit=""      warn={phwarn} />
      <ReadingCell label="FC"     value={vitals.heartRate}      unit="bpm" />
      <ReadingCell label="PAS"    value={vitals.bpSystolic}     unit="mmHg" />
      <ReadingCell label="HCO₃"   value={vitals.hco3}           unit="mEq/L" />
      <ReadingCell label="FR"     value={vitals.respiratoryRate} unit="rpm" />
    </div>
  )
}

function ReadingCell({ label, value, unit, warn = false }) {
  return (
    <div className="reading-cell">
      <span className="reading-label">{label}</span>
      <span className="reading-value" style={{ color: warn ? 'var(--alarm-high)' : undefined }}>
        {typeof value === 'number' ? value : (value ?? '--')}
      </span>
      <span className="reading-unit">{unit}</span>
    </div>
  )
}
