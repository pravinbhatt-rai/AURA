'use client'

import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { Folder, File, Code2, FunctionSquare, Package, ChevronRight } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { GraphNode, NodeKind, RiskLevel } from '@/types/graph'

const kindIcon: Record<NodeKind, React.ElementType> = {
  repository: Package,
  directory: Folder,
  file: File,
  class: Code2,
  function: FunctionSquare,
  module: Package,
  agent: Package,
  tool: Package,
  model: Package,
  prompt: Package,
  memory: Package,
  deployment: Package,
  cluster: Package,
}

const riskDot: Record<RiskLevel, string> = {
  critical: 'bg-red-500',
  high: 'bg-orange-500',
  medium: 'bg-yellow-500',
  low: 'bg-green-500',
  none: 'bg-slate-600',
}

function RepositoryNodeComponent({ data, selected }: NodeProps) {
  const node = data as unknown as GraphNode & { isSearchResult?: boolean }
  const Icon = kindIcon[node.kind] ?? File
  const risk = node.riskLevel ?? 'none'
  const findingsCount = node.findings?.length ?? 0
  const hasChildren = (node.children?.length ?? 0) > 0

  return (
    <div
      className={cn(
        'relative flex items-center gap-2 rounded-lg border px-3 py-2 text-xs shadow-md transition-all',
        'bg-slate-800 text-slate-100',
        selected
          ? 'border-violet-500 shadow-violet-500/30 shadow-lg ring-1 ring-violet-500/50'
          : 'border-slate-600 hover:border-slate-400',
        node.isSearchResult && !selected && 'border-amber-400 ring-1 ring-amber-400/50',
      )}
      style={{ width: 160, minHeight: 56 }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500 !border-slate-400" />

      {/* Risk dot */}
      <div
        className={cn(
          'absolute right-2 top-2 h-2 w-2 rounded-full',
          riskDot[risk],
        )}
      />

      <Icon className="h-4 w-4 shrink-0 text-violet-400" />

      <div className="min-w-0 flex-1">
        <p className="truncate font-medium leading-tight" title={node.label}>
          {node.label.length > 20 ? node.label.slice(0, 20) + '…' : node.label}
        </p>
        <div className="mt-0.5 flex items-center gap-1.5">
          {node.linesOfCode !== undefined && (
            <span className="rounded bg-slate-700 px-1 text-[10px] text-slate-400">
              {node.linesOfCode} LOC
            </span>
          )}
          {findingsCount > 0 && (
            <span className="rounded bg-red-900/60 px-1 text-[10px] text-red-300">
              {findingsCount} issues
            </span>
          )}
        </div>
      </div>

      {hasChildren && !node.isExpanded && (
        <ChevronRight className="h-3 w-3 shrink-0 text-slate-500" />
      )}

      <Handle type="source" position={Position.Bottom} className="!bg-slate-500 !border-slate-400" />
    </div>
  )
}

export const RepositoryNode = memo(RepositoryNodeComponent)
