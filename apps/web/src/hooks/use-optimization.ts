import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { optimizationService } from '@/services/optimization.service'
import { useToast } from './use-toast'
import type { OptimizationCategory } from '@/types/optimization'

const KEYS = {
  list: (repoId: string) => ['optimizations', repoId] as const,
  detail: (runId: string) => ['optimization', runId] as const,
  recommendations: (runId: string, category?: string) => ['optimization', runId, 'recommendations', category] as const,
  patches: (runId: string) => ['optimization', runId, 'patches'] as const,
  beforeAfter: (runId: string) => ['optimization', runId, 'before-after'] as const,
}

const ACTIVE = ['pending', 'running']

export function useOptimizationList(repositoryId: string) {
  return useQuery({
    queryKey: KEYS.list(repositoryId),
    queryFn: () => optimizationService.listByRepository(repositoryId),
    enabled: !!repositoryId,
  })
}

export function useOptimizationDetail(runId: string, enabled = true) {
  return useQuery({
    queryKey: KEYS.detail(runId),
    queryFn: () => optimizationService.getDetail(runId),
    enabled: !!runId && enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.run?.status
      return status && ACTIVE.includes(status) ? 3000 : false
    },
  })
}

export function useOptimizationRecommendations(runId: string, category?: OptimizationCategory) {
  return useQuery({
    queryKey: KEYS.recommendations(runId, category),
    queryFn: () => optimizationService.getRecommendations(runId, category ? { category } : undefined),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useOptimizationPatches(runId: string) {
  return useQuery({
    queryKey: KEYS.patches(runId),
    queryFn: () => optimizationService.getPatches(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useStartOptimization() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: ({
      repositoryId,
      projectId,
      analysisRunId,
      evaluationRunId,
    }: {
      repositoryId: string
      projectId: string
      analysisRunId?: string
      evaluationRunId?: string
    }) => optimizationService.start(repositoryId, projectId, analysisRunId, evaluationRunId),
    onSuccess: (run) => {
      queryClient.invalidateQueries({ queryKey: KEYS.list(run.repositoryId) })
      toast.success('Optimization started', 'Analyzing your agents for improvements...')
    },
    onError: (error: { message: string }) => {
      toast.error('Optimization failed to start', error.message)
    },
  })
}
