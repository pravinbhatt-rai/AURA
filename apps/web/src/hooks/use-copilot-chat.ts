'use client'

import { useCallback, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { useCopilotStore } from '@/store/copilot.store'
import { copilotService } from '@/services/copilot.service'
import type { CopilotMessage, EvidenceItem } from '@/types/copilot'

interface UseCopilotChatReturn {
  sendMessage: (question: string, model?: string) => Promise<void>
  stopStreaming: () => void
  isStreaming: boolean
  canSend: boolean
}

export function useCopilotChat(): UseCopilotChatReturn {
  const router = useRouter()
  const abortRef = useRef<boolean>(false)

  const {
    isStreaming,
    context,
    activeSession,
    appendMessage,
    startStreaming,
    appendStreamToken,
    setStreamingEvidence,
    finishStreaming,
    resetStreaming,
    addSession,
    setContext,
  } = useCopilotStore()

  const stopStreaming = useCallback(() => {
    abortRef.current = true
    resetStreaming()
  }, [resetStreaming])

  const sendMessage = useCallback(
    async (question: string, model?: string) => {
      if (!question.trim() || isStreaming) return

      abortRef.current = false

      // Optimistically append user message
      const userMessage: CopilotMessage = {
        id: `user-${Date.now()}`,
        role: 'user',
        content: question.trim(),
        createdAt: new Date().toISOString(),
      }
      appendMessage(userMessage)

      // Start streaming state
      startStreaming()

      let sessionId = activeSession?.id ?? context.sessionId ?? undefined
      let accumulatedContent = ''
      let finalMetadata: {
        sessionId?: string
        confidence?: number
        intent?: string
        latencyMs?: number
        modelUsed?: string
        sourcesUsed?: string[]
        messageId?: string
      } = {}
      let evidenceItems: EvidenceItem[] = []

      try {
        const stream = copilotService.streamMessage(
          question.trim(),
          sessionId,
          context.repositoryId ?? undefined,
          model,
        )

        for await (const chunk of stream) {
          if (abortRef.current) break

          if (chunk.type === 'token' && chunk.content) {
            accumulatedContent += chunk.content
            appendStreamToken(chunk.content)
          } else if (chunk.type === 'evidence' && chunk.items) {
            evidenceItems = chunk.items
            setStreamingEvidence(chunk.items)
          } else if (chunk.type === 'done' && chunk.metadata) {
            finalMetadata = chunk.metadata
            if (chunk.metadata.sessionId) {
              sessionId = chunk.metadata.sessionId
            }
          } else if (chunk.type === 'error') {
            throw new Error(chunk.error ?? 'Streaming error')
          }
        }

        if (abortRef.current) {
          resetStreaming()
          return
        }

        // Build the final assistant message
        const hasEvidence = evidenceItems.length > 0
        const confidence = finalMetadata.confidence ?? 0
        const isInsufficientEvidence = confidence < 0.4 && (!hasEvidence || evidenceItems.length < 2)

        const assistantMessage: CopilotMessage = {
          id: finalMetadata.messageId ?? `asst-${Date.now()}`,
          role: 'assistant',
          content: accumulatedContent || 'Insufficient evidence available.',
          intent: finalMetadata.intent,
          evidence: evidenceItems,
          confidence: finalMetadata.confidence,
          latencyMs: finalMetadata.latencyMs,
          modelUsed: finalMetadata.modelUsed,
          sourcesUsed: finalMetadata.sourcesUsed,
          createdAt: new Date().toISOString(),
        }

        // If no content at all and no evidence, mark as insufficient
        if (!accumulatedContent && !isInsufficientEvidence) {
          assistantMessage.content = 'Insufficient evidence available.'
        }

        finishStreaming(assistantMessage)

        // Handle session navigation
        if (finalMetadata.sessionId && finalMetadata.sessionId !== activeSession?.id) {
          const newSessionId = finalMetadata.sessionId
          setContext({ sessionId: newSessionId })

          // Optimistically create a session entry
          const newSession = {
            id: newSessionId,
            title: question.slice(0, 60),
            repositoryId: context.repositoryId,
            projectId: context.projectId,
            modelUsed: finalMetadata.modelUsed ?? '',
            messageCount: 2,
            lastMessageAt: new Date().toISOString(),
            createdAt: new Date().toISOString(),
          }
          addSession(newSession)

          // Navigate to session URL
          router.push(`/copilot/${newSessionId}`)
        }
      } catch (err) {
        resetStreaming()

        const errorMessage: CopilotMessage = {
          id: `error-${Date.now()}`,
          role: 'assistant',
          content:
            err instanceof Error
              ? `Error: ${err.message}`
              : 'An unexpected error occurred. Please try again.',
          confidence: 0,
          evidence: [],
          createdAt: new Date().toISOString(),
        }
        appendMessage(errorMessage)
      }
    },
    [
      isStreaming,
      context,
      activeSession,
      appendMessage,
      startStreaming,
      appendStreamToken,
      setStreamingEvidence,
      finishStreaming,
      resetStreaming,
      addSession,
      setContext,
      router,
    ],
  )

  return {
    sendMessage,
    stopStreaming,
    isStreaming,
    canSend: !isStreaming,
  }
}
