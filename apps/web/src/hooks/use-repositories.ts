import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { repositoryService } from '@/services/repository.service'
import { useToast } from './use-toast'

const KEYS = {
  all: (projectId: string) => ['repositories', projectId] as const,
  one: (id: string) => ['repository', id] as const,
  status: (id: string) => ['repository', id, 'status'] as const,
  architecture: (id: string) => ['repository', id, 'architecture'] as const,
  agents: (id: string) => ['repository', id, 'agents'] as const,
  tools: (id: string) => ['repository', id, 'tools'] as const,
  models: (id: string) => ['repository', id, 'models'] as const,
  prompts: (id: string) => ['repository', id, 'prompts'] as const,
}

export function useRepositories(projectId: string) {
  return useQuery({
    queryKey: KEYS.all(projectId),
    queryFn: () => repositoryService.list(projectId),
    enabled: !!projectId,
  })
}

export function useRepository(id: string) {
  return useQuery({
    queryKey: KEYS.one(id),
    queryFn: () => repositoryService.getById(id),
    enabled: !!id,
  })
}

export function useRepositoryStatus(id: string, enabled = true) {
  return useQuery({
    queryKey: KEYS.status(id),
    queryFn: () => repositoryService.getStatus(id),
    enabled: !!id && enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (!status) return false
      // Poll every 3 seconds while actively processing
      if (['pending', 'cloning', 'scanning', 'parsing', 'embedding', 'graph_building', 'summarizing'].includes(status)) {
        return 3000
      }
      return false
    },
  })
}

export function useRepositoryArchitecture(id: string) {
  return useQuery({
    queryKey: KEYS.architecture(id),
    queryFn: () => repositoryService.getArchitecture(id),
    enabled: !!id,
    staleTime: 5 * 60 * 1000,
  })
}

export function useRepositoryAgents(id: string) {
  return useQuery({
    queryKey: KEYS.agents(id),
    queryFn: () => repositoryService.getAgents(id),
    enabled: !!id,
  })
}

export function useRepositoryTools(id: string) {
  return useQuery({
    queryKey: KEYS.tools(id),
    queryFn: () => repositoryService.getTools(id),
    enabled: !!id,
  })
}

export function useRepositoryModels(id: string) {
  return useQuery({
    queryKey: KEYS.models(id),
    queryFn: () => repositoryService.getModels(id),
    enabled: !!id,
  })
}

export function useImportRepository() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: repositoryService.import,
    onSuccess: (repo) => {
      queryClient.invalidateQueries({ queryKey: KEYS.all(repo.projectId) })
      toast.success('Repository import started', 'Aura is scanning your repository...')
    },
    onError: (error: { message: string }) => {
      toast.error('Import failed', error.message)
    },
  })
}

export function useReindexRepository() {
  const queryClient = useQueryClient()
  const toast = useToast()

  return useMutation({
    mutationFn: repositoryService.reindex,
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: KEYS.status(id) })
      toast.success('Reindex queued', 'Repository will be re-analyzed shortly.')
    },
    onError: (error: { message: string }) => {
      toast.error('Reindex failed', error.message)
    },
  })
}

export function useQueryRepository() {
  return useMutation({
    mutationFn: ({ id, query }: { id: string; query: string }) =>
      repositoryService.query(id, { query, maxResults: 5 }),
  })
}
