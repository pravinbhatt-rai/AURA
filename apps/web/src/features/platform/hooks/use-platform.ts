"use client"

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { platformService } from "@/services/platform.service"

export function useDeployments(projectId: string) {
  return useQuery({
    queryKey: ["platform", "deployments", projectId],
    queryFn: () => platformService.listDeployments(projectId),
    staleTime: 15_000,
    refetchInterval: 30_000,
    enabled: Boolean(projectId),
  })
}

export function useDeployment(id: string) {
  return useQuery({
    queryKey: ["platform", "deployments", id],
    queryFn: () => platformService.getDeployment(id),
    staleTime: 10_000,
    refetchInterval: 15_000,
    enabled: Boolean(id),
  })
}

export function useDeploymentLogs(id: string, tail = 100) {
  return useQuery({
    queryKey: ["platform", "logs", id, tail],
    queryFn: () => platformService.getLogs(id, tail),
    staleTime: 5_000,
    refetchInterval: 10_000,
    enabled: Boolean(id),
  })
}

export function useDeploymentEvents(id: string) {
  return useQuery({
    queryKey: ["platform", "events", id],
    queryFn: () => platformService.getEvents(id),
    staleTime: 10_000,
    refetchInterval: 20_000,
    enabled: Boolean(id),
  })
}

export function useDeploymentMetrics(id: string) {
  return useQuery({
    queryKey: ["platform", "metrics", id],
    queryFn: () => platformService.getMetrics(id),
    staleTime: 30_000,
    refetchInterval: 60_000,
    enabled: Boolean(id),
  })
}

export function useSecrets(projectId: string, deploymentId?: string) {
  return useQuery({
    queryKey: ["platform", "secrets", projectId, deploymentId],
    queryFn: () => platformService.listSecrets(projectId, deploymentId),
    staleTime: 60_000,
  })
}

export function useClusters(projectId: string) {
  return useQuery({
    queryKey: ["platform", "clusters", projectId],
    queryFn: () => platformService.listClusters(projectId),
    staleTime: 60_000,
  })
}

export function useStopDeployment() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: platformService.stop,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["platform", "deployments"] }),
  })
}

export function useRestartDeployment() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: platformService.restart,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["platform", "deployments"] }),
  })
}

export function useScaleDeployment() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, replicas }: { id: string; replicas: number }) =>
      platformService.scale(id, replicas),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["platform", "deployments"] }),
  })
}
