'use client'

import { useState, useCallback } from 'react'
import { Bot, User, Copy, Check, Layers, AlertTriangle, ChevronDown, ChevronUp } from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { cn } from '@/lib/utils'
import { ConfidenceBadge } from './ConfidenceBadge'
import { TraceViewer } from './TraceViewer'
import type { CopilotMessage } from '@/types/copilot'

// Intent badge config
const INTENT_CONFIG: Record<string, { label: string; className: string }> = {
  architecture: { label: 'Architecture', className: 'bg-violet-500/20 text-violet-300 border-violet-500/30' },
  cost: { label: 'Cost', className: 'bg-amber-500/20 text-amber-300 border-amber-500/30' },
  security: { label: 'Security', className: 'bg-red-500/20 text-red-300 border-red-500/30' },
  performance: { label: 'Performance', className: 'bg-blue-500/20 text-blue-300 border-blue-500/30' },
  deployment: { label: 'Deployment', className: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30' },
  evaluation: { label: 'Evaluation', className: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' },
  optimization: { label: 'Optimization', className: 'bg-orange-500/20 text-orange-300 border-orange-500/30' },
  general: { label: 'General', className: 'bg-slate-700/60 text-slate-400 border-slate-600/30' },
}

function IntentBadge({ intent }: { intent: string }) {
  const cfg = INTENT_CONFIG[intent.toLowerCase()] ?? {
    label: intent,
    className: 'bg-slate-700/60 text-slate-400 border-slate-600/30',
  }
  return (
    <span
      className={cn(
        'rounded-full border px-1.5 py-0.5 text-[10px] font-medium',
        cfg.className,
      )}
    >
      {cfg.label}
    </span>
  )
}

// Simple markdown renderer (headers, bold, code, lists, paragraphs)
function MarkdownContent({ content }: { content: string }) {
  const lines = content.split('\n')
  const elements: React.ReactNode[] = []
  let listBuffer: string[] = []
  let key = 0

  function flushList() {
    if (listBuffer.length > 0) {
      elements.push(
        <ul key={key++} className="my-2 list-disc pl-5 space-y-1">
          {listBuffer.map((item, i) => (
            <li key={i} className="text-sm text-slate-200">
              <InlineMarkdown text={item} />
            </li>
          ))}
        </ul>,
      )
      listBuffer = []
    }
  }

  let i = 0
  while (i < lines.length) {
    const line: string = lines[i] ?? ''

    // Code block
    if (line.startsWith('```')) {
      flushList()
      const codeLines: string[] = []
      i++
      while (i < lines.length) {
        const codeLine: string = lines[i] ?? ''
        if (codeLine.startsWith('```')) break
        codeLines.push(codeLine)
        i++
      }
      elements.push(
        <pre
          key={key++}
          className="my-3 overflow-x-auto rounded-lg bg-slate-900 border border-slate-700/60 p-3"
        >
          <code className="text-xs text-slate-300 font-mono leading-relaxed">
            {codeLines.join('\n')}
          </code>
        </pre>,
      )
      i++
      continue
    }

    // Heading
    if (line.startsWith('### ')) {
      flushList()
      elements.push(
        <h3 key={key++} className="mt-4 mb-1.5 text-sm font-semibold text-slate-100">
          <InlineMarkdown text={line.slice(4)} />
        </h3>,
      )
    } else if (line.startsWith('## ')) {
      flushList()
      elements.push(
        <h2 key={key++} className="mt-4 mb-2 text-base font-bold text-white">
          <InlineMarkdown text={line.slice(3)} />
        </h2>,
      )
    } else if (line.startsWith('# ')) {
      flushList()
      elements.push(
        <h1 key={key++} className="mt-4 mb-2 text-lg font-bold text-white">
          <InlineMarkdown text={line.slice(2)} />
        </h1>,
      )
    }
    // List item
    else if (line.startsWith('- ') || line.startsWith('* ')) {
      listBuffer.push(line.slice(2))
    } else if (/^\d+\. /.test(line)) {
      listBuffer.push(line.replace(/^\d+\. /u, ''))
    }
    // Blank line
    else if (line.trim() === '') {
      flushList()
    }
    // Normal paragraph
    else {
      flushList()
      elements.push(
        <p key={key++} className="my-1 text-sm text-slate-200 leading-relaxed">
          <InlineMarkdown text={line} />
        </p>,
      )
    }

    i++
  }

  flushList()
  return <div>{elements}</div>
}

function InlineMarkdown({ text }: { text: string }) {
  // Process inline: **bold**, `code`, *italic*
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g)
  return (
    <>
      {parts.map((part, i) => {
        if (part.startsWith('**') && part.endsWith('**')) {
          return <strong key={i} className="font-semibold text-white">{part.slice(2, -2)}</strong>
        }
        if (part.startsWith('`') && part.endsWith('`')) {
          return (
            <code key={i} className="rounded bg-slate-700/60 px-1 py-0.5 font-mono text-[11px] text-violet-300">
              {part.slice(1, -1)}
            </code>
          )
        }
        if (part.startsWith('*') && part.endsWith('*')) {
          return <em key={i} className="italic text-slate-300">{part.slice(1, -1)}</em>
        }
        return <span key={i}>{part}</span>
      })}
    </>
  )
}

interface MessageItemProps {
  message: CopilotMessage
  onShowEvidence?: (message: CopilotMessage) => void
  isSelected?: boolean
  className?: string
}

export function MessageItem({
  message,
  onShowEvidence,
  isSelected = false,
  className,
}: MessageItemProps) {
  const [copied, setCopied] = useState(false)
  const [showTrace, setShowTrace] = useState(false)
  const isUser = message.role === 'user'
  const evidenceCount = message.evidence?.length ?? 0
  const confidence = message.confidence
  const isInsufficientEvidence =
    !isUser &&
    (confidence ?? 1) < 0.4 &&
    evidenceCount < 2 &&
    message.content !== 'Insufficient evidence available.'

  const handleCopy = useCallback(async () => {
    await navigator.clipboard.writeText(message.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }, [message.content])

  if (isUser) {
    return (
      <div className={cn('group flex justify-end gap-3 px-4 py-3', className)}>
        <div className="max-w-[75%]">
          <div className="rounded-2xl rounded-tr-sm bg-violet-600/20 border border-violet-500/30 px-4 py-2.5">
            <p className="text-sm text-slate-100 whitespace-pre-wrap leading-relaxed">
              {message.content}
            </p>
          </div>
          <div className="mt-1 flex items-center justify-end gap-1.5">
            <span className="text-[10px] text-slate-600">
              {formatDistanceToNow(new Date(message.createdAt), { addSuffix: true })}
            </span>
            <button
              onClick={handleCopy}
              className="opacity-0 group-hover:opacity-100 transition-opacity text-slate-600 hover:text-slate-400"
            >
              {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
            </button>
          </div>
        </div>
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-700 mt-0.5">
          <User className="h-3.5 w-3.5 text-slate-300" />
        </div>
      </div>
    )
  }

  // Assistant message
  return (
    <div
      className={cn(
        'group relative flex gap-3 px-4 py-4 transition-colors',
        isSelected && 'bg-violet-500/5',
        className,
      )}
    >
      {/* Avatar */}
      <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 shadow-md shadow-violet-500/20 mt-0.5">
        <Bot className="h-3.5 w-3.5 text-white" />
      </div>

      {/* Content */}
      <div className="min-w-0 flex-1">
        {/* Header row */}
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-slate-200">Aura Copilot</span>
          {message.intent && <IntentBadge intent={message.intent} />}
          {confidence !== undefined && <ConfidenceBadge confidence={confidence} />}
          <span className="text-[10px] text-slate-600">
            {formatDistanceToNow(new Date(message.createdAt), { addSuffix: true })}
          </span>
          {message.modelUsed && (
            <span className="text-[10px] text-slate-600 font-mono">{message.modelUsed}</span>
          )}
        </div>

        {/* Insufficient evidence warning */}
        {isInsufficientEvidence && (
          <div className="mb-2 flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
            <p className="text-xs text-amber-400">
              Insufficient evidence — answer based on general knowledge only.
            </p>
          </div>
        )}

        {/* Message body */}
        <MarkdownContent content={message.content} />

        {/* Footer actions */}
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {evidenceCount > 0 && (
            <button
              onClick={() => onShowEvidence?.(message)}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] font-medium transition-colors',
                isSelected
                  ? 'border-violet-500/50 bg-violet-500/20 text-violet-300'
                  : 'border-slate-700/60 bg-slate-800/50 text-slate-400 hover:border-violet-500/40 hover:text-violet-300',
              )}
            >
              <Layers className="h-3 w-3" />
              {evidenceCount} source{evidenceCount !== 1 ? 's' : ''}
            </button>
          )}

          {message.latencyMs && (
            <span className="text-[10px] text-slate-600">{message.latencyMs}ms</span>
          )}

          {/* Trace toggle (assistant with intent) */}
          {message.intent && (
            <button
              onClick={() => setShowTrace(!showTrace)}
              className="inline-flex items-center gap-1 text-[11px] text-slate-600 hover:text-slate-400 transition-colors"
            >
              {showTrace ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
              Trace
            </button>
          )}
        </div>

        {/* Copy button */}
        <button
          onClick={handleCopy}
          className="absolute right-4 top-4 opacity-0 group-hover:opacity-100 transition-opacity text-slate-600 hover:text-slate-400"
        >
          {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
        </button>

        {/* Trace viewer */}
        {showTrace && (
          <div className="mt-3">
            <TraceViewer message={message} />
          </div>
        )}
      </div>
    </div>
  )
}
