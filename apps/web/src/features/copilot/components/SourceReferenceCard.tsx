'use client'

import { useState } from 'react'
import {
  FileCode,
  BarChart2,
  Brain,
  Database,
  Zap,
  GitBranch,
  ChevronDown,
  ChevronUp,
  ExternalLink,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import type { EvidenceItem } from '@/types/copilot'

interface SourceReferenceCardProps {
  item: EvidenceItem
  className?: string
}

function getSourceIcon(source: string): React.ElementType {
  const map: Record<string, React.ElementType> = {
    analysis_finding: BarChart2,
    optimization_recommendation: Zap,
    repository_memory: Database,
    agent_dna: Brain,
    code_file: FileCode,
    architecture: GitBranch,
    deployment: Zap,
    evaluation: BarChart2,
  }
  return map[source] ?? FileCode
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

function getRelevanceColor(score: number): string {
  if (score >= 0.8) return 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20'
  if (score >= 0.6) return 'text-amber-400 bg-amber-500/10 border-amber-500/20'
  return 'text-slate-400 bg-slate-700/50 border-slate-600/20'
}

export function SourceReferenceCard({ item, className }: SourceReferenceCardProps) {
  const [expanded, setExpanded] = useState(false)
  const Icon = getSourceIcon(item.source)
  const sourceLabel = getSourceLabel(item.source)
  const relevanceColor = getRelevanceColor(item.relevanceScore)

  const isContentLong = item.content.length > 160

  return (
    <div
      className={cn(
        'rounded-lg border border-slate-700/60 bg-slate-800/40 p-3 transition-all duration-150',
        'hover:border-violet-500/30 hover:bg-slate-800/70',
        className,
      )}
    >
      {/* Header */}
      <div className="flex items-start gap-2.5">
        <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-slate-700/60">
          <Icon className="h-3.5 w-3.5 text-slate-400" />
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs font-medium text-slate-100 truncate">{item.title}</span>
            <span
              className={cn(
                'shrink-0 rounded-full border px-1.5 py-0.5 font-mono text-[9px] font-semibold tracking-wider',
                relevanceColor,
              )}
            >
              {Math.round(item.relevanceScore * 100)}%
            </span>
          </div>

          <div className="mt-0.5 flex items-center gap-1.5 flex-wrap">
            <span className="rounded bg-slate-700/60 px-1.5 py-0.5 text-[10px] text-slate-400 font-medium">
              {sourceLabel}
            </span>
            {item.citation && (
              <span className="text-[10px] text-slate-500 truncate max-w-[180px]">
                {item.citation}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="mt-2.5 pl-8">
        <p
          className={cn(
            'text-xs text-slate-400 leading-relaxed',
            !expanded && isContentLong && 'line-clamp-2',
          )}
        >
          {item.content}
        </p>

        {isContentLong && (
          <button
            onClick={() => setExpanded(!expanded)}
            className="mt-1 inline-flex items-center gap-0.5 text-[10px] text-violet-400 hover:text-violet-300 transition-colors"
          >
            {expanded ? (
              <>
                <ChevronUp className="h-3 w-3" />
                Show less
              </>
            ) : (
              <>
                <ChevronDown className="h-3 w-3" />
                Show more
              </>
            )}
          </button>
        )}

        {/* File path */}
        {item.filePath && (
          <div className="mt-2 flex items-center gap-1">
            <FileCode className="h-3 w-3 shrink-0 text-slate-500" />
            <span className="font-mono text-[10px] text-slate-500 truncate hover:text-violet-400 transition-colors cursor-pointer">
              {item.filePath}
            </span>
            <ExternalLink className="h-2.5 w-2.5 text-slate-600 shrink-0" />
          </div>
        )}
      </div>
    </div>
  )
}
