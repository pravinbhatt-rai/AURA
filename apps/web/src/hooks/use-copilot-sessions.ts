'use client'

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { copilotService } from '@/services/copilot.service'
import { useCopilotStore } from '@/store/copilot.store'
import { useEffect } from 'react'
import type { CopilotSession, ReportType } from '@/types/copilot'

const KEYS = {
  sessions: ['copilot', 'sessions'] as const,
  messages: (sessionId: string) => ['copilot', 'sessions', sessionId, 'messages'] as const,
  models: ['copilot', 'models'] as const,
  report: (repoId: string, type: string) => ['copilot', 'report', repoId, type] as const,
}

/**
 * TanStack Query hook for the session list
 */
export function useCopilotSessions() {
  const setSessions = useCopilotStore((s) => s.setSessions)

  const query = useQuery({
    queryKey: KEYS.sessions,
    queryFn: copilotService.getSessions,
    staleTime: 30 * 1000,
  })

  useEffect(() => {
    if (query.data) {
      setSessions(query.data)
    }
  }, [query.data, setSessions])

  return query
}

/**
 * TanStack Query hook for messages in a specific session
 */
export function useCopilotMessages(sessionId: string | null) {
  const setMessages = useCopilotStore((s) => s.setMessages)

  const query = useQuery({
    queryKey: KEYS.messages(sessionId ?? ''),
    queryFn: () => copilotService.getMessages(sessionId!),
    enabled: !!sessionId,
    staleTime: 60 * 1000,
  })

  useEffect(() => {
    if (query.data) {
      setMessages(query.data)
    }
  }, [query.data, setMessages])

  return query
}

/**
 * Mutation to delete a session
 */
export function useDeleteSession() {
  const queryClient = useQueryClient()
  const removeSession = useCopilotStore((s) => s.removeSession)

  return useMutation({
    mutationFn: copilotService.deleteSession,
    onSuccess: (_, sessionId) => {
      removeSession(sessionId)
      queryClient.invalidateQueries({ queryKey: KEYS.sessions })
    },
  })
}

/**
 * Mutation to rename a session
 */
export function useRenameSession() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ sessionId, title }: { sessionId: string; title: string }) =>
      copilotService.renameSession(sessionId, title),
    onSuccess: (updatedSession: CopilotSession) => {
      queryClient.setQueryData<CopilotSession[]>(KEYS.sessions, (old) =>
        old?.map((s) => (s.id === updatedSession.id ? updatedSession : s)) ?? [],
      )
    },
  })
}

/**
 * Query for available models
 */
export function useCopilotModels() {
  return useQuery({
    queryKey: KEYS.models,
    queryFn: copilotService.getModels,
    staleTime: 5 * 60 * 1000,
  })
}

/**
 * Query + mutation for repository reports
 */
export function useCopilotReport(repositoryId: string | null, reportType = 'full') {
  return useQuery({
    queryKey: KEYS.report(repositoryId ?? '', reportType),
    queryFn: () =>
      copilotService.getReport(repositoryId!, reportType as ReportType),
    enabled: !!repositoryId,
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
}

export function useGenerateReport() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      repositoryId,
      reportType,
    }: {
      repositoryId: string
      reportType: ReportType
    }) => copilotService.generateReport(repositoryId, reportType),
    onSuccess: (report) => {
      queryClient.setQueryData(KEYS.report(report.repositoryId, report.reportType), report)
    },
  })
}
