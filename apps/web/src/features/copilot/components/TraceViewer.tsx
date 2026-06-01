'use client'

import { useState } from 'react'
import {
  ChevronDown,
  ChevronUp,
  MessageSquare,
  Brain,
  Database,
  FileSearch,
  Sparkles,
  Clock,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import type { CopilotMessage } from '@/types/copilot'

interface TraceStep {
  label: string
  detail: string
  Icon: React.ElementType
  latencyMs?: number
  status: 'done' | 'skipped' | 'error'
}

function buildTrace(message: CopilotMessage): TraceStep[] {
  const steps: TraceStep[] = []

  // Step 1: Question received
  steps.push({
    label: 'Question Received',
    detail: message.content.slice(0, 80) + (message.content.length > 80 ? '…' : ''),
    Icon: MessageSquare,
    status: 'done',
  })

  // Step 2: Intent detection
  if (message.intent) {
    steps.push({
      label: 'Intent Detected',
      detail: `Classified as: ${message.intent}`,
      Icon: Brain,
      status: 'done',
    })
  }

  // Step 3: Context sources
  const sourceCount = message.sourcesUsed?.length ?? 0
  steps.push({
    label: 'Context Sources',
    detail:
      sourceCount > 0
        ? `Queried ${sourceCount} source${sourceCount !== 1 ? 's' : ''}: ${message.sourcesUsed?.join(', ')}`
        : 'No external sources queried',
    Icon: Database,
    status: sourceCount > 0 ? 'done' : 'skipped',
  })

  // Step 4: Evidence retrieval
  const evidenceCount = message.evidence?.length ?? 0
  steps.push({
    label: 'Evidence Retrieved',
    detail:
      evidenceCount > 0
        ? `Found ${evidenceCount} relevant evidence item${evidenceCount !== 1 ? 's' : ''}`
        : 'No evidence found — general knowledge used',
    Icon: FileSearch,
    status: evidenceCount > 0 ? 'done' : 'skipped',
  })

  // Step 5: Answer generation
  steps.push({
    label: 'Answer Generated',
    detail: message.modelUsed
      ? `Generated via ${message.modelUsed}${message.latencyMs ? ` in ${message.latencyMs}ms` : ''}`
      : 'Answer composed from retrieved evidence',
    Icon: Sparkles,
    latencyMs: message.latencyMs,
    status: 'done',
  })

  return steps
}

interface TraceViewerProps {
  message: CopilotMessage
  className?: string
}

export function TraceViewer({ message, className }: TraceViewerProps) {
  const [expanded, setExpanded] = useState(false)
  const steps = buildTrace(message)

  return (
    <div className={cn('rounded-lg border border-slate-700/60 bg-slate-800/30', className)}>
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between px-3 py-2 text-left"
      >
        <div className="flex items-center gap-2">
          <Brain className="h-3.5 w-3.5 text-violet-400" />
          <span className="text-xs font-medium text-slate-300">Reasoning Trace</span>
          <span className="text-[10px] text-slate-500">
            {steps.length} steps
            {message.latencyMs ? ` · ${message.latencyMs}ms total` : ''}
          </span>
        </div>
        {expanded ? (
          <ChevronUp className="h-3.5 w-3.5 text-slate-500" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-slate-500" />
        )}
      </button>

      {expanded && (
        <div className="border-t border-slate-700/40 px-3 py-3">
          <div className="space-y-0">
            {steps.map((step, idx) => {
              const Icon = step.Icon
              const isLast = idx === steps.length - 1
              return (
                <div key={idx} className="flex gap-2.5">
                  {/* Icon + connector line */}
                  <div className="flex flex-col items-center">
                    <div
                      className={cn(
                        'flex h-6 w-6 shrink-0 items-center justify-center rounded-full border',
                        step.status === 'done' &&
                          'border-violet-500/40 bg-violet-500/10 text-violet-400',
                        step.status === 'skipped' &&
                          'border-slate-600/60 bg-slate-800/60 text-slate-500',
                        step.status === 'error' &&
                          'border-red-500/40 bg-red-500/10 text-red-400',
                      )}
                    >
                      <Icon className="h-3 w-3" />
                    </div>
                    {!isLast && (
                      <div className="mt-0.5 h-full w-px bg-slate-700/60 min-h-[16px]" />
                    )}
                  </div>

                  {/* Content */}
                  <div className="pb-3 min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          'text-xs font-medium',
                          step.status === 'done' ? 'text-slate-200' : 'text-slate-500',
                        )}
                      >
                        {step.label}
                      </span>
                      {step.latencyMs && (
                        <span className="inline-flex items-center gap-0.5 text-[10px] text-slate-500">
                          <Clock className="h-2.5 w-2.5" />
                          {step.latencyMs}ms
                        </span>
                      )}
                      {step.status === 'skipped' && (
                        <span className="text-[10px] text-slate-600 italic">skipped</span>
                      )}
                    </div>
                    <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">
                      {step.detail}
                    </p>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
