import { useEffect, useState, useRef } from 'react'
import VentilatorPanel  from './components/ventilator/VentilatorPanel'
import PatientMonitor   from './components/monitor/PatientMonitor'
import GasometryPanel   from './components/monitor/GasometryPanel'
import CaseIntro        from './components/game/CaseIntro'
import ClinicalNotes    from './components/game/ClinicalNotes'
import FeedbackScreen   from './components/game/FeedbackScreen'
import GameOverScreen   from './components/game/GameOverScreen'
import { useWebSocket }       from './hooks/useWebSocket'
import { useVentilatorStore } from './store/ventilatorStore'
import { useGameStore }        from './store/gameStore'

const API = ''  // relative — proxied by Vite in dev and nginx in Docker

// ── Menu ──────────────────────────────────────────────────────────────────────
function MenuScreen({ onStart }) {
  const [cases, setCases]           = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [loading, setLoading]       = useState(false)
  const [error, setError]           = useState('')

  useEffect(() => {
    fetch(`${API}/cases`)
      .then(r => r.json())
      .then(data => { setCases(data); if (data[0]) setSelectedId(data[0].id) })
      .catch(() => setError('Backend offline — inicie o servidor FastAPI'))
  }, [])

  const selected = cases.find(c => c.id === selectedId)

  return (
    <div className="menu-screen">
      <h1>VENTILATOR SIM</h1>
      <p style={{ color: 'var(--text-label)', fontSize: '0.8rem', letterSpacing: 1 }}>
        SIMULADOR DE VENTILAÇÃO MECÂNICA
      </p>

      <div className="menu-card">
        {error ? (
          <p style={{ color: 'var(--alarm-critical)', fontSize: '0.85rem' }}>{error}</p>
        ) : (<>
          <div>
            <label>SELECIONE O CASO CLÍNICO</label>
            <select value={selectedId} onChange={e => setSelectedId(e.target.value)} style={{ marginTop: 6 }}>
              {cases.map(c => (
                <option key={c.id} value={c.id}>
                  [{c.difficulty.toUpperCase()}] {c.name}
                </option>
              ))}
            </select>
          </div>

          {selected && (
            <div style={{
              background: 'var(--bg-main)', borderRadius: 4, padding: '10px 12px',
              border: '1px solid var(--border-dim)', fontSize: '0.78rem',
              color: 'var(--text-label)', lineHeight: 1.5, maxHeight: 90, overflow: 'auto',
            }}>
              {selected.narrative_intro}
            </div>
          )}

          <button className="btn-primary" onClick={() => { setLoading(true); onStart(selectedId) }}
            disabled={loading || !selectedId}>
            {loading ? 'CARREGANDO...' : '▶  INICIAR CASO'}
          </button>
        </>)}
      </div>
    </div>
  )
}

// ── Playing session ───────────────────────────────────────────────────────────
function ActiveSession({ caseId, sessionId, onGameOver }) {
  const { sendVentilatorUpdate } = useWebSocket(sessionId, caseId)
  const { gameResult } = useGameStore()

  useEffect(() => {
    if (gameResult) onGameOver(gameResult)
  }, [gameResult]) // eslint-disable-line

  return (<>
    <PatientMonitor />
    <div className="sim-body">
      <VentilatorPanel sendVentilatorUpdate={sendVentilatorUpdate} />
      <div className="right-panel">
        <GasometryPanel />
        <ClinicalNotes />
      </div>
    </div>
  </>)
}

// ── Root ──────────────────────────────────────────────────────────────────────
export default function App() {
  const [screen,        setScreen]        = useState('menu')
  const [caseIntroData, setCaseIntroData] = useState(null)   // { id, detail }
  const [activeCaseId,  setActiveCaseId]  = useState(null)
  const [gameOverInfo,  setGameOverInfo]  = useState(null)
  const [feedbackData,  setFeedbackData]  = useState(null)
  const sessionIdRef                      = useRef(`s-${Date.now()}`)

  const { resetToDefaults } = useVentilatorStore()
  const { reset: resetGame } = useGameStore()

  const handleSelectCase = async (caseId) => {
    try {
      const res    = await fetch(`${API}/cases/${caseId}`)
      const detail = await res.json()
      setCaseIntroData({ id: caseId, detail })
      setScreen('intro')
    } catch {
      // Backend offline — skip intro, go straight to playing
      _startPlaying(caseId)
    }
  }

  const _startPlaying = (caseId) => {
    resetToDefaults(); resetGame()
    sessionIdRef.current = `s-${Date.now()}`
    setGameOverInfo(null); setFeedbackData(null)
    setActiveCaseId(caseId)
    setScreen('playing')
  }

  const handleBeginCase = () => {
    _startPlaying(caseIntroData.id)
    setCaseIntroData(null)
  }

  const handleGameOver = (result) => {
    setGameOverInfo(result)
    if (result?.result === 'victory') {
      handleViewFeedbackWith(result)
    } else {
      setScreen('gameover')
    }
  }

  const handleViewFeedbackWith = async (overrideResult) => {
    const info = overrideResult ?? gameOverInfo
    setGameOverInfo(info)
    setScreen('feedback')
    try {
      const res  = await fetch(`${API}/sessions/${sessionIdRef.current}/feedback`)
      const data = await res.json()
      setFeedbackData(data)
    } catch {
      setFeedbackData(null)
    }
  }

  const handleViewFeedback = () => handleViewFeedbackWith(null)

  const handleRestart = () => {
    const caseId = activeCaseId
    resetToDefaults(); resetGame()
    sessionIdRef.current = `s-${Date.now()}`
    setGameOverInfo(null); setFeedbackData(null)
    setActiveCaseId(caseId)
    setScreen('playing')
  }

  const handleMenu = () => {
    resetToDefaults(); resetGame()
    setActiveCaseId(null); setCaseIntroData(null)
    setGameOverInfo(null); setFeedbackData(null)
    setScreen('menu')
  }

  if (screen === 'intro' && caseIntroData) return (
    <div className="app">
      <CaseIntro caseDetail={caseIntroData.detail} onStart={handleBeginCase} />
    </div>
  )

  if (screen === 'playing' && activeCaseId) return (
    <div className="app">
      <ActiveSession caseId={activeCaseId} sessionId={sessionIdRef.current} onGameOver={handleGameOver} />
    </div>
  )

  if (screen === 'gameover' && gameOverInfo) return (
    <div className="app">
      <GameOverScreen
        result={gameOverInfo}
        caseId={activeCaseId}
        onViewFeedback={handleViewFeedback}
        onRestart={handleRestart}
        onMenu={handleMenu}
      />
    </div>
  )

  if (screen === 'feedback') return (
    <div className="app">
      <FeedbackScreen
        feedbackData={feedbackData}
        gameOverInfo={gameOverInfo}
        caseId={activeCaseId}
        onRestart={handleRestart}
        onMenu={handleMenu}
      />
    </div>
  )

  return (
    <div className="app">
      <MenuScreen onStart={handleSelectCase} />
    </div>
  )
}
