import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { deploymentService } from '@/services/deployment.service'
import { useToast } from './use-toast'

const KEYS = {
  list: (projectId: string) => ['deployments', projectId] as const,
  detail: (id: string) => ['deployment', id] as const,
  logs: (id: string) => ['deployment', id, 'logs'] as const,
  metrics: (id: string) => ['deployment', id, 'metrics'] as const,
  versions: (id: string) => ['deployment', id, 'versions'] as const,
  secrets: (id: string) => ['deployment', id, 'secrets'] as const,
}

const ACTIVE_STATUSES = ['pending', 'building', 'deploying']

export function useDeployments(projectId: string) {
  return useQuery({
    queryKey: KEYS.list(projectId),
    queryFn: () => deploymentService.list(projectId),
    enabled: !!projectId,
  })
}

export function useDeploymentDetail(id: string, enabled = true) {
  return useQuery({
    queryKey: KEYS.detail(id),
    queryFn: () => deploymentService.getDetail(id),
    enabled: !!id && enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.deployment?.status
      return status && ACTIVE_STATUSES.includes(status) ? 3000 : false
    },
  })
}

export function useDeploymentLogs(id: string, limit = 100) {
  return useQuery({
    queryKey: KEYS.logs(id),
    queryFn: () => deploymentService.getLogs(id, limit),
    enabled: !!id,
    refetchInterval: 5000, // refresh logs every 5s when open
  })
}

export function useDeploymentMetrics(id: string) {
  return useQuery({
    queryKey: KEYS.metrics(id),
    queryFn: () => deploymentService.getMetrics(id),
    enabled: !!id,
    refetchInterval: 30000,
  })
}

export function useDeploymentVersions(id: string) {
  return useQuery({
    queryKey: KEYS.versions(id),
    queryFn: () => deploymentService.getVersions(id),
    enabled: !!id,
    staleTime: 30000,
  })
}

export function useCreateDeployment() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: deploymentService.create,
    onSuccess: (dep) => {
      queryClient.invalidateQueries({ queryKey: KEYS.list(dep.projectId) })
      toast.success('Deployment started', `Building ${dep.name}...`)
    },
    onError: (error: { message: string }) => {
      toast.error('Deployment failed', error.message)
    },
  })
}

export function useRedeploy() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: (id: string) => deploymentService.redeploy(id),
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: KEYS.detail(id) })
      toast.success('Redeployment queued', 'Building new version...')
    },
    onError: (error: { message: string }) => {
      toast.error('Redeploy failed', error.message)
    },
  })
}

export function useRollback() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: ({ id, version }: { id: string; version: string }) =>
      deploymentService.rollback(id, version),
    onSuccess: (dep) => {
      queryClient.invalidateQueries({ queryKey: KEYS.detail(dep.id) })
      queryClient.invalidateQueries({ queryKey: KEYS.versions(dep.id) })
      toast.success('Rollback complete', `Restored to ${dep.currentVersion}`)
    },
    onError: (error: { message: string }) => {
      toast.error('Rollback failed', error.message)
    },
  })
}
