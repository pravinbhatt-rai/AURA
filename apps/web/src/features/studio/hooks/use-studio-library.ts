"use client"

import { useQuery } from "@tanstack/react-query"
import { studioService } from "@/services/studio.service"
import type { AgentLibraryItem, ToolLibraryItem } from "@/types/studio"

export function useAgentLibrary(projectId?: string) {
  const { data, isLoading } = useQuery({
    queryKey: ["studio", "library", "agents", projectId],
    queryFn: () => studioService.getAgentLibrary(projectId!),
    enabled: Boolean(projectId),
    staleTime: 60_000,
  })
  return { agents: (data ?? []) as AgentLibraryItem[], isLoading }
}

export function useToolLibrary() {
  const { data, isLoading } = useQuery({
    queryKey: ["studio", "library", "tools"],
    queryFn: () => studioService.getToolLibrary(),
    staleTime: 300_000,
  })
  return { tools: (data ?? []) as ToolLibraryItem[], isLoading }
}

export function useWorkflows(projectId: string) {
  return useQuery({
    queryKey: ["studio", "workflows", projectId],
    queryFn: () => studioService.listWorkflows(projectId),
    staleTime: 30_000,
  })
}

export function useWorkflow(id: string) {
  return useQuery({
    queryKey: ["studio", "workflows", id],
    queryFn: () => studioService.getWorkflow(id),
    staleTime: 10_000,
    enabled: Boolean(id),
  })
}

export function useTemplates(category?: string) {
  return useQuery({
    queryKey: ["studio", "templates", category],
    queryFn: () => studioService.listTemplates(category),
    staleTime: 300_000,
  })
}

export function useExecutions(projectId: string, workflowId?: string) {
  return useQuery({
    queryKey: ["studio", "executions", projectId, workflowId],
    queryFn: () => studioService.listExecutions(projectId, workflowId),
    staleTime: 10_000,
    refetchInterval: 5_000,
  })
}
