'use client'

import { useEffect, useRef, useState, useCallback } from 'react'
import { format, isSameDay } from 'date-fns'
import { ArrowDown } from 'lucide-react'
import { Skeleton } from '@/components/ui/skeleton'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { useCopilotStore } from '@/store/copilot.store'
import { MessageItem } from './MessageItem'
import { StreamingMessage } from './StreamingMessage'
import { SuggestedQuestions } from './SuggestedQuestions'
import type { CopilotMessage } from '@/types/copilot'

interface MessageListProps {
  onShowEvidence: (message: CopilotMessage) => void
  onSuggestedQuestion: (question: string) => void
  selectedMessageId?: string | null
  isLoading?: boolean
  className?: string
}

function DateSeparator({ date }: { date: Date }) {
  return (
    <div className="flex items-center gap-3 px-4 py-2">
      <div className="h-px flex-1 bg-slate-700/40" />
      <span className="text-[10px] font-medium text-slate-500">
        {format(date, 'MMMM d, yyyy')}
      </span>
      <div className="h-px flex-1 bg-slate-700/40" />
    </div>
  )
}

function LoadingSkeleton() {
  return (
    <div className="space-y-4 px-4 py-4">
      {/* User skeleton */}
      <div className="flex justify-end gap-3">
        <div className="space-y-1.5">
          <Skeleton className="h-10 w-64 rounded-2xl bg-slate-800" />
        </div>
        <Skeleton className="h-7 w-7 rounded-full bg-slate-800 shrink-0" />
      </div>
      {/* Assistant skeleton */}
      <div className="flex gap-3">
        <Skeleton className="h-7 w-7 rounded-lg bg-slate-800 shrink-0" />
        <div className="flex-1 space-y-2">
          <Skeleton className="h-4 w-32 bg-slate-800" />
          <Skeleton className="h-4 w-full bg-slate-800" />
          <Skeleton className="h-4 w-3/4 bg-slate-800" />
          <Skeleton className="h-4 w-1/2 bg-slate-800" />
        </div>
      </div>
    </div>
  )
}

export function MessageList({
  onShowEvidence,
  onSuggestedQuestion,
  selectedMessageId,
  isLoading = false,
  className,
}: MessageListProps) {
  const { messages, isStreaming, streamingMessage } = useCopilotStore()
  const bottomRef = useRef<HTMLDivElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const [showScrollButton, setShowScrollButton] = useState(false)
  const [autoScroll, setAutoScroll] = useState(true)

  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'smooth') => {
    bottomRef.current?.scrollIntoView({ behavior })
  }, [])

  // Auto-scroll on new messages and streaming tokens
  useEffect(() => {
    if (autoScroll) {
      scrollToBottom('smooth')
    }
  }, [messages.length, streamingMessage, autoScroll, scrollToBottom])

  // Detect when user scrolls away from bottom
  const handleScroll = useCallback(() => {
    const el = containerRef.current
    if (!el) return
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
    setShowScrollButton(distanceFromBottom > 100)
    setAutoScroll(distanceFromBottom < 50)
  }, [])

  const isEmpty = messages.length === 0 && !isStreaming && !isLoading

  return (
    <div className={cn('relative flex flex-1 flex-col overflow-hidden', className)}>
      {/* Scrollable area */}
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto overflow-x-hidden"
      >
        {isLoading ? (
          <LoadingSkeleton />
        ) : isEmpty ? (
          /* Empty state */
          <div className="flex flex-col items-center justify-center min-h-full px-4 py-12">
            <div className="mb-6 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600 to-indigo-600 shadow-xl shadow-violet-500/20">
              <span className="text-2xl">✦</span>
            </div>
            <h2 className="text-xl font-bold text-white mb-2">Ask anything about your agents</h2>
            <p className="text-sm text-slate-400 text-center max-w-sm mb-8">
              Aura Copilot has full context of your repository — architecture, costs, models,
              prompts, and deployments.
            </p>
            <SuggestedQuestions onSelect={onSuggestedQuestion} variant="grid" limit={6} />
          </div>
        ) : (
          <div className="pb-4">
            {/* Messages with date separators */}
            {messages.map((message, idx) => {
              const prev = messages[idx - 1]
              const showDate =
                !prev || !isSameDay(new Date(message.createdAt), new Date(prev.createdAt))

              return (
                <div key={message.id}>
                  {showDate && <DateSeparator date={new Date(message.createdAt)} />}
                  <MessageItem
                    message={message}
                    onShowEvidence={onShowEvidence}
                    isSelected={message.id === selectedMessageId}
                  />
                </div>
              )
            })}

            {/* Streaming message */}
            {isStreaming && <StreamingMessage content={streamingMessage} />}
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Scroll-to-bottom button */}
      {showScrollButton && (
        <Button
          size="icon"
          variant="outline"
          className="absolute bottom-4 right-4 z-10 h-8 w-8 rounded-full border-slate-700 bg-slate-900 text-slate-400 shadow-lg hover:text-white"
          onClick={() => {
            setAutoScroll(true)
            scrollToBottom()
          }}
        >
          <ArrowDown className="h-3.5 w-3.5" />
        </Button>
      )}
    </div>
  )
}
