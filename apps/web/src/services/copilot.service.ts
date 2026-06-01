import { apiClient } from '@/lib/axios'
import type {
  CopilotSession,
  CopilotMessage,
  ChatResponse,
  StreamChunk,
  ModelsResponse,
  CopilotReport,
  ReportType,
  EvidenceItem,
} from '@/types/copilot'

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'
const COPILOT_BASE = `${API_URL}/api/v1/copilot`

function getToken(): string | null {
  if (typeof window === 'undefined') return null
  try {
    const stored = localStorage.getItem('aura-auth-storage')
    if (!stored) return null
    const parsed = JSON.parse(stored) as { state?: { accessToken?: string } }
    return parsed?.state?.accessToken ?? null
  } catch {
    return null
  }
}

function getOllamaBaseUrl(): string | undefined {
  if (typeof window === 'undefined') return undefined
  const saved = localStorage.getItem('aura-ollama-base-url')
  return saved ? saved.trim() + '/v1' : undefined
}

export const copilotService = {
  /**
   * Send a single message and get a complete response (non-streaming)
   */
  async sendMessage(
    message: string,
    sessionId?: string,
    repositoryId?: string,
    model?: string,
  ): Promise<ChatResponse> {
    const res = await apiClient.post<ChatResponse>('/copilot/chat', {
      message,
      sessionId,
      repositoryId,
      model,
      ollamaBaseUrl: getOllamaBaseUrl(),
    })
    return res.data
  },

  /**
   * Stream a message via SSE
   * Yields: StreamChunk objects as they arrive
   */
  async *streamMessage(
    message: string,
    sessionId?: string,
    repositoryId?: string,
    model?: string,
  ): AsyncGenerator<StreamChunk> {
    const token = getToken()
    const response = await fetch(`${COPILOT_BASE}/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        message,
        session_id: sessionId,
        repository_id: repositoryId,
        model,
        ollama_base_url: getOllamaBaseUrl(),
      }),
    })

    if (!response.ok) {
      const text = await response.text()
      throw new Error(`Streaming failed: ${response.status} ${text}`)
    }

    if (!response.body) {
      throw new Error('No response body for streaming')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()!

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6).trim()
            if (data === '[DONE]') return
            try {
              const chunk = JSON.parse(data) as StreamChunk
              yield chunk
            } catch {
              // Skip malformed chunks
            }
          }
        }
      }

      // Flush any remaining buffer
      if (buffer.startsWith('data: ')) {
        const data = buffer.slice(6).trim()
        if (data && data !== '[DONE]') {
          try {
            yield JSON.parse(data) as StreamChunk
          } catch {
            // Skip
          }
        }
      }
    } finally {
      reader.releaseLock()
    }
  },

  /**
   * Get all copilot sessions for the current user
   */
  async getSessions(): Promise<CopilotSession[]> {
    const res = await apiClient.get<CopilotSession[]>('/copilot/sessions')
    return res.data ?? []
  },

  async getMessages(sessionId: string): Promise<CopilotMessage[]> {
    const res = await apiClient.get<CopilotMessage[]>(
      `/copilot/sessions/${sessionId}/messages`,
    )
    return res.data ?? []
  },

  async deleteSession(sessionId: string): Promise<void> {
    await apiClient.delete(`/copilot/sessions/${sessionId}`)
  },

  async renameSession(sessionId: string, title: string): Promise<CopilotSession> {
    const res = await apiClient.patch<CopilotSession>(
      `/copilot/sessions/${sessionId}`,
      { title },
    )
    return res.data
  },

  async getModels(): Promise<ModelsResponse> {
    const res = await apiClient.get<ModelsResponse>('/copilot/models')
    return res.data ?? { models: [], default: '', ollamaRunning: false }
  },

  async getContext(repositoryId: string): Promise<Record<string, unknown>> {
    const res = await apiClient.get<Record<string, unknown>>(
      `/copilot/context/${repositoryId}`,
    )
    return res.data ?? {}
  },

  async generateReport(
    repositoryId: string,
    reportType: ReportType = 'full',
  ): Promise<CopilotReport> {
    const res = await apiClient.post<CopilotReport>('/copilot/reports/generate', {
      repositoryId,
      reportType,
    })
    return res.data
  },

  async getReport(repositoryId: string, reportType: ReportType = 'full'): Promise<CopilotReport> {
    const res = await apiClient.get<CopilotReport>(
      `/copilot/reports/${repositoryId}`,
      { params: { report_type: reportType } },
    )
    return res.data
  },

  async getMessageEvidence(messageId: string): Promise<EvidenceItem[]> {
    const res = await apiClient.get<EvidenceItem[]>(
      `/copilot/messages/${messageId}/evidence`,
    )
    return res.data ?? []
  },
}
