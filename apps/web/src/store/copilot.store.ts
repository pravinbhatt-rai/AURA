import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import type { CopilotSession, CopilotMessage, CopilotContext, EvidenceItem } from '@/types/copilot'

interface CopilotStore {
  // State
  sessions: CopilotSession[]
  activeSession: CopilotSession | null
  messages: CopilotMessage[]
  streamingMessage: string
  selectedModel: string | null
  isStreaming: boolean
  context: CopilotContext
  streamingEvidence: EvidenceItem[]

  // Actions
  setSessions: (sessions: CopilotSession[]) => void
  addSession: (session: CopilotSession) => void
  removeSession: (sessionId: string) => void
  setActiveSession: (session: CopilotSession | null) => void
  setMessages: (msgs: CopilotMessage[]) => void
  appendMessage: (msg: CopilotMessage) => void
  updateMessage: (id: string, updates: Partial<CopilotMessage>) => void
  startStreaming: () => void
  appendStreamToken: (token: string) => void
  setStreamingEvidence: (evidence: EvidenceItem[]) => void
  finishStreaming: (finalMessage: CopilotMessage) => void
  setContext: (ctx: Partial<CopilotContext>) => void
  setSelectedModel: (model: string | null) => void
  clearMessages: () => void
  resetStreaming: () => void
}

export const useCopilotStore = create<CopilotStore>()(
  persist(
    (set) => ({
      // Initial state
      sessions: [],
      activeSession: null,
      messages: [],
      streamingMessage: '',
      selectedModel: null,
      isStreaming: false,
      streamingEvidence: [],
      context: {
        projectId: null,
        repositoryId: null,
        repositoryName: null,
        sessionId: null,
      },

      // Actions
      setSessions: (sessions) => set({ sessions }),
      setSelectedModel: (model) => set({ selectedModel: model }),

      addSession: (session) =>
        set((state) => ({
          sessions: [session, ...state.sessions.filter((s) => s.id !== session.id)],
        })),

      removeSession: (sessionId) =>
        set((state) => ({
          sessions: state.sessions.filter((s) => s.id !== sessionId),
          activeSession:
            state.activeSession?.id === sessionId ? null : state.activeSession,
          messages:
            state.activeSession?.id === sessionId ? [] : state.messages,
        })),

      setActiveSession: (session) =>
        set({
          activeSession: session,
          context: session
            ? {
                projectId: session.projectId,
                repositoryId: session.repositoryId,
                repositoryName: null,
                sessionId: session.id,
              }
            : { projectId: null, repositoryId: null, repositoryName: null, sessionId: null },
        }),

      setMessages: (msgs) => set({ messages: msgs }),

      appendMessage: (msg) =>
        set((state) => ({ messages: [...state.messages, msg] })),

      updateMessage: (id, updates) =>
        set((state) => ({
          messages: state.messages.map((m) =>
            m.id === id ? { ...m, ...updates } : m,
          ),
        })),

      startStreaming: () =>
        set({ isStreaming: true, streamingMessage: '', streamingEvidence: [] }),

      appendStreamToken: (token) =>
        set((state) => ({ streamingMessage: state.streamingMessage + token })),

      setStreamingEvidence: (evidence) => set({ streamingEvidence: evidence }),

      finishStreaming: (finalMessage) =>
        set((state) => ({
          isStreaming: false,
          streamingMessage: '',
          streamingEvidence: [],
          messages: [...state.messages, finalMessage],
        })),

      setContext: (ctx) =>
        set((state) => ({ context: { ...state.context, ...ctx } })),

      clearMessages: () => set({ messages: [], streamingMessage: '', isStreaming: false }),

      resetStreaming: () =>
        set({ isStreaming: false, streamingMessage: '', streamingEvidence: [] }),
    }),
    {
      name: 'aura-copilot-storage',
      storage: createJSONStorage(() => {
        if (typeof window === 'undefined') {
          return {
            getItem: (_key: string) => null,
            setItem: (_key: string, _value: string) => undefined,
            removeItem: (_key: string) => undefined,
          }
        }
        return localStorage
      }),
      partialize: (state) => ({
        context: state.context,
        selectedModel: state.selectedModel,
      }),
    },
  ),
)
