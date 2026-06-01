"use client";

import { useQuery } from "@tanstack/react-query";
import { observabilityService } from "@/services/observability.service";
import { useObservabilityStore } from "@/store/observability.store";
import type { TimePeriod, ObsFilters } from "@/types/observability";

const STALE = 30_000;
const LIVE_INTERVAL = 30_000;

// ─── Core hooks ───────────────────────────────────────────────────────────────

export function useOverview(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "overview", projectId, p],
    queryFn: () => observabilityService.getOverview(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useRealtimeOverview() {
  const { projectId, period } = useObservabilityStore();
  return useQuery({
    queryKey: ["obs", "overview", "live", projectId, period],
    queryFn: () => observabilityService.getOverview(projectId, period),
    staleTime: 0,
    refetchInterval: LIVE_INTERVAL,
    refetchIntervalInBackground: false,
  });
}

export function useCostData(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "cost", projectId, p],
    queryFn: () => observabilityService.getCostData(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useCostAnalyticsExtended(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "cost-ext", projectId, p],
    queryFn: () => observabilityService.getCostAnalyticsExtended(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useTokenData(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "tokens", projectId, p],
    queryFn: () => observabilityService.getTokenData(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useTokenAnalytics(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "token-analytics", projectId, p],
    queryFn: () => observabilityService.getTokenAnalytics(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useModelStats(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "models", projectId, p],
    queryFn: () => observabilityService.getModelStats(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useToolStats(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "tools", projectId, p],
    queryFn: () => observabilityService.getToolStats(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useAgentStats(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "agents", projectId, p],
    queryFn: () => observabilityService.getAgentStats(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useDeploymentMetrics() {
  const { projectId } = useObservabilityStore();
  return useQuery({
    queryKey: ["obs", "deployments", projectId],
    queryFn: () => observabilityService.getDeploymentMetrics(projectId),
    staleTime: STALE,
    refetchInterval: 60_000,
  });
}

export function useTraces(filters?: ObsFilters) {
  const { projectId } = useObservabilityStore();
  return useQuery({
    queryKey: ["obs", "traces", projectId, filters],
    queryFn: () =>
      observabilityService.getTraces(projectId, filters?.status, 100, filters?.search),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useTraceSpans(traceId: string | null) {
  return useQuery({
    queryKey: ["obs", "spans", traceId],
    queryFn: () => observabilityService.getTraceSpans(traceId!),
    enabled: Boolean(traceId),
    staleTime: STALE,
  });
}

export function useHallucinationData(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "hallucinations", projectId, p],
    queryFn: () => observabilityService.getHallucinationData(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useErrorStats(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "errors", projectId, p],
    queryFn: () => observabilityService.getErrorStats(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}

export function useAnomalies(period?: TimePeriod) {
  const { projectId, period: storePeriod } = useObservabilityStore();
  const p = period ?? storePeriod;
  return useQuery({
    queryKey: ["obs", "anomalies", projectId, p],
    queryFn: () => observabilityService.getAnomalies(projectId, p),
    staleTime: STALE,
    refetchOnMount: true,
  });
}
