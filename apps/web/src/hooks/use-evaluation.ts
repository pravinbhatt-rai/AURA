import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { evaluationService } from '@/services/evaluation.service'
import { useToast } from './use-toast'

const KEYS = {
  list: (repoId: string) => ['evaluations', repoId] as const,
  detail: (runId: string) => ['evaluation', runId] as const,
  scores: (runId: string) => ['evaluation', runId, 'scores'] as const,
  benchmarks: (runId: string) => ['evaluation', runId, 'benchmarks'] as const,
  certification: (runId: string) => ['evaluation', runId, 'certification'] as const,
  hallucination: (runId: string) => ['evaluation', runId, 'hallucination'] as const,
  security: (runId: string) => ['evaluation', runId, 'security'] as const,
  latency: (runId: string) => ['evaluation', runId, 'latency'] as const,
  cost: (runId: string) => ['evaluation', runId, 'cost'] as const,
}

const ACTIVE_STATUSES = ['pending', 'generating', 'running', 'evaluating']

export function useEvaluationList(repositoryId: string) {
  return useQuery({
    queryKey: KEYS.list(repositoryId),
    queryFn: () => evaluationService.listByRepository(repositoryId),
    enabled: !!repositoryId,
  })
}

export function useEvaluationDetail(runId: string, enabled = true) {
  return useQuery({
    queryKey: KEYS.detail(runId),
    queryFn: () => evaluationService.getDetail(runId),
    enabled: !!runId && enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.run?.status
      return status && ACTIVE_STATUSES.includes(status) ? 3000 : false
    },
  })
}

export function useEvaluationScores(runId: string) {
  return useQuery({
    queryKey: KEYS.scores(runId),
    queryFn: () => evaluationService.getScores(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useEvaluationBenchmarks(runId: string) {
  return useQuery({
    queryKey: KEYS.benchmarks(runId),
    queryFn: () => evaluationService.getBenchmarks(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useCertification(runId: string) {
  return useQuery({
    queryKey: KEYS.certification(runId),
    queryFn: () => evaluationService.getCertification(runId),
    enabled: !!runId,
    staleTime: 10 * 60 * 1000,
  })
}

export function useHallucinationReport(runId: string) {
  return useQuery({
    queryKey: KEYS.hallucination(runId),
    queryFn: () => evaluationService.getHallucinationReport(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useSecurityReport(runId: string) {
  return useQuery({
    queryKey: KEYS.security(runId),
    queryFn: () => evaluationService.getSecurityReport(runId),
    enabled: !!runId,
    staleTime: 5 * 60 * 1000,
  })
}

export function useStartEvaluation() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: ({
      repositoryId,
      projectId,
      config,
    }: {
      repositoryId: string
      projectId: string
      config?: Record<string, unknown>
    }) => evaluationService.start(repositoryId, projectId, config),
    onSuccess: (run) => {
      queryClient.invalidateQueries({ queryKey: KEYS.list(run.repositoryId) })
      toast.success(
        'Evaluation started',
        `Generating ${run.totalTests > 0 ? run.totalTests : 'test'} cases for your agents...`
      )
    },
    onError: (error: { message: string }) => {
      toast.error('Evaluation failed to start', error.message)
    },
  })
}
