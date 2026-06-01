import { apiClient } from '@/lib/axios'
import type { PaginatedResponse } from '@/types'
import type {
  Repository,
  RepositoryListItem,
  IngestionStatusResponse,
  ArchitectureResponse,
  AgentInfo,
  PromptInfo,
  ModelInfo,
  ToolInfo,
  GraphData,
  RepositoryImportRequest,
  RepositoryQueryRequest,
  RepositoryQueryResponse,
  GitHubRepo,
} from '@/types/repository'

export const repositoryService = {
  async import(data: RepositoryImportRequest): Promise<Repository> {
    const res = await apiClient.post<Repository>('/repositories/import', data)
    return res.data
  },

  async list(projectId: string, params?: { status?: string; page?: number; size?: number }): Promise<PaginatedResponse<RepositoryListItem>> {
    const res = await apiClient.get<PaginatedResponse<RepositoryListItem>>('/repositories', {
      params: { project_id: projectId, ...params },
    })
    return res.data
  },

  async getById(id: string): Promise<Repository> {
    const res = await apiClient.get<Repository>(`/repositories/${id}`)
    return res.data
  },

  async getStatus(id: string): Promise<IngestionStatusResponse> {
    const res = await apiClient.get<IngestionStatusResponse>(`/repositories/${id}/status`)
    return res.data
  },

  async getArchitecture(id: string): Promise<ArchitectureResponse> {
    const res = await apiClient.get<ArchitectureResponse>(`/repositories/${id}/architecture`)
    return res.data
  },

  async getGraph(id: string): Promise<GraphData> {
    const res = await apiClient.get<GraphData>(`/repositories/${id}/graph`)
    return res.data
  },

  async query(id: string, data: RepositoryQueryRequest): Promise<RepositoryQueryResponse> {
    const res = await apiClient.post<RepositoryQueryResponse>(`/repositories/${id}/query`, data)
    return res.data
  },

  async reindex(id: string): Promise<void> {
    await apiClient.post(`/repositories/${id}/reindex`)
  },

  async getAgents(id: string): Promise<AgentInfo[]> {
    const res = await apiClient.get<AgentInfo[]>(`/repositories/${id}/agents`)
    return res.data
  },

  async getPrompts(id: string, params?: { page?: number; size?: number }): Promise<PaginatedResponse<PromptInfo>> {
    const res = await apiClient.get<PaginatedResponse<PromptInfo>>(`/repositories/${id}/prompts`, { params })
    return res.data
  },

  async getTools(id: string): Promise<ToolInfo[]> {
    const res = await apiClient.get<ToolInfo[]>(`/repositories/${id}/tools`)
    return res.data
  },

  async getModels(id: string): Promise<ModelInfo[]> {
    const res = await apiClient.get<ModelInfo[]>(`/repositories/${id}/models`)
    return res.data
  },

  async delete(id: string): Promise<void> {
    await apiClient.delete(`/repositories/${id}`)
  },
}

export const githubService = {
  async listRepos(page = 1, perPage = 30): Promise<GitHubRepo[]> {
    const res = await apiClient.get<GitHubRepo[]>('/github/repos', {
      params: { page, per_page: perPage },
    })
    return res.data
  },

  async getBranches(owner: string, repo: string): Promise<string[]> {
    const res = await apiClient.get<{ name: string }[]>(`/github/repos/${owner}/${repo}/branches`)
    return res.data.map((b) => b.name)
  },

  getOAuthUrl(): string {
    return `${process.env.NEXT_PUBLIC_API_URL}/api/v1/github/auth`
  },
}
