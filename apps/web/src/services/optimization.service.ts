import { apiClient } from '@/lib/axios'
import type { ApiResponse } from '@/types'
import type {
  OptimizationRun, OptimizationDetail, OptimizationFinding,
  OptimizationRecommendation, OptimizationSimulation, OptimizationPatch,
  OptimizationBeforeAfter, OptimizationCategory,
} from '@/types/optimization'

export const optimizationService = {
  async start(
    repositoryId: string,
    projectId: string,
    analysisRunId?: string,
    evaluationRunId?: string,
  ): Promise<OptimizationRun> {
    const res = await apiClient.post<ApiResponse<OptimizationRun>>('/optimization/start', {
      repositoryId, projectId,
      analysisRunId: analysisRunId ?? null,
      evaluationRunId: evaluationRunId ?? null,
    })
    return res.data.data
  },

  async getDetail(runId: string): Promise<OptimizationDetail> {
    const res = await apiClient.get<ApiResponse<OptimizationDetail>>(`/optimization/${runId}`)
    return res.data.data
  },

  async getFindings(runId: string, filters?: { category?: OptimizationCategory; severity?: string }): Promise<OptimizationFinding[]> {
    const res = await apiClient.get<ApiResponse<OptimizationFinding[]>>(`/optimization/${runId}/findings`, { params: filters })
    return res.data.data
  },

  async getRecommendations(runId: string, filters?: { category?: OptimizationCategory }): Promise<OptimizationRecommendation[]> {
    const res = await apiClient.get<ApiResponse<OptimizationRecommendation[]>>(`/optimization/${runId}/recommendations`, { params: filters })
    return res.data.data
  },

  async getSimulation(runId: string): Promise<OptimizationSimulation> {
    const res = await apiClient.get<ApiResponse<OptimizationSimulation>>(`/optimization/${runId}/simulation`)
    return res.data.data
  },

  async getBeforeAfter(runId: string): Promise<OptimizationBeforeAfter> {
    const res = await apiClient.get<ApiResponse<OptimizationBeforeAfter>>(`/optimization/${runId}/before-after`)
    return res.data.data
  },

  async getPatches(runId: string): Promise<OptimizationPatch[]> {
    const res = await apiClient.get<ApiResponse<OptimizationPatch[]>>(`/optimization/${runId}/patches`)
    return res.data.data
  },

  async listByRepository(repositoryId: string): Promise<OptimizationRun[]> {
    const res = await apiClient.get<ApiResponse<OptimizationRun[]>>(`/repositories/${repositoryId}/optimizations`)
    return res.data.data
  },
}
