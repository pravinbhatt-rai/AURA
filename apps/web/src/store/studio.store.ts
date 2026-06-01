"use client"

import { create } from "zustand"
import { persist, createJSONStorage } from "zustand/middleware"
import type {
  Workflow, CanvasState, StudioNode, StudioEdge,
  SimulationResult, WorkflowExecution,
} from "@/types/studio"
import type { Viewport } from "@xyflow/react"

interface StudioStore {
  // Active workflow
  activeWorkflowId: string | null
  activeWorkflow: Workflow | null

  // Canvas state
  canvasState: CanvasState
  isDirty: boolean
  lastSavedAt: Date | null

  // Selection
  selectedNodeId: string | null
  selectedEdgeId: string | null

  // Panels
  libraryOpen: boolean
  propertiesPanelOpen: boolean
  simulationPanelOpen: boolean
  executionViewerOpen: boolean
  copilotPanelOpen: boolean

  // Simulation
  simulationResult: SimulationResult | null
  isSimulating: boolean

  // Execution
  activeExecution: WorkflowExecution | null
  isExecuting: boolean

  // History (local undo/redo)
  history: CanvasState[]
  historyIndex: number

  // Actions
  setActiveWorkflow: (wf: Workflow | null) => void
  setCanvasState: (state: CanvasState) => void
  setNodes: (nodes: StudioNode[]) => void
  setEdges: (edges: StudioEdge[]) => void
  setViewport: (viewport: Viewport) => void
  markDirty: () => void
  markSaved: () => void
  setSelectedNode: (id: string | null) => void
  setSelectedEdge: (id: string | null) => void
  toggleLibrary: () => void
  toggleProperties: () => void
  toggleSimulation: () => void
  toggleExecution: () => void
  toggleCopilot: () => void
  setSimulationResult: (result: SimulationResult | null) => void
  setIsSimulating: (v: boolean) => void
  setActiveExecution: (ex: WorkflowExecution | null) => void
  setIsExecuting: (v: boolean) => void
  pushHistory: (state: CanvasState) => void
  undo: () => void
  redo: () => void
  resetCanvas: () => void
}

const EMPTY_CANVAS: CanvasState = {
  nodes: [],
  edges: [],
  viewport: { x: 0, y: 0, zoom: 1 },
}

export const useStudioStore = create<StudioStore>()(
  persist(
    (set, get) => ({
      activeWorkflowId: null,
      activeWorkflow: null,
      canvasState: EMPTY_CANVAS,
      isDirty: false,
      lastSavedAt: null,
      selectedNodeId: null,
      selectedEdgeId: null,
      libraryOpen: true,
      propertiesPanelOpen: true,
      simulationPanelOpen: false,
      executionViewerOpen: false,
      copilotPanelOpen: false,
      simulationResult: null,
      isSimulating: false,
      activeExecution: null,
      isExecuting: false,
      history: [],
      historyIndex: -1,

      setActiveWorkflow: (wf) => set({
        activeWorkflow: wf,
        activeWorkflowId: wf?.id ?? null,
        canvasState: wf?.canvasState ?? EMPTY_CANVAS,
        isDirty: false,
        selectedNodeId: null,
        selectedEdgeId: null,
      }),

      setCanvasState: (state) => set({ canvasState: state, isDirty: true }),

      setNodes: (nodes) => set((s) => ({
        canvasState: { ...s.canvasState, nodes },
        isDirty: true,
      })),

      setEdges: (edges) => set((s) => ({
        canvasState: { ...s.canvasState, edges },
        isDirty: true,
      })),

      setViewport: (viewport) => set((s) => ({
        canvasState: { ...s.canvasState, viewport },
      })),

      markDirty: () => set({ isDirty: true }),
      markSaved: () => set({ isDirty: false, lastSavedAt: new Date() }),

      setSelectedNode: (id) => set({ selectedNodeId: id, selectedEdgeId: null }),
      setSelectedEdge: (id) => set({ selectedEdgeId: id, selectedNodeId: null }),

      toggleLibrary: () => set((s) => ({ libraryOpen: !s.libraryOpen })),
      toggleProperties: () => set((s) => ({ propertiesPanelOpen: !s.propertiesPanelOpen })),
      toggleSimulation: () => set((s) => ({ simulationPanelOpen: !s.simulationPanelOpen })),
      toggleExecution: () => set((s) => ({ executionViewerOpen: !s.executionViewerOpen })),
      toggleCopilot: () => set((s) => ({ copilotPanelOpen: !s.copilotPanelOpen })),

      setSimulationResult: (result) => set({ simulationResult: result }),
      setIsSimulating: (v) => set({ isSimulating: v }),
      setActiveExecution: (ex) => set({ activeExecution: ex }),
      setIsExecuting: (v) => set({ isExecuting: v }),

      pushHistory: (state) => {
        const { history, historyIndex } = get()
        const newHistory = history.slice(0, historyIndex + 1)
        newHistory.push(state)
        set({ history: newHistory.slice(-50), historyIndex: newHistory.length - 1 })
      },

      undo: () => {
        const { history, historyIndex } = get()
        if (historyIndex <= 0) return
        const newIndex = historyIndex - 1
        set({ canvasState: history[newIndex]!, historyIndex: newIndex, isDirty: true })
      },

      redo: () => {
        const { history, historyIndex } = get()
        if (historyIndex >= history.length - 1) return
        const newIndex = historyIndex + 1
        set({ canvasState: history[newIndex]!, historyIndex: newIndex, isDirty: true })
      },

      resetCanvas: () => set({
        canvasState: EMPTY_CANVAS,
        isDirty: false,
        selectedNodeId: null,
        selectedEdgeId: null,
        history: [],
        historyIndex: -1,
      }),
    }),
    {
      name: "aura-studio-storage",
      storage: createJSONStorage(() => {
        if (typeof window === "undefined") {
          return { getItem: () => null, setItem: () => undefined, removeItem: () => undefined }
        }
        return localStorage
      }),
      partialize: (s) => ({
        activeWorkflowId: s.activeWorkflowId,
        libraryOpen: s.libraryOpen,
        propertiesPanelOpen: s.propertiesPanelOpen,
      }),
    }
  )
)
