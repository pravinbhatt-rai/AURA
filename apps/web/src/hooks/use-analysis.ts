import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { analysisService } from '@/services/analysis.service'
import { useToast } from './use-toast'
import type { FindingCategory, FindingSeverity } from '@/types/analysis'

const KEYS = {
  list: (repoId: string) => ['analyses', repoId] as const,
  detail: (runId: string) => ['analysis', runId] as const,
  findings: (runId: string, filters?: object) => ['analysis', runId, 'findings', filters] as const,
  scores: (runId: string) => ['analysis', runId, 'scores'] as const,
  recommendations: (runId: string) => ['analysis', runId, 'recommendations'] as const,
  costReport: (runId: string) => ['analysis', runId, 'cost-report'] as const,
  securityReport: (runId: string) => ['analysis', runId, 'security-report'] as const,
  beforeAfter: (runId: string) => ['analysis', runId, 'before-after'] as const,
}

export function useAnalysisList(repositoryId: string) {
  return useQuery({
    queryKey: KEYS.list(repositoryId),
    queryFn: () => analysisService.listByRepository(repositoryId),
    enabled: !!repositoryId,
  })
}

export function useAnalysisDetail(runId: string, enabled = true) {
  return useQuery({
    queryKey: KEYS.detail(runId),
    queryFn: () => analysisService.getDetail(runId),
    enabled: !!runId && enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.run?.status
      if (status === 'pending' || status === 'running') return 3000
      return false
    },
  })
}

export function useAnalysisFindings(
  runId: string,
  filters?: { category?: FindingCategory; severity?: FindingSeverity }
) {
  return useQuery({
    queryKey: KEYS.findings(runId, filters),
    queryFn: () => analysisService.getFindings(runId, filters),
    enabled: !!runId,
  })
}

export function useAnalysisScores(runId: string) {
  return useQuery({
    queryKey: KEYS.scores(runId),
    queryFn: () => analysisService.getScores(runId),
    enabled: !!runId,
  })
}

export function useAnalysisRecommendations(runId: string) {
  return useQuery({
    queryKey: KEYS.recommendations(runId),
    queryFn: () => analysisService.getRecommendations(runId),
    enabled: !!runId,
  })
}

export function useCostReport(runId: string) {
  return useQuery({
    queryKey: KEYS.costReport(runId),
    queryFn: () => analysisService.getCostReport(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useSecurityReport(runId: string) {
  return useQuery({
    queryKey: KEYS.securityReport(runId),
    queryFn: () => analysisService.getSecurityReport(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useBeforeAfter(runId: string) {
  return useQuery({
    queryKey: KEYS.beforeAfter(runId),
    queryFn: () => analysisService.getBeforeAfter(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useStartAnalysis() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: ({ repositoryId, projectId }: { repositoryId: string; projectId: string }) =>
      analysisService.start(repositoryId, projectId),
    onSuccess: (run) => {
      queryClient.invalidateQueries({ queryKey: KEYS.list(run.repositoryId) })
      toast.success('Analysis started', 'Aura is analyzing your AI agents...')
    },
    onError: (error: { message: string }) => {
      toast.error('Analysis failed to start', error.message)
    },
  })
}
