import { apiClient } from '@/lib/axios'
import type {
  Deployment, DeploymentBuild, DeploymentVersion, DeploymentLog,
  RuntimeMetric, DeploymentSecret, DeploymentDetail, CreateDeploymentRequest,
} from '@/types/deployment'
import type { PaginatedResponse } from '@/types'

export const deploymentService = {
  async create(data: CreateDeploymentRequest): Promise<Deployment> {
    const res = await apiClient.post<Deployment>('/deployments', data)
    return res.data
  },

  async list(projectId: string, status?: string): Promise<Deployment[]> {
    const res = await apiClient.get<Deployment[] | PaginatedResponse<Deployment>>('/deployments', {
      params: { project_id: projectId, status },
    })
    // Handle both array and paginated responses
    const data = res.data as unknown
    if (Array.isArray(data)) return data
    if (data && typeof data === 'object' && 'items' in data) {
      return (data as PaginatedResponse<Deployment>).items ?? []
    }
    return []
  },

  async getDetail(id: string): Promise<DeploymentDetail> {
    const res = await apiClient.get<DeploymentDetail>(`/deployments/${id}`)
    return res.data
  },

  async redeploy(id: string): Promise<DeploymentBuild> {
    const res = await apiClient.post<DeploymentBuild>(`/deployments/${id}/redeploy`)
    return res.data
  },

  async rollback(id: string, version: string): Promise<Deployment> {
    const res = await apiClient.post<Deployment>(`/deployments/${id}/rollback`, { version })
    return res.data
  },

  async scale(id: string, replicas: number): Promise<Deployment> {
    const res = await apiClient.post<Deployment>(`/deployments/${id}/scale`, { replicas })
    return res.data
  },

  async stop(id: string): Promise<Deployment> {
    const res = await apiClient.post<Deployment>(`/deployments/${id}/stop`)
    return res.data
  },

  async start(id: string): Promise<Deployment> {
    const res = await apiClient.post<Deployment>(`/deployments/${id}/start`)
    return res.data
  },

  async delete(id: string): Promise<void> {
    await apiClient.delete(`/deployments/${id}`)
  },

  async getLogs(id: string, limit = 100, level?: string): Promise<DeploymentLog[]> {
    const res = await apiClient.get<DeploymentLog[]>(`/deployments/${id}/logs`, {
      params: { limit, level },
    })
    return Array.isArray(res.data) ? res.data : []
  },

  async getMetrics(id: string): Promise<RuntimeMetric> {
    const res = await apiClient.get<RuntimeMetric>(`/deployments/${id}/metrics`)
    return res.data
  },

  async getVersions(id: string): Promise<DeploymentVersion[]> {
    const res = await apiClient.get<DeploymentVersion[]>(`/deployments/${id}/versions`)
    return Array.isArray(res.data) ? res.data : []
  },

  async getSecrets(id: string): Promise<DeploymentSecret[]> {
    const res = await apiClient.get<DeploymentSecret[]>(`/deployments/${id}/secrets`)
    return Array.isArray(res.data) ? res.data : []
  },

  async addSecret(id: string, keyName: string, value: string, description?: string): Promise<DeploymentSecret> {
    const res = await apiClient.post<DeploymentSecret>(`/deployments/${id}/secrets`, {
      keyName, value, description,
    })
    return res.data
  },

  async deleteSecret(deploymentId: string, secretId: string): Promise<void> {
    await apiClient.delete(`/deployments/${deploymentId}/secrets/${secretId}`)
  },

  async getBuildLogs(deploymentId: string, buildId: string): Promise<string> {
    const res = await apiClient.get<string>(`/deployments/${deploymentId}/builds/${buildId}/logs`)
    return res.data
  },
}
