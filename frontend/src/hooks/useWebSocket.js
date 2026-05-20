import { useEffect, useRef, useCallback } from 'react'
import { useVentilatorStore } from '../store/ventilatorStore'
import { useGameStore } from '../store/gameStore'

const WS_BASE = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`
const RECONNECT_DELAY = 3000

export function useWebSocket(sessionId, caseId) {
  const ws = useRef(null)
  const reconnectTimer = useRef(null)
  const pendingUpdate = useRef(null)
  const debounceTimer = useRef(null)
  const mountedRef = useRef(true)

  const { setConnected, updateReadings, updateVitals, setAlarms, setLastTick, currentMode } =
    useVentilatorStore()
  const { setGameStatus, setGameResult, pushNarrative, pushToHistory } = useGameStore()

  // ── Send helper ───────────────────────────────────────────────────────
  const send = useCallback((payload) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(payload))
    }
  }, [])

  // ── Connect ───────────────────────────────────────────────────────────
  const connect = useCallback(() => {
    if (!sessionId || !mountedRef.current) return
    if (ws.current) {
      ws.current.onclose = null
      ws.current.close()
    }

    const socket = new WebSocket(`${WS_BASE}/${sessionId}`)
    ws.current = socket

    socket.onopen = () => {
      if (!mountedRef.current) return
      setConnected(true, sessionId)
      // Start the clinical case
      socket.send(JSON.stringify({ type: 'start_case', case_id: caseId }))
    }

    socket.onmessage = (event) => {
      if (!mountedRef.current) return
      let msg
      try { msg = JSON.parse(event.data) } catch { return }

      switch (msg.type) {
        case 'case_started':
          setGameStatus('ongoing')
          break

        case 'patient_state': {
          setLastTick(msg.timestamp)
          setGameStatus(msg.game_status)
          const vitalsSnap = {
            spo2:            msg.vitals.spo2,
            pao2:            msg.vitals.pao2,
            paco2:           msg.vitals.paco2,
            ph:              msg.vitals.ph,
            hco3:            msg.vitals.hco3,
            heartRate:       msg.vitals.heart_rate,
            bpSystolic:      msg.vitals.bp_systolic,
            bpDiastolic:     msg.vitals.bp_diastolic,
            respiratoryRate: msg.vitals.respiratory_rate,
            temperature:     msg.vitals.temperature,
          }
          updateVitals(vitalsSnap)
          pushToHistory(vitalsSnap)
          updateReadings({
            ppeak:           msg.ventilator_readings.ppeak,
            pplat:           msg.ventilator_readings.pplat,
            drivingPressure: msg.ventilator_readings.driving_pressure,
            autoPeep:        msg.ventilator_readings.auto_peep,
            mvExhaled:       msg.ventilator_readings.minute_ventilation,
            compliance:      msg.ventilator_readings.compliance,
          })
          setAlarms(msg.alarms || [])
          break
        }

        case 'narrative_event':
          pushNarrative({ message: msg.message, severity: msg.severity, tick: msg.tick, ts: Date.now() })
          break

        case 'game_over':
          setGameResult({ result: msg.result, reason: msg.reason, message: msg.message })
          break

        case 'error':
          console.warn('[WS] server error:', msg.message)
          break

        default:
          break
      }
    }

    socket.onclose = () => {
      if (!mountedRef.current) return
      setConnected(false)
      reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY)
    }

    socket.onerror = () => {
      socket.close()
    }
  }, [sessionId, caseId]) // eslint-disable-line

  // ── Lifecycle ─────────────────────────────────────────────────────────
  useEffect(() => {
    mountedRef.current = true
    connect()
    return () => {
      mountedRef.current = false
      clearTimeout(reconnectTimer.current)
      clearTimeout(debounceTimer.current)
      if (ws.current) {
        ws.current.onclose = null
        ws.current.close()
      }
    }
  }, [connect])

  // ── Send ventilator update (debounced 300ms) ──────────────────────────
  const sendVentilatorUpdate = useCallback((params, mode) => {
    pendingUpdate.current = { params, mode }
    clearTimeout(debounceTimer.current)
    debounceTimer.current = setTimeout(() => {
      if (!pendingUpdate.current) return
      const { params: p, mode: m } = pendingUpdate.current
      send({
        type: 'update_ventilator',
        params: {
          mode:             m,
          tidal_volume:     p.tidalVolume,
          respiratory_rate: p.respiratoryRate,
          peep:             p.peep,
          fio2:             p.fio2 / 100,
          ie_ratio:         p.ieRatio,
          pinsp:            p.pinsp,
          psupport:         p.psupport,
        },
      })
      pendingUpdate.current = null
    }, 300)
  }, [send])

  return { send, sendVentilatorUpdate }
}
