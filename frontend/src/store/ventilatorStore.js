import { create } from 'zustand'

const DEFAULT_PARAMS = {
  tidalVolume:     500,
  respiratoryRate: 14,
  peep:            5,
  fio2:            40,   // stored as % (21-100)
  pinsp:           15,
  psupport:        8,
  ieRatio:         0.333,
}

const DEFAULT_READINGS = {
  ppeak:           0,
  pplat:           0,
  drivingPressure: 0,
  autoPeep:        0,
  mvExhaled:       0,
  compliance:      0,
}

const DEFAULT_VITALS = {
  spo2:            '--',
  pao2:            '--',
  paco2:           '--',
  ph:              '--',
  hco3:            '--',
  heartRate:       '--',
  bpSystolic:      '--',
  bpDiastolic:     '--',
  respiratoryRate: '--',
  temperature:     '--',
}

export const useVentilatorStore = create((set, get) => ({
  // Connection
  isConnected: false,
  sessionId:   null,

  // Mode
  currentMode: 'VCV',

  // Settable parameters
  params: { ...DEFAULT_PARAMS },

  // Measured readings from ventilator
  readings: { ...DEFAULT_READINGS },

  // Patient vitals from WebSocket
  vitals: { ...DEFAULT_VITALS },

  // Active alarms [{ level, code, message }]
  alarms: [],

  // Timestamp of last tick
  lastTick: 0,

  // ── Actions ──────────────────────────────────────────────────────────

  setConnected: (connected, sessionId = null) =>
    set({ isConnected: connected, sessionId }),

  setMode: (mode) =>
    set({ currentMode: mode }),

  updateParam: (key, value) =>
    set(state => ({ params: { ...state.params, [key]: value } })),

  updateReadings: (readings) =>
    set({ readings }),

  updateVitals: (vitals) =>
    set({ vitals }),

  setAlarms: (alarms) =>
    set({ alarms }),

  setLastTick: (tick) =>
    set({ lastTick: tick }),

  resetToDefaults: () =>
    set({
      params:   { ...DEFAULT_PARAMS },
      readings: { ...DEFAULT_READINGS },
      vitals:   { ...DEFAULT_VITALS },
      alarms:   [],
      lastTick: 0,
    }),
}))
