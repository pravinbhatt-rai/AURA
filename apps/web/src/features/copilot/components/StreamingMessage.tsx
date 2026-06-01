'use client'

import { Bot } from 'lucide-react'
import { cn } from '@/lib/utils'

interface StreamingMessageProps {
  content: string
  className?: string
}

function ThinkingDots() {
  return (
    <span className="inline-flex items-center gap-0.5 align-middle">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-1.5 w-1.5 rounded-full bg-violet-400 animate-bounce"
          style={{ animationDelay: `${i * 0.15}s` }}
        />
      ))}
    </span>
  )
}

function BlinkingCursor() {
  return (
    <span className="ml-0.5 inline-block h-4 w-0.5 animate-pulse bg-violet-400 align-text-bottom" />
  )
}

export function StreamingMessage({ content, className }: StreamingMessageProps) {
  const hasContent = content.length > 0

  return (
    <div className={cn('flex gap-3 px-4 py-4', className)}>
      {/* Avatar */}
      <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 shadow-md shadow-violet-500/20 mt-0.5">
        <Bot className="h-3.5 w-3.5 text-white" />
      </div>

      {/* Content */}
      <div className="min-w-0 flex-1 pt-0.5">
        {!hasContent ? (
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-400 italic">Thinking</span>
            <ThinkingDots />
          </div>
        ) : (
          <div className="prose prose-sm prose-invert max-w-none">
            <p className="whitespace-pre-wrap text-sm text-slate-200 leading-relaxed">
              {content}
              <BlinkingCursor />
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
