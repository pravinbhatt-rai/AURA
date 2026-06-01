import { apiClient } from '@/lib/axios'
import type {
  MemoryObject,
  MemoryWorkspace,
  MemoryTask,
  MemoryGoal,
  MemoryDecision,
  MemoryHistoryEntry,
  MemoryRelationship,
  CreateWorkspaceRequest,
  WriteMemoryRequest,
  QueryMemoryRequest,
  MemoryObjectType,
} from '@/types/memory-ui'

export const memoryService = {
  async listWorkspaces(projectId: string): Promise<MemoryWorkspace[]> {
    const res = await apiClient.get<MemoryWorkspace[]>('/memory/workspaces', {
      params: { project_id: projectId },
    })
    return res.data
  },

  async createWorkspace(data: CreateWorkspaceRequest): Promise<MemoryWorkspace> {
    const res = await apiClient.post<MemoryWorkspace>('/memory/workspaces', data)
    return res.data
  },

  async getWorkspace(slug: string): Promise<MemoryWorkspace> {
    const res = await apiClient.get<MemoryWorkspace>(`/memory/workspaces/${slug}`)
    return res.data
  },

  async writeMemory(data: WriteMemoryRequest): Promise<MemoryObject> {
    const res = await apiClient.post<MemoryObject>('/memory/write', data)
    return res.data
  },

  async queryMemory(data: QueryMemoryRequest): Promise<MemoryObject[]> {
    const res = await apiClient.post<MemoryObject[]>('/memory/query', data)
    return res.data
  },

  async getMemoryObject(id: string, workspaceId: string): Promise<MemoryObject> {
    const res = await apiClient.get<MemoryObject>(`/memory/${id}`, {
      params: { workspace_id: workspaceId },
    })
    return res.data
  },

  async archiveMemory(id: string, workspaceId: string): Promise<void> {
    await apiClient.delete(`/memory/${id}`, {
      params: { workspace_id: workspaceId },
    })
  },

  async getHistory(id: string, workspaceId: string): Promise<MemoryHistoryEntry[]> {
    const res = await apiClient.get<MemoryHistoryEntry[]>(`/memory/${id}/history`, {
      params: { workspace_id: workspaceId },
    })
    return res.data
  },

  async getGraphNeighbours(
    id: string,
    workspaceId: string,
    edgeTypes?: string[],
  ): Promise<MemoryRelationship[]> {
    const res = await apiClient.get<MemoryRelationship[]>(`/memory/${id}/graph`, {
      params: {
        workspace_id: workspaceId,
        ...(edgeTypes?.length ? { edge_types: edgeTypes.join(',') } : {}),
      },
    })
    return res.data
  },

  async getTasks(workspaceId: string, status?: string): Promise<MemoryTask[]> {
    const res = await apiClient.get<MemoryTask[]>(
      `/memory/workspace/${workspaceId}/tasks`,
      { params: status ? { status } : {} },
    )
    return res.data
  },

  async getGoals(workspaceId: string): Promise<MemoryGoal[]> {
    const res = await apiClient.get<MemoryGoal[]>(
      `/memory/workspace/${workspaceId}/goals`,
    )
    return res.data
  },

  async getDecisions(workspaceId: string): Promise<MemoryDecision[]> {
    const res = await apiClient.get<MemoryDecision[]>(
      `/memory/workspace/${workspaceId}/decisions`,
    )
    return res.data
  },

  async searchMemory(
    workspaceId: string,
    query: string,
    type?: MemoryObjectType,
  ): Promise<MemoryObject[]> {
    const body: QueryMemoryRequest = {
      workspaceId,
      searchText: query,
      ...(type ? { memoryType: type } : {}),
    }
    const res = await apiClient.post<MemoryObject[]>('/memory/query', body)
    return res.data
  },
}
