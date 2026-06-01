import { apiClient } from '@/lib/axios'
import type { ApiResponse } from '@/types'
import type {
  EvaluationRun, EvaluationDetail, EvaluationResult, EvaluationScore,
  EvaluationBenchmark, Certification, LatencyMetrics, CostMetrics,
  HallucinationReport, SecurityReport,
} from '@/types/evaluation'

export const evaluationService = {
  async start(repositoryId: string, projectId: string, config = {}): Promise<EvaluationRun> {
    const res = await apiClient.post<ApiResponse<EvaluationRun>>('/evaluations/start', {
      repositoryId, projectId, config,
    })
    return res.data.data
  },

  async getDetail(runId: string): Promise<EvaluationDetail> {
    const res = await apiClient.get<ApiResponse<EvaluationDetail>>(`/evaluations/${runId}`)
    return res.data.data
  },

  async getResults(runId: string, filters?: { passed?: boolean; testType?: string }): Promise<EvaluationResult[]> {
    const res = await apiClient.get<ApiResponse<EvaluationResult[]>>(`/evaluations/${runId}/results`, { params: filters })
    return res.data.data
  },

  async getScores(runId: string): Promise<EvaluationScore[]> {
    const res = await apiClient.get<ApiResponse<EvaluationScore[]>>(`/evaluations/${runId}/scores`)
    return res.data.data
  },

  async getBenchmarks(runId: string): Promise<EvaluationBenchmark[]> {
    const res = await apiClient.get<ApiResponse<EvaluationBenchmark[]>>(`/evaluations/${runId}/benchmarks`)
    return res.data.data
  },

  async getCertification(runId: string): Promise<Certification> {
    const res = await apiClient.get<ApiResponse<Certification>>(`/evaluations/${runId}/certification`)
    return res.data.data
  },

  async getHallucinationReport(runId: string): Promise<HallucinationReport> {
    const res = await apiClient.get<ApiResponse<HallucinationReport>>(`/evaluations/${runId}/hallucination`)
    return res.data.data
  },

  async getSecurityReport(runId: string): Promise<SecurityReport> {
    const res = await apiClient.get<ApiResponse<SecurityReport>>(`/evaluations/${runId}/security`)
    return res.data.data
  },

  async getLatencyReport(runId: string): Promise<LatencyMetrics> {
    const res = await apiClient.get<ApiResponse<{ latencyMetrics: LatencyMetrics }>>(`/evaluations/${runId}/latency`)
    return res.data.data.latencyMetrics
  },

  async getCostReport(runId: string): Promise<CostMetrics> {
    const res = await apiClient.get<ApiResponse<{ costMetrics: CostMetrics }>>(`/evaluations/${runId}/cost`)
    return res.data.data.costMetrics
  },

  async listByRepository(repositoryId: string): Promise<EvaluationRun[]> {
    const res = await apiClient.get<ApiResponse<EvaluationRun[]>>(`/repositories/${repositoryId}/evaluations`)
    return res.data.data
  },
}
