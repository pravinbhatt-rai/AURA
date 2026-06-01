'use client'

import { useState, useEffect, useCallback } from 'react'
import { Bot, PanelRight, PanelRightClose } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import { useCopilotStore } from '@/store/copilot.store'
import { SessionSidebar } from './SessionSidebar'
import { EvidencePanel } from './EvidencePanel'
import { RepositorySelector } from './RepositorySelector'
import { ChatPanel } from './ChatPanel'
import { MessageList } from './MessageList'
import type { CopilotMessage } from '@/types/copilot'

interface CopilotLayoutProps {
  sessionId?: string
  isLoadingMessages?: boolean
}

export function CopilotLayout({ sessionId, isLoadingMessages = false }: CopilotLayoutProps) {
  const [evidencePanelOpen, setEvidencePanelOpen] = useState(true)
  const [selectedMessage, setSelectedMessage] = useState<CopilotMessage | null>(null)
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null)

  const { isStreaming, streamingEvidence } = useCopilotStore()

  // Keyboard shortcuts
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'e') {
        e.preventDefault()
        setEvidencePanelOpen((o) => !o)
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [])

  // Show streaming evidence in panel while streaming
  const displayEvidence = isStreaming
    ? streamingEvidence
    : selectedMessage?.evidence ?? []

  const displayConfidence = isStreaming
    ? undefined
    : selectedMessage?.confidence

  const handleShowEvidence = useCallback((message: CopilotMessage) => {
    setSelectedMessage(message)
    setEvidencePanelOpen(true)
  }, [])

  const handleSuggestedQuestion = useCallback((question: string) => {
    setPendingQuestion(question)
  }, [])

  // ChatPanel consumes pending question via URL or direct —
  // we pass it down via a key prop reset trick or just set input via ref
  // For simplicity, we pipe it through a data attribute on the textarea
  useEffect(() => {
    if (pendingQuestion) {
      // Dispatch a custom event that ChatPanel listens to
      window.dispatchEvent(new CustomEvent('copilot:suggest', { detail: pendingQuestion }))
      setPendingQuestion(null)
    }
  }, [pendingQuestion])

  return (
    <div className="flex h-full w-full overflow-hidden bg-slate-950">
      {/* Left: Session Sidebar */}
      <SessionSidebar />

      {/* Center: Chat area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Header */}
        <header className="flex h-12 shrink-0 items-center justify-between border-b border-slate-700/60 bg-slate-900/80 px-4 backdrop-blur">
          <div className="flex items-center gap-3">
            <div className="flex h-6 w-6 items-center justify-center rounded-md bg-gradient-to-br from-violet-600 to-indigo-600">
              <Bot className="h-3.5 w-3.5 text-white" />
            </div>
            <span className="text-sm font-semibold text-slate-100">Aura Copilot</span>
            {sessionId && (
              <span className="hidden text-[11px] text-slate-500 sm:block">
                · Session active
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <RepositorySelector />

            <TooltipProvider delayDuration={0}>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className={cn(
                      'h-8 w-8 text-slate-400 hover:text-white',
                      evidencePanelOpen && 'text-violet-400 bg-violet-500/10',
                    )}
                    onClick={() => setEvidencePanelOpen((o) => !o)}
                  >
                    {evidencePanelOpen ? (
                      <PanelRightClose className="h-4 w-4" />
                    ) : (
                      <PanelRight className="h-4 w-4" />
                    )}
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="bottom">Toggle evidence panel (⌘E)</TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </div>
        </header>

        {/* Message list */}
        <MessageList
          onShowEvidence={handleShowEvidence}
          onSuggestedQuestion={handleSuggestedQuestion}
          selectedMessageId={selectedMessage?.id}
          isLoading={isLoadingMessages}
          className="flex-1"
        />

        {/* Chat input */}
        <ChatPanel />
      </div>

      {/* Right: Evidence Panel */}
      {evidencePanelOpen && (
        <div className="hidden w-80 shrink-0 lg:flex lg:flex-col">
          <EvidencePanel
            evidence={displayEvidence}
            confidence={displayConfidence}
            isStreaming={isStreaming && streamingEvidence.length === 0}
            className="h-full"
          />
        </div>
      )}
    </div>
  )
}
