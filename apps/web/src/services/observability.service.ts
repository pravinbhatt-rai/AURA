import { apiClient } from "@/lib/axios";
import type {
  ObsOverview, ObsTrace, ObsSpan,
  ModelStat, ToolStat, AgentStat, DeploymentMetric,
  CostData, CostAnalyticsExtended, TokenData, TokenAnalytics,
  HallucinationData, ErrorStats, AnomalyExplanation,
  TimePeriod,
} from "@/types/observability";

function buildParams(projectId: string | null, period: TimePeriod): Record<string, string> {
  const params: Record<string, string> = { period };
  if (projectId) params.project_id = projectId;
  return params;
}

export const observabilityService = {
  async getOverview(projectId: string | null, period: TimePeriod): Promise<ObsOverview> {
    const r = await apiClient.get<ObsOverview>("/obs/dashboard/overview", {
      params: buildParams(projectId, period),
    });
    return r.data;
  },

  async getCostData(projectId: string | null, period: TimePeriod): Promise<CostData> {
    const r = await apiClient.get<CostData>("/obs/dashboard/cost", {
      params: buildParams(projectId, period),
    });
    return r.data;
  },

  async getCostAnalyticsExtended(projectId: string | null, period: TimePeriod): Promise<CostAnalyticsExtended> {
    const r = await apiClient.get<CostAnalyticsExtended>("/obs/dashboard/cost", {
      params: { ...buildParams(projectId, period), extended: "true" },
    });
    return r.data;
  },

  async getTokenData(projectId: string | null, period: TimePeriod): Promise<TokenData> {
    const r = await apiClient.get<TokenData>("/obs/dashboard/tokens", {
      params: buildParams(projectId, period),
    });
    return r.data;
  },

  async getTokenAnalytics(projectId: string | null, period: TimePeriod): Promise<TokenAnalytics> {
    const r = await apiClient.get<TokenAnalytics>("/obs/dashboard/tokens", {
      params: { ...buildParams(projectId, period), extended: "true" },
    });
    return r.data;
  },

  async getModelStats(projectId: string | null, period: TimePeriod): Promise<ModelStat[]> {
    const r = await apiClient.get<ModelStat[]>("/obs/dashboard/models", {
      params: buildParams(projectId, period),
    });
    return r.data ?? [];
  },

  async getToolStats(projectId: string | null, period: TimePeriod): Promise<ToolStat[]> {
    const r = await apiClient.get<ToolStat[]>("/obs/dashboard/tools", {
      params: buildParams(projectId, period),
    });
    return r.data ?? [];
  },

  async getAgentStats(projectId: string | null, period: TimePeriod): Promise<AgentStat[]> {
    const r = await apiClient.get<AgentStat[]>("/obs/dashboard/agents", {
      params: buildParams(projectId, period),
    });
    return r.data ?? [];
  },

  async getDeploymentMetrics(projectId: string | null): Promise<DeploymentMetric[]> {
    const params: Record<string, string> = {};
    if (projectId) params.project_id = projectId;
    const r = await apiClient.get<DeploymentMetric[]>("/obs/dashboard/deployments", { params });
    return r.data ?? [];
  },

  async getHallucinationData(projectId: string | null, period: TimePeriod): Promise<HallucinationData> {
    const r = await apiClient.get<HallucinationData>("/obs/dashboard/hallucinations", {
      params: buildParams(projectId, period),
    });
    return r.data;
  },

  async getErrorStats(projectId: string | null, period: TimePeriod): Promise<ErrorStats> {
    const r = await apiClient.get<ErrorStats>("/obs/dashboard/errors", {
      params: buildParams(projectId, period),
    });
    return r.data;
  },

  async getAnomalies(projectId: string | null, period: TimePeriod): Promise<AnomalyExplanation[]> {
    const r = await apiClient.get<AnomalyExplanation[]>("/obs/dashboard/anomalies", {
      params: buildParams(projectId, period),
    });
    return r.data ?? [];
  },

  async getTraces(
    projectId: string | null,
    status?: ObsTrace["status"],
    limit = 50,
    search?: string,
  ): Promise<ObsTrace[]> {
    const params: Record<string, string | number> = { limit };
    if (projectId) params.project_id = projectId;
    if (status) params.status = status;
    if (search) params.search = search;
    const r = await apiClient.get<ObsTrace[]>("/obs/traces", { params });
    return r.data ?? [];
  },

  async getTraceSpans(traceId: string): Promise<ObsSpan[]> {
    const r = await apiClient.get<ObsSpan[]>(`/obs/traces/${traceId}/spans`);
    return r.data ?? [];
  },

  async getTraceGraph(traceId: string): Promise<unknown> {
    const r = await apiClient.get(`/obs/traces/${traceId}/graph`);
    return r.data;
  },
};
