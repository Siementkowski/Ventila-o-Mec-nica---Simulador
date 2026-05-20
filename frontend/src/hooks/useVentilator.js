import { useCallback } from 'react'
import { useVentilatorStore } from '../store/ventilatorStore'

// Which params are active per mode
const MODE_ACTIVE_PARAMS = {
  VCV:  ['tidalVolume', 'respiratoryRate', 'peep', 'fio2', 'ieRatio'],
  PCV:  ['pinsp', 'respiratoryRate', 'peep', 'fio2', 'ieRatio'],
  PSV:  ['psupport', 'peep', 'fio2'],
  SIMV: ['tidalVolume', 'respiratoryRate', 'psupport', 'peep', 'fio2', 'ieRatio'],
}

export function useVentilator(sendVentilatorUpdate) {
  const { currentMode, params, setMode, updateParam } = useVentilatorStore()

  const activeParams = MODE_ACTIVE_PARAMS[currentMode] || []

  const isParamActive = useCallback(
    (key) => activeParams.includes(key),
    [activeParams]
  )

  const changeMode = useCallback(
    (mode) => {
      setMode(mode)
      sendVentilatorUpdate?.(params, mode)
    },
    [params, setMode, sendVentilatorUpdate]
  )

  const changeParam = useCallback(
    (key, value) => {
      updateParam(key, value)
      const updated = { ...params, [key]: value }
      sendVentilatorUpdate?.(updated, currentMode)
    },
    [params, currentMode, updateParam, sendVentilatorUpdate]
  )

  // Format ie_ratio (I/(I+E)) → display string "1:X"
  const formatIERatio = (ratio) => {
    // ratio = I/(I+E), E = 1-I  → E/I = (1-ratio)/ratio
    const expPart = (1 - ratio) / ratio
    return `1:${expPart.toFixed(1)}`
  }

  return { activeParams, isParamActive, changeMode, changeParam, formatIERatio }
}
