import { apiClient } from "@/lib/axios";
import type {
  PaginatedResponse,
  PaginationParams,
  Project,
  ProjectMember,
  CreateProjectRequest,
  UpdateProjectRequest,
  InviteMemberRequest,
} from "@/types";

export interface ProjectListParams extends PaginationParams {
  status?: "active" | "archived" | "draft";
}

export const projectService = {
  async create(data: CreateProjectRequest): Promise<Project> {
    const response = await apiClient.post<Project>("/projects", data);
    return response.data;
  },

  async list(params?: ProjectListParams): Promise<PaginatedResponse<Project>> {
    const response = await apiClient.get<PaginatedResponse<Project>>("/projects", { params });
    return response.data;
  },

  async getById(id: string): Promise<Project> {
    const response = await apiClient.get<Project>(`/projects/${id}`);
    return response.data;
  },

  async update(id: string, data: UpdateProjectRequest): Promise<Project> {
    const response = await apiClient.patch<Project>(`/projects/${id}`, data);
    return response.data;
  },

  async delete(id: string): Promise<void> {
    await apiClient.delete(`/projects/${id}`);
  },

  async archive(id: string): Promise<Project> {
    const response = await apiClient.post<Project>(`/projects/${id}/archive`);
    return response.data;
  },

  async getMembers(id: string): Promise<ProjectMember[]> {
    const response = await apiClient.get<ProjectMember[]>(`/projects/${id}/members`);
    return response.data;
  },

  async inviteMember(id: string, data: InviteMemberRequest): Promise<void> {
    await apiClient.post(`/projects/${id}/members`, data);
  },

  async updateMemberRole(projectId: string, userId: string, role: string): Promise<ProjectMember> {
    const response = await apiClient.patch<ProjectMember>(`/projects/${projectId}/members/${userId}`, { role });
    return response.data;
  },

  async removeMember(projectId: string, userId: string): Promise<void> {
    await apiClient.delete(`/projects/${projectId}/members/${userId}`);
  },
};
