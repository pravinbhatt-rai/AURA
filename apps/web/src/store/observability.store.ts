import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import type { TimePeriod, ObsFilters, DateRange } from "@/types/observability";

interface ObservabilityStore {
  // Scope
  projectId: string | null;
  period: TimePeriod;
  environment: string | null;

  // Selection
  selectedTraceId: string | null;
  selectedDeploymentId: string | null;

  // Filters
  filters: ObsFilters;

  // Actions
  setProjectId: (id: string | null) => void;
  setPeriod: (period: TimePeriod) => void;
  setEnvironment: (env: string | null) => void;
  setSelectedTrace: (traceId: string | null) => void;
  setSelectedDeployment: (id: string | null) => void;
  setFilters: (filters: Partial<ObsFilters>) => void;
  setDateRange: (range: DateRange) => void;
  clearFilters: () => void;

  // Computed helpers
  activeFilterCount: () => number;
}

export const useObservabilityStore = create<ObservabilityStore>()(
  persist(
    (set, get) => ({
      projectId: null,
      period: "24h",
      environment: null,
      selectedTraceId: null,
      selectedDeploymentId: null,
      filters: {},

      setProjectId: (id) => set({ projectId: id }),
      setPeriod: (period) => set({ period }),
      setEnvironment: (env) => set({ environment: env }),
      setSelectedTrace: (traceId) => set({ selectedTraceId: traceId }),
      setSelectedDeployment: (id) => set({ selectedDeploymentId: id }),

      setFilters: (filters) =>
        set((state) => ({ filters: { ...state.filters, ...filters } })),

      setDateRange: (range) =>
        set((state) => ({ filters: { ...state.filters, dateRange: range } })),

      clearFilters: () => set({ filters: {} }),

      activeFilterCount: () => {
        const { filters } = get();
        return [
          filters.status,
          filters.agentName,
          filters.model,
          filters.tool,
          filters.deploymentId,
          filters.repositoryId,
          filters.environment,
          filters.dateRange,
          filters.search,
        ].filter(Boolean).length;
      },
    }),
    {
      name: "aura-observability-storage",
      storage: createJSONStorage(() => {
        if (typeof window === "undefined") {
          return {
            getItem: (_key: string) => null,
            setItem: (_key: string, _value: string) => undefined,
            removeItem: (_key: string) => undefined,
          };
        }
        return localStorage;
      }),
      partialize: (state) => ({
        projectId: state.projectId,
        period: state.period,
        environment: state.environment,
      }),
    },
  ),
);
