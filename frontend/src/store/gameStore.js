import { create } from 'zustand'

const MAX_HISTORY = 60

export const useGameStore = create((set) => ({
  screen:         'menu',
  gameStatus:     'waiting',
  gameResult:     null,
  selectedCase:   null,
  cases:          [],
  narrativeQueue: [],
  patientHistory: [],  // last 60 vitals snapshots for sparklines

  setScreen:       (screen)  => set({ screen }),
  setGameStatus:   (status)  => set({ gameStatus: status }),
  setGameResult:   (result)  => set({ gameResult: result, screen: 'gameover' }),
  setSelectedCase: (c)       => set({ selectedCase: c }),
  setCases:        (cases)   => set({ cases }),

  pushNarrative: (event) =>
    set(state => ({ narrativeQueue: [...state.narrativeQueue.slice(-4), event] })),

  clearNarrative: () => set({ narrativeQueue: [] }),

  pushToHistory: (vitals) =>
    set(state => ({
      patientHistory: [...state.patientHistory.slice(-(MAX_HISTORY - 1)), vitals],
    })),

  reset: () => set({
    screen: 'menu', gameStatus: 'waiting', gameResult: null,
    narrativeQueue: [], patientHistory: [],
  }),
}))
