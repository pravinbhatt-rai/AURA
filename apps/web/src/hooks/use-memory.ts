'use client'

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { memoryService } from '@/services/memory-ui.service'
import type {
  MemoryObjectType,
  WriteMemoryRequest,
  CreateWorkspaceRequest,
} from '@/types/memory-ui'

const memoryKeys = {
  workspaces: (projectId: string) => ['memory', 'workspaces', projectId] as const,
  objects: (workspaceId: string, type?: MemoryObjectType, searchText?: string) =>
    ['memory', 'objects', workspaceId, type, searchText] as const,
  tasks: (workspaceId: string, status?: string) =>
    ['memory', 'tasks', workspaceId, status] as const,
  goals: (workspaceId: string) => ['memory', 'goals', workspaceId] as const,
  decisions: (workspaceId: string) => ['memory', 'decisions', workspaceId] as const,
  object: (id: string) => ['memory', 'object', id] as const,
  history: (id: string) => ['memory', 'history', id] as const,
  graph: (id: string) => ['memory', 'graph', id] as const,
}

export function useWorkspaces(projectId: string) {
  return useQuery({
    queryKey: memoryKeys.workspaces(projectId),
    queryFn: () => memoryService.listWorkspaces(projectId),
    staleTime: 2 * 60 * 1000,
    retry: 1,
  })
}

export function useMemoryObjects(
  workspaceId: string,
  type?: MemoryObjectType,
  searchText?: string,
) {
  return useQuery({
    queryKey: memoryKeys.objects(workspaceId, type, searchText),
    queryFn: () =>
      memoryService.queryMemory({
        workspaceId,
        ...(type ? { memoryType: type } : {}),
        ...(searchText ? { searchText } : {}),
      }),
    enabled: !!workspaceId,
    staleTime: 60 * 1000,
    retry: 1,
  })
}

export function useTasks(workspaceId: string, status?: string) {
  return useQuery({
    queryKey: memoryKeys.tasks(workspaceId, status),
    queryFn: () => memoryService.getTasks(workspaceId, status),
    enabled: !!workspaceId,
    staleTime: 60 * 1000,
    retry: 1,
  })
}

export function useGoals(workspaceId: string) {
  return useQuery({
    queryKey: memoryKeys.goals(workspaceId),
    queryFn: () => memoryService.getGoals(workspaceId),
    enabled: !!workspaceId,
    staleTime: 60 * 1000,
    retry: 1,
  })
}

export function useDecisions(workspaceId: string) {
  return useQuery({
    queryKey: memoryKeys.decisions(workspaceId),
    queryFn: () => memoryService.getDecisions(workspaceId),
    enabled: !!workspaceId,
    staleTime: 60 * 1000,
    retry: 1,
  })
}

export function useMemoryObject(id: string, workspaceId: string) {
  return useQuery({
    queryKey: memoryKeys.object(id),
    queryFn: () => memoryService.getMemoryObject(id, workspaceId),
    enabled: !!id && !!workspaceId,
    staleTime: 2 * 60 * 1000,
    retry: 1,
  })
}

export function useMemoryHistory(id: string, workspaceId: string) {
  return useQuery({
    queryKey: memoryKeys.history(id),
    queryFn: () => memoryService.getHistory(id, workspaceId),
    enabled: !!id && !!workspaceId,
    staleTime: 2 * 60 * 1000,
    retry: 1,
  })
}

export function useMemoryGraph(id: string, workspaceId: string) {
  return useQuery({
    queryKey: memoryKeys.graph(id),
    queryFn: () => memoryService.getGraphNeighbours(id, workspaceId),
    enabled: !!id && !!workspaceId,
    staleTime: 2 * 60 * 1000,
    retry: 1,
  })
}

export function useCreateMemory() {
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: (data: WriteMemoryRequest) => memoryService.writeMemory(data),
    onSuccess: (memory) => {
      queryClient.invalidateQueries({
        queryKey: ['memory', 'objects', memory.workspaceId],
      })
      toast.success('Memory saved successfully')
    },
    onError: () => {
      toast.error('Failed to save memory')
    },
  })

  return {
    createMemory: mutation.mutate,
    createMemoryAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  }
}

export function useCreateWorkspace() {
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: (data: CreateWorkspaceRequest) => memoryService.createWorkspace(data),
    onSuccess: (workspace) => {
      queryClient.invalidateQueries({ queryKey: ['memory', 'workspaces'] })
      toast.success(`Workspace "${workspace.name}" created`)
    },
    onError: () => {
      toast.error('Failed to create workspace')
    },
  })

  return {
    createWorkspace: mutation.mutate,
    createWorkspaceAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  }
}

export function useArchiveMemory() {
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: ({ id, workspaceId }: { id: string; workspaceId: string }) =>
      memoryService.archiveMemory(id, workspaceId),
    onSuccess: (_data, { workspaceId }) => {
      queryClient.invalidateQueries({ queryKey: ['memory', 'objects', workspaceId] })
      toast.success('Memory archived')
    },
    onError: () => {
      toast.error('Failed to archive memory')
    },
  })

  return {
    archiveMemory: mutation.mutate,
    archiveMemoryAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  }
}
