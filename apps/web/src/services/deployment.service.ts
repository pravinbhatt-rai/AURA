import { apiClient } from '@/lib/axios'
import type { ApiResponse } from '@/types'
import type {
  Deployment, DeploymentBuild, DeploymentVersion, DeploymentLog,
  RuntimeMetric, DeploymentSecret, DeploymentDetail, CreateDeploymentRequest,
} from '@/types/deployment'

export const deploymentService = {
  async create(data: CreateDeploymentRequest): Promise<Deployment> {
    const res = await apiClient.post<ApiResponse<Deployment>>('/deployments', data)
    return res.data.data
  },

  async list(projectId: string, status?: string): Promise<Deployment[]> {
    const res = await apiClient.get<ApiResponse<Deployment[]>>('/deployments', {
      params: { project_id: projectId, status },
    })
    return res.data.data
  },

  async getDetail(id: string): Promise<DeploymentDetail> {
    const res = await apiClient.get<ApiResponse<DeploymentDetail>>(`/deployments/${id}`)
    return res.data.data
  },

  async redeploy(id: string): Promise<DeploymentBuild> {
    const res = await apiClient.post<ApiResponse<DeploymentBuild>>(`/deployments/${id}/redeploy`)
    return res.data.data
  },

  async rollback(id: string, version: string): Promise<Deployment> {
    const res = await apiClient.post<ApiResponse<Deployment>>(`/deployments/${id}/rollback`, { version })
    return res.data.data
  },

  async scale(id: string, replicas: number): Promise<Deployment> {
    const res = await apiClient.post<ApiResponse<Deployment>>(`/deployments/${id}/scale`, { replicas })
    return res.data.data
  },

  async stop(id: string): Promise<Deployment> {
    const res = await apiClient.post<ApiResponse<Deployment>>(`/deployments/${id}/stop`)
    return res.data.data
  },

  async start(id: string): Promise<Deployment> {
    const res = await apiClient.post<ApiResponse<Deployment>>(`/deployments/${id}/start`)
    return res.data.data
  },

  async delete(id: string): Promise<void> {
    await apiClient.delete(`/deployments/${id}`)
  },

  async getLogs(id: string, limit = 100, level?: string): Promise<DeploymentLog[]> {
    const res = await apiClient.get<ApiResponse<DeploymentLog[]>>(`/deployments/${id}/logs`, {
      params: { limit, level },
    })
    return res.data.data
  },

  async getMetrics(id: string): Promise<RuntimeMetric> {
    const res = await apiClient.get<ApiResponse<RuntimeMetric>>(`/deployments/${id}/metrics`)
    return res.data.data
  },

  async getVersions(id: string): Promise<DeploymentVersion[]> {
    const res = await apiClient.get<ApiResponse<DeploymentVersion[]>>(`/deployments/${id}/versions`)
    return res.data.data
  },

  async getSecrets(id: string): Promise<DeploymentSecret[]> {
    const res = await apiClient.get<ApiResponse<DeploymentSecret[]>>(`/deployments/${id}/secrets`)
    return res.data.data
  },

  async addSecret(id: string, keyName: string, value: string, description?: string): Promise<DeploymentSecret> {
    const res = await apiClient.post<ApiResponse<DeploymentSecret>>(`/deployments/${id}/secrets`, {
      keyName, value, description,
    })
    return res.data.data
  },

  async deleteSecret(deploymentId: string, secretId: string): Promise<void> {
    await apiClient.delete(`/deployments/${deploymentId}/secrets/${secretId}`)
  },

  async getBuildLogs(deploymentId: string, buildId: string): Promise<string> {
    const res = await apiClient.get<string>(`/deployments/${deploymentId}/builds/${buildId}/logs`)
    return res.data
  },
}
