'use client'

import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import type { GraphMode, LayoutType, OverlayType, NodeKind, RiskLevel } from '@/types/graph'

interface GraphFilters {
  kinds: NodeKind[]
  riskLevels: RiskLevel[]
  showDeadCode: boolean
  showCircularDeps: boolean
}

interface GraphViewport {
  x: number
  y: number
  zoom: number
}

interface GraphStore {
  selectedNodeId: string | null
  hoveredNodeId: string | null
  mode: GraphMode
  layout: LayoutType
  overlay: OverlayType
  searchQuery: string
  searchResults: string[]
  expandedNodes: Set<string>
  activeRepositoryId: string | null
  viewport: GraphViewport
  filters: GraphFilters

  setSelectedNode: (id: string | null) => void
  setHoveredNode: (id: string | null) => void
  setMode: (mode: GraphMode) => void
  setLayout: (layout: LayoutType) => void
  setOverlay: (overlay: OverlayType) => void
  setSearch: (query: string, results?: string[]) => void
  toggleNodeExpand: (id: string) => void
  setRepositoryId: (id: string | null) => void
  setViewport: (viewport: GraphViewport) => void
  setFilters: (filters: Partial<GraphFilters>) => void
  clearFilters: () => void
}

const defaultFilters: GraphFilters = {
  kinds: [],
  riskLevels: [],
  showDeadCode: true,
  showCircularDeps: true,
}

export const useGraphStore = create<GraphStore>()(
  persist(
    (set) => ({
      selectedNodeId: null,
      hoveredNodeId: null,
      mode: 'repository',
      layout: 'hierarchical',
      overlay: 'none',
      searchQuery: '',
      searchResults: [],
      expandedNodes: new Set<string>(),
      activeRepositoryId: null,
      viewport: { x: 0, y: 0, zoom: 1 },
      filters: defaultFilters,

      setSelectedNode: (id) => set({ selectedNodeId: id }),
      setHoveredNode: (id) => set({ hoveredNodeId: id }),
      setMode: (mode) => set({ mode }),
      setLayout: (layout) => set({ layout }),
      setOverlay: (overlay) => set({ overlay }),
      setSearch: (query, results = []) =>
        set({ searchQuery: query, searchResults: results }),
      toggleNodeExpand: (id) =>
        set((state) => {
          const next = new Set(state.expandedNodes)
          if (next.has(id)) {
            next.delete(id)
          } else {
            next.add(id)
          }
          return { expandedNodes: next }
        }),
      setRepositoryId: (id) => set({ activeRepositoryId: id }),
      setViewport: (viewport) => set({ viewport }),
      setFilters: (filters) =>
        set((state) => ({ filters: { ...state.filters, ...filters } })),
      clearFilters: () => set({ filters: defaultFilters }),
    }),
    {
      name: 'aura-graph-storage',
      storage: createJSONStorage(() => {
        if (typeof window === 'undefined') {
          return {
            getItem: (_key: string) => null,
            setItem: (_key: string, _value: string) => undefined,
            removeItem: (_key: string) => undefined,
          }
        }
        return localStorage
      }),
      partialize: (state) => ({
        mode: state.mode,
        layout: state.layout,
        overlay: state.overlay,
        activeRepositoryId: state.activeRepositoryId,
      }),
    },
  ),
)
