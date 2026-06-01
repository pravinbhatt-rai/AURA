import { apiClient } from "@/lib/axios"
import type {
  Deployment, CloudImage, CloudEvent, CloudMetricPoint,
  CloudSecret, CloudCluster, AutoscalingPolicy, DeployStreamEvent,
} from "@/types/platform"

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"

function getToken(): string | null {
  if (typeof window === "undefined") return null
  try {
    const s = localStorage.getItem("aura-auth-storage")
    return s ? (JSON.parse(s) as { state?: { accessToken?: string } }).state?.accessToken ?? null : null
  } catch { return null }
}

export const platformService = {
  // ── Deploy (SSE stream) ──────────────────────────────────────────────────
  async *deploy(data: {
    projectId: string
    name: string
    githubUrl?: string
    repoPath?: string
    framework?: string
    cpuRequest?: number
    memoryMb?: number
    envVars?: Record<string, string>
  }): AsyncGenerator<DeployStreamEvent> {
    const token = getToken()
    const response = await fetch(`${BASE}/api/v1/cloud/deploy`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        project_id: data.projectId,
        name: data.name,
        github_url: data.githubUrl ?? null,
        repo_path: data.repoPath ?? null,
        framework: data.framework,
        cpu_request: data.cpuRequest ?? 0.25,
        memory_mb: data.memoryMb ?? 256,
        env_vars: data.envVars,
      }),
    })

    if (!response.ok || !response.body) throw new Error(`Deploy failed: ${response.status}`)
    const reader = response.body.getReader()
    const dec = new TextDecoder()
    let buf = ""
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buf += dec.decode(value, { stream: true })
      const lines = buf.split("\n")
      buf = lines.pop()!
      for (const line of lines) {
        if (line.startsWith("data: ")) {
          const data = line.slice(6).trim()
          if (data === "[DONE]") return
          try { yield JSON.parse(data) as DeployStreamEvent } catch {}
        }
      }
    }
  },

  async listDeployments(projectId: string, status?: string): Promise<Deployment[]> {
    const r = await apiClient.get<Deployment[]>("/cloud/deployments", { params: { project_id: projectId, status } })
    return r.data ?? []
  },

  async getDeployment(id: string): Promise<Deployment> {
    const r = await apiClient.get<Deployment>(`/cloud/deployments/${id}`)
    return r.data
  },

  async stop(id: string): Promise<void> { await apiClient.post(`/cloud/deployments/${id}/stop`) },
  async restart(id: string): Promise<void> { await apiClient.post(`/cloud/deployments/${id}/restart`) },
  async scale(id: string, replicas: number): Promise<void> {
    await apiClient.post(`/cloud/deployments/${id}/scale`, { replicas })
  },

  async getLogs(id: string, tail = 100): Promise<string[]> {
    const r = await apiClient.get<{ logs: string[] }>(`/cloud/deployments/${id}/logs`, { params: { tail } })
    return r.data?.logs ?? []
  },

  async getMetrics(id: string): Promise<CloudMetricPoint[]> {
    const r = await apiClient.get<{ metrics: CloudMetricPoint[] }>(`/cloud/deployments/${id}/metrics`)
    return r.data?.metrics ?? []
  },

  async getEvents(id: string): Promise<CloudEvent[]> {
    const r = await apiClient.get<{ events: CloudEvent[] }>(`/cloud/deployments/${id}/events`)
    return r.data?.events ?? []
  },

  async getHealth(id: string): Promise<{ isHealthy: boolean; status: string }> {
    const r = await apiClient.get(`/cloud/deployments/${id}/health`)
    return r.data
  },

  async listImages(projectId: string): Promise<CloudImage[]> {
    const r = await apiClient.get<CloudImage[]>("/cloud/images", { params: { project_id: projectId } })
    return r.data ?? []
  },

  async listSecrets(projectId: string, deploymentId?: string): Promise<CloudSecret[]> {
    const r = await apiClient.get<CloudSecret[]>("/cloud/secrets", {
      params: { project_id: projectId, deployment_id: deploymentId },
    })
    return r.data ?? []
  },

  async createSecret(data: {
    projectId: string; name: string; value: string
    secretType?: string; deploymentId?: string; description?: string
  }): Promise<{ id: string; name: string; hint: string }> {
    const r = await apiClient.post("/cloud/secrets", {
      project_id: data.projectId, name: data.name, value: data.value,
      secret_type: data.secretType ?? "api_key",
      deployment_id: data.deploymentId, description: data.description,
    })
    return r.data
  },

  async deleteSecret(id: string): Promise<void> { await apiClient.delete(`/cloud/secrets/${id}`) },

  async rotateSecret(id: string, newValue: string): Promise<void> {
    await apiClient.post(`/cloud/secrets/${id}/rotate`, { new_value: newValue })
  },

  async listClusters(projectId: string): Promise<CloudCluster[]> {
    const r = await apiClient.get<CloudCluster[]>("/cloud/clusters", { params: { project_id: projectId } })
    return r.data ?? []
  },

  async getAutoscaling(deploymentId: string): Promise<AutoscalingPolicy> {
    const r = await apiClient.get<AutoscalingPolicy>(`/cloud/deployments/${deploymentId}/scaling`)
    return r.data
  },

  async updateAutoscaling(deploymentId: string, data: Partial<AutoscalingPolicy>): Promise<void> {
    await apiClient.patch(`/cloud/deployments/${deploymentId}/scaling`, data)
  },
}
