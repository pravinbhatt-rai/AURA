import { apiClient } from '@/lib/axios'
import type { ApiResponse } from '@/types'
import type {
  AnalysisRun, AnalysisDetail, AnalysisFinding, AnalysisScore,
  AnalysisRecommendation, CostReport, SecurityReport, BeforeAfter,
  FindingCategory, FindingSeverity,
} from '@/types/analysis'

export const analysisService = {
  async start(repositoryId: string, projectId: string): Promise<AnalysisRun> {
    const res = await apiClient.post<ApiResponse<AnalysisRun>>('/analysis/start', {
      repositoryId, projectId,
    })
    return res.data.data
  },

  async getDetail(runId: string): Promise<AnalysisDetail> {
    const res = await apiClient.get<ApiResponse<AnalysisDetail>>(`/analysis/${runId}`)
    return res.data.data
  },

  async getFindings(
    runId: string,
    filters?: { category?: FindingCategory; severity?: FindingSeverity }
  ): Promise<AnalysisFinding[]> {
    const res = await apiClient.get<ApiResponse<AnalysisFinding[]>>(`/analysis/${runId}/findings`, {
      params: filters,
    })
    return res.data.data
  },

  async getScores(runId: string): Promise<AnalysisScore[]> {
    const res = await apiClient.get<ApiResponse<AnalysisScore[]>>(`/analysis/${runId}/scores`)
    return res.data.data
  },

  async getRecommendations(runId: string): Promise<AnalysisRecommendation[]> {
    const res = await apiClient.get<ApiResponse<AnalysisRecommendation[]>>(`/analysis/${runId}/recommendations`)
    return res.data.data
  },

  async getCostReport(runId: string): Promise<CostReport> {
    const res = await apiClient.get<ApiResponse<CostReport>>(`/analysis/${runId}/cost-report`)
    return res.data.data
  },

  async getSecurityReport(runId: string): Promise<SecurityReport> {
    const res = await apiClient.get<ApiResponse<SecurityReport>>(`/analysis/${runId}/security-report`)
    return res.data.data
  },

  async getBeforeAfter(runId: string): Promise<BeforeAfter> {
    const res = await apiClient.get<ApiResponse<BeforeAfter>>(`/analysis/${runId}/before-after`)
    return res.data.data
  },

  async listByRepository(repositoryId: string): Promise<AnalysisRun[]> {
    const res = await apiClient.get<ApiResponse<AnalysisRun[]>>(`/repositories/${repositoryId}/analyses`)
    return res.data.data
  },
}
