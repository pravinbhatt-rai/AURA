'use client'

import { AlertTriangle, Layers } from 'lucide-react'
import { ScrollArea } from '@/components/ui/scroll-area'
import { cn } from '@/lib/utils'
import { ConfidenceBadge } from './ConfidenceBadge'
import { SourceReferenceCard } from './SourceReferenceCard'
import type { EvidenceItem } from '@/types/copilot'

interface EvidencePanelProps {
  evidence: EvidenceItem[]
  confidence?: number
  isStreaming?: boolean
  className?: string
}

function getSourceLabel(source: string): string {
  const map: Record<string, string> = {
    analysis_finding: 'Analysis',
    optimization_recommendation: 'Optimization',
    repository_memory: 'Memory',
    agent_dna: 'Agent DNA',
    code_file: 'Code',
    architecture: 'Architecture',
    deployment: 'Deployment',
    evaluation: 'Evaluation',
  }
  return map[source] ?? source.replace(/_/g, ' ')
}

function groupBySource(items: EvidenceItem[]): Map<string, EvidenceItem[]> {
  const map = new Map<string, EvidenceItem[]>()
  for (const item of items) {
    const group = getSourceLabel(item.source)
    const existing = map.get(group) ?? []
    map.set(group, [...existing, item])
  }
  return map
}

export function EvidencePanel({
  evidence,
  confidence,
  isStreaming = false,
  className,
}: EvidencePanelProps) {
  const hasEvidence = evidence.length > 0
  const isLowConfidence = (confidence ?? 1) < 0.5 && hasEvidence
  const isInsufficientEvidence = (confidence ?? 1) < 0.4 && evidence.length < 2
  const grouped = groupBySource(evidence)

  return (
    <div
      className={cn(
        'flex h-full flex-col border-l border-slate-700/60 bg-slate-900/50',
        className,
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-700/60 px-4 py-3">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-slate-400" />
          <span className="text-sm font-semibold text-slate-200">
            Evidence
            {hasEvidence && (
              <span className="ml-1.5 rounded-full bg-violet-500/20 px-1.5 py-0.5 text-[10px] text-violet-300 font-mono">
                {evidence.length}
              </span>
            )}
          </span>
        </div>
        {hasEvidence && <ConfidenceBadge confidence={confidence} />}
      </div>

      <ScrollArea className="flex-1">
        <div className="p-3 space-y-3">
          {/* Streaming indicator */}
          {isStreaming && !hasEvidence && (
            <div className="flex items-center gap-2 rounded-lg border border-violet-500/20 bg-violet-500/5 p-3">
              <div className="flex gap-0.5">
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    className="h-1.5 w-1.5 rounded-full bg-violet-400 animate-bounce"
                    style={{ animationDelay: `${i * 0.15}s` }}
                  />
                ))}
              </div>
              <span className="text-xs text-violet-400">Gathering evidence...</span>
            </div>
          )}

          {/* Insufficient evidence warning */}
          {isInsufficientEvidence && !isStreaming && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400 mt-0.5" />
              <div>
                <p className="text-xs font-medium text-amber-300">Limited Evidence</p>
                <p className="mt-0.5 text-xs text-amber-400/80">
                  Insufficient evidence — treat this answer with caution. Only{' '}
                  {evidence.length} source{evidence.length !== 1 ? 's' : ''} found.
                </p>
              </div>
            </div>
          )}

          {/* Low confidence warning */}
          {isLowConfidence && !isInsufficientEvidence && !isStreaming && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/20 bg-amber-500/5 p-2.5">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-500 mt-0.5" />
              <p className="text-xs text-amber-500">
                Low confidence — answer may not be fully grounded in evidence.
              </p>
            </div>
          )}

          {/* Empty state */}
          {!hasEvidence && !isStreaming && (
            <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
              <Layers className="h-8 w-8 text-slate-600 mb-3" />
              <p className="text-sm font-medium text-slate-400">No evidence selected</p>
              <p className="mt-1 text-xs text-slate-500">
                Click a message to see its sources and citations.
              </p>
            </div>
          )}

          {/* Source groups */}
          {hasEvidence && (
            <div className="space-y-4">
              {/* Source type breakdown */}
              {grouped.size > 1 && (
                <div className="flex flex-wrap gap-1.5">
                  {[...grouped.entries()].map(([label, items]) => (
                    <span
                      key={label}
                      className="inline-flex items-center gap-1 rounded-full border border-slate-700/60 bg-slate-800/60 px-2 py-0.5 text-[10px] text-slate-400"
                    >
                      {label}
                      <span className="text-slate-500">·{items.length}</span>
                    </span>
                  ))}
                </div>
              )}

              {/* All evidence cards */}
              {[...grouped.entries()].map(([label, items]) => (
                <div key={label}>
                  {grouped.size > 1 && (
                    <p className="mb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                      {label}
                    </p>
                  )}
                  <div className="space-y-2">
                    {items.map((item, idx) => (
                      <SourceReferenceCard key={`${item.citation}-${idx}`} item={item} />
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  )
}
