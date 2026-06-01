'use client'

import { useState, useRef, useCallback, useEffect } from 'react'
import { Send, Square, ChevronDown, GitBranch, Globe, Cpu } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  DropdownMenuSeparator,
  DropdownMenuLabel,
} from '@/components/ui/dropdown-menu'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import { useCopilotStore } from '@/store/copilot.store'
import { useCopilotModels } from '@/hooks/use-copilot-sessions'
import { useCopilotChat } from '@/hooks/use-copilot-chat'

const MAX_CHARS = 4000

interface ChatPanelProps {
  className?: string
}

export function ChatPanel({ className }: ChatPanelProps) {
  const [input, setInput] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const { context, isStreaming, selectedModel, setSelectedModel } = useCopilotStore()
  const { sendMessage, stopStreaming, canSend } = useCopilotChat()
  const { data: modelsData } = useCopilotModels()

  const models = modelsData?.models ?? []
  const defaultModel = modelsData?.default ?? 'gpt-4o-mini'
  const activeModel = selectedModel ?? defaultModel
  const charCount = input.length
  const isOverLimit = charCount > MAX_CHARS

  // Auto-resize textarea
  useEffect(() => {
    const ta = textareaRef.current
    if (!ta) return
    ta.style.height = 'auto'
    ta.style.height = `${Math.min(ta.scrollHeight, 160)}px`
  }, [input])

  // Listen for suggested question events from CopilotLayout
  useEffect(() => {
    const handler = (e: Event) => {
      const question = (e as CustomEvent<string>).detail
      if (question) {
        setInput(question)
        textareaRef.current?.focus()
      }
    }
    window.addEventListener('copilot:suggest', handler)
    return () => window.removeEventListener('copilot:suggest', handler)
  }, [])

  const handleSend = useCallback(async () => {
    const trimmed = input.trim()
    if (!trimmed || !canSend || isOverLimit) return
    setInput('')
    await sendMessage(trimmed, activeModel)
    textareaRef.current?.focus()
  }, [input, canSend, isOverLimit, sendMessage, activeModel])

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault()
        void handleSend()
      }
    },
    [handleSend],
  )

  return (
    <div className={cn('border-t border-slate-700/60 bg-slate-950/80 backdrop-blur', className)}>
      {/* Context bar */}
      <div className="flex items-center gap-2 border-b border-slate-800/60 px-4 py-1.5">
        {/* Repo context */}
        <div className="flex items-center gap-1.5">
          {context.repositoryId ? (
            <>
              <GitBranch className="h-3 w-3 text-violet-400 shrink-0" />
              <span className="text-[11px] text-slate-400">
                Context:{' '}
                <span className="text-slate-200 font-medium">
                  {context.repositoryName ?? 'Repository'}
                </span>
              </span>
            </>
          ) : (
            <>
              <Globe className="h-3 w-3 text-slate-500 shrink-0" />
              <span className="text-[11px] text-slate-500">General mode — no repository selected</span>
            </>
          )}
        </div>

        <div className="flex-1" />

        {/* Model selector */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className="flex items-center gap-1.5 rounded border border-slate-700/60 bg-slate-800/60 px-2 py-1 text-[11px] text-slate-400 hover:border-slate-600 hover:text-slate-200 transition-colors">
              <Cpu className="h-3 w-3 shrink-0" />
              <span className="max-w-[100px] truncate">{activeModel}</span>
              <ChevronDown className="h-2.5 w-2.5 shrink-0 opacity-60" />
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            align="end"
            className="w-48 border-slate-700 bg-slate-900"
          >
            <DropdownMenuLabel className="text-[10px] text-slate-500 uppercase tracking-wider">
              Model
            </DropdownMenuLabel>
            <DropdownMenuSeparator className="bg-slate-700/60" />
            {models.length > 0 ? (
              models.map((m) => (
                <DropdownMenuItem
                  key={m}
                  onClick={() => setSelectedModel(m)}
                  className={cn(
                    'text-xs',
                    m === activeModel
                      ? 'text-violet-300 bg-violet-500/10'
                      : 'text-slate-300 hover:text-white',
                  )}
                >
                  {m}
                  {m === defaultModel && (
                    <span className="ml-auto text-[9px] text-slate-500">default</span>
                  )}
                </DropdownMenuItem>
              ))
            ) : (
              <DropdownMenuItem className="text-xs text-slate-500" disabled>
                {defaultModel}
              </DropdownMenuItem>
            )}
            <DropdownMenuSeparator className="bg-slate-700/60" />
            <DropdownMenuLabel className={cn(
              "text-[10px] uppercase tracking-wider",
              modelsData?.ollamaRunning ? "text-emerald-500" : "text-red-400",
            )}>
              {modelsData?.ollamaRunning
                ? `Ollama running · ${models.length} model${models.length !== 1 ? 's' : ''}`
                : "Ollama not running"}
            </DropdownMenuLabel>
            {!modelsData?.ollamaRunning && (
              <DropdownMenuItem className="text-[11px] text-slate-500 cursor-default" disabled>
                Run: ollama serve
              </DropdownMenuItem>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      {/* Input area */}
      <div className="px-4 py-3">
        <div
          className={cn(
            'relative flex items-end gap-2 rounded-xl border bg-slate-900/80 p-3 transition-all',
            isStreaming
              ? 'border-violet-500/40'
              : 'border-slate-700/60 focus-within:border-violet-500/50',
          )}
        >
          <Textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              isStreaming
                ? 'Waiting for response...'
                : context.repositoryId
                  ? `Ask about ${context.repositoryName ?? 'your repository'}...`
                  : 'Ask anything about your agents...'
            }
            disabled={isStreaming}
            className={cn(
              'min-h-[40px] flex-1 resize-none border-0 bg-transparent p-0 text-sm text-slate-100',
              'placeholder:text-slate-500 focus-visible:ring-0 focus-visible:ring-offset-0',
              'disabled:cursor-not-allowed disabled:opacity-50',
            )}
            rows={1}
          />

          {/* Send / Stop button */}
          <TooltipProvider delayDuration={200}>
            {isStreaming ? (
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    size="icon"
                    variant="ghost"
                    className="h-8 w-8 shrink-0 rounded-lg bg-red-500/20 text-red-400 hover:bg-red-500/30 hover:text-red-300"
                    onClick={stopStreaming}
                  >
                    <Square className="h-3.5 w-3.5 fill-current" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="top">Stop generating</TooltipContent>
              </Tooltip>
            ) : (
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    size="icon"
                    className={cn(
                      'h-8 w-8 shrink-0 rounded-lg',
                      input.trim() && !isOverLimit
                        ? 'bg-violet-600 text-white hover:bg-violet-500'
                        : 'bg-slate-700/60 text-slate-500 cursor-not-allowed',
                    )}
                    disabled={!input.trim() || isOverLimit}
                    onClick={handleSend}
                  >
                    <Send className="h-3.5 w-3.5" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="top">
                  Send message (Enter)
                </TooltipContent>
              </Tooltip>
            )}
          </TooltipProvider>
        </div>

        {/* Footer hints */}
        <div className="mt-1.5 flex items-center justify-between px-1">
          <span className="text-[10px] text-slate-600">
            Enter to send · Shift+Enter for new line
          </span>
          {charCount > MAX_CHARS * 0.7 && (
            <span
              className={cn(
                'text-[10px] font-mono',
                isOverLimit ? 'text-red-400' : 'text-slate-500',
              )}
            >
              {charCount}/{MAX_CHARS}
            </span>
          )}
        </div>
      </div>
    </div>
  )
}
