"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { projectService, type ProjectListParams } from "@/services/project.service";
import { queryKeys } from "@/lib/query-keys";
import type { CreateProjectRequest, UpdateProjectRequest, ApiError } from "@/types";

export function useProjects(params?: ProjectListParams) {
  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: queryKeys.projects.list(params as Record<string, unknown>),
    queryFn: () => projectService.list(params),
  });

  return {
    projects: data?.items ?? [],
    total: data?.total ?? 0,
    isLoading,
    isFetching,
    error: error as ApiError | null,
  };
}

export function useProject(id: string) {
  const { data, isLoading, error } = useQuery({
    queryKey: queryKeys.projects.detail(id),
    queryFn: () => projectService.getById(id),
    enabled: Boolean(id),
  });

  return {
    project: data,
    isLoading,
    error: error as ApiError | null,
  };
}

export function useProjectMembers(projectId: string) {
  const { data, isLoading, error } = useQuery({
    queryKey: queryKeys.projects.members(projectId),
    queryFn: () => projectService.getMembers(projectId),
    enabled: Boolean(projectId),
  });

  return {
    members: data ?? [],
    isLoading,
    error: error as ApiError | null,
  };
}

export function useCreateProject() {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: (data: CreateProjectRequest) => projectService.create(data),
    onSuccess: (project) => {
      queryClientInstance.invalidateQueries({ queryKey: queryKeys.projects.lists() });
      toast.success(`Project "${project.name}" created successfully!`);
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to create project.");
    },
  });

  return {
    createProject: mutation.mutate,
    createProjectAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
    error: mutation.error as ApiError | null,
  };
}

export function useUpdateProject() {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: UpdateProjectRequest }) =>
      projectService.update(id, data),
    onSuccess: (project) => {
      queryClientInstance.invalidateQueries({ queryKey: queryKeys.projects.lists() });
      queryClientInstance.invalidateQueries({
        queryKey: queryKeys.projects.detail(project.id),
      });
      toast.success("Project updated successfully!");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to update project.");
    },
  });

  return {
    updateProject: mutation.mutate,
    updateProjectAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
    error: mutation.error as ApiError | null,
  };
}

export function useDeleteProject() {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: (id: string) => projectService.delete(id),
    onSuccess: (_data, id) => {
      queryClientInstance.invalidateQueries({ queryKey: queryKeys.projects.lists() });
      queryClientInstance.removeQueries({ queryKey: queryKeys.projects.detail(id) });
      toast.success("Project deleted successfully.");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to delete project.");
    },
  });

  return {
    deleteProject: mutation.mutate,
    deleteProjectAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  };
}

export function useArchiveProject() {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: (id: string) => projectService.archive(id),
    onSuccess: (project) => {
      queryClientInstance.invalidateQueries({ queryKey: queryKeys.projects.lists() });
      queryClientInstance.setQueryData(queryKeys.projects.detail(project.id), project);
      toast.success(`Project "${project.name}" archived.`);
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to archive project.");
    },
  });

  return {
    archiveProject: mutation.mutate,
    archiveProjectAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  };
}

export function useInviteMember(projectId: string) {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: ({ email, role }: { email: string; role: string }) =>
      projectService.inviteMember(projectId, { email, role: role as "admin" | "member" | "viewer" }),
    onSuccess: () => {
      queryClientInstance.invalidateQueries({
        queryKey: queryKeys.projects.members(projectId),
      });
      toast.success("Member invited successfully!");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to invite member.");
    },
  });

  return {
    inviteMember: mutation.mutate,
    inviteMemberAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  };
}

export function useRemoveMember(projectId: string) {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: (userId: string) => projectService.removeMember(projectId, userId),
    onSuccess: () => {
      queryClientInstance.invalidateQueries({
        queryKey: queryKeys.projects.members(projectId),
      });
      toast.success("Member removed successfully.");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to remove member.");
    },
  });

  return {
    removeMember: mutation.mutate,
    removeMemberAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  };
}

export function useUpdateMemberRole(projectId: string) {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      projectService.updateMemberRole(projectId, userId, role),
    onSuccess: () => {
      queryClientInstance.invalidateQueries({
        queryKey: queryKeys.projects.members(projectId),
      });
      toast.success("Member role updated.");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to update member role.");
    },
  });

  return {
    updateMemberRole: mutation.mutate,
    updateMemberRoleAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  };
}
