import { apiClient } from "@/lib/axios"
import type {
  Workflow, WorkflowVersion, WorkflowExecution, WorkflowTemplate,
  SimulationResult, CanvasState, AgentLibraryItem, ToolLibraryItem, MemoryLibraryItem,
} from "@/types/studio"

export const studioService = {
  async createWorkflow(data: {
    projectId: string; name: string; description?: string
    canvasState?: CanvasState; tags?: string[]; fromTemplateId?: string
  }): Promise<Workflow> {
    const r = await apiClient.post<Workflow>("/studio/workflows", data)
    return r.data
  },

  async listWorkflows(projectId: string, status?: string): Promise<Workflow[]> {
    const r = await apiClient.get<Workflow[]>("/studio/workflows", { params: { project_id: projectId, status } })
    return r.data ?? []
  },

  async getWorkflow(id: string): Promise<Workflow> {
    const r = await apiClient.get<Workflow>(`/studio/workflows/${id}`)
    return r.data
  },

  async updateWorkflow(id: string, data: Partial<Workflow>): Promise<Workflow> {
    const r = await apiClient.patch<Workflow>(`/studio/workflows/${id}`, data)
    return r.data
  },

  async saveCanvas(id: string, canvasState: CanvasState): Promise<Workflow> {
    return studioService.updateWorkflow(id, { canvasState })
  },

  async deleteWorkflow(id: string): Promise<void> {
    await apiClient.delete(`/studio/workflows/${id}`)
  },

  async publishVersion(id: string, changelog?: string, versionName?: string): Promise<WorkflowVersion> {
    const r = await apiClient.post<WorkflowVersion>(`/studio/workflows/${id}/publish`, {
      changelog, versionName,
    })
    return r.data
  },

  async listVersions(id: string): Promise<WorkflowVersion[]> {
    const r = await apiClient.get<WorkflowVersion[]>(`/studio/workflows/${id}/versions`)
    return r.data ?? []
  },

  async simulate(workflowId: string, canvasState?: CanvasState): Promise<SimulationResult> {
    const r = await apiClient.post<SimulationResult>("/studio/simulate", { workflowId, canvasState })
    return r.data
  },

  async deploy(workflowId: string, projectId: string, inputData?: Record<string, unknown>): Promise<{ executionId: string; status: string; traceId: string }> {
    const r = await apiClient.post("/studio/deploy", { workflowId, projectId, inputData })
    return r.data
  },

  async listExecutions(projectId: string, workflowId?: string): Promise<WorkflowExecution[]> {
    const r = await apiClient.get<WorkflowExecution[]>("/studio/executions", {
      params: { project_id: projectId, workflow_id: workflowId },
    })
    return r.data ?? []
  },

  async getExecution(id: string): Promise<WorkflowExecution> {
    const r = await apiClient.get<WorkflowExecution>(`/studio/executions/${id}`)
    return r.data
  },

  async listTemplates(category?: string): Promise<WorkflowTemplate[]> {
    const r = await apiClient.get<WorkflowTemplate[]>("/studio/templates", { params: { category } })
    return r.data ?? []
  },

  async useTemplate(templateId: string, projectId: string, name?: string): Promise<Workflow> {
    const r = await apiClient.post<Workflow>(`/studio/templates/${templateId}/use`, null, {
      params: { project_id: projectId, name },
    })
    return r.data
  },

  async getAgentLibrary(projectId: string, capability?: string): Promise<AgentLibraryItem[]> {
    const r = await apiClient.get<{ agents: AgentLibraryItem[] }>("/studio/library/agents", {
      params: { project_id: projectId, capability },
    })
    return r.data?.agents ?? []
  },

  async getToolLibrary(): Promise<ToolLibraryItem[]> {
    const r = await apiClient.get<{ tools: ToolLibraryItem[] }>("/studio/library/tools")
    return r.data?.tools ?? []
  },

  async getMemoryLibrary(): Promise<MemoryLibraryItem[]> {
    const r = await apiClient.get<{ memory_types: MemoryLibraryItem[] }>("/studio/library/memory")
    return r.data?.memory_types ?? []
  },
}
