'use client'

import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { Bot } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { GraphNode } from '@/types/graph'

function AgentNodeComponent({ data, selected }: NodeProps) {
  const node = data as unknown as GraphNode & { isSearchResult?: boolean }
  const metrics = node.metrics
  const errorRate = metrics?.errorRate ?? 0
  const highError = errorRate > 0.05

  return (
    <div
      className={cn(
        'relative flex flex-col gap-1.5 rounded-lg border px-3 py-2.5 text-xs shadow-md transition-all',
        'bg-gradient-to-br from-violet-900 to-indigo-900 text-white',
        selected
          ? 'border-violet-400 shadow-violet-500/40 shadow-lg ring-1 ring-violet-400/60'
          : 'border-violet-700 hover:border-violet-500',
        node.isSearchResult && !selected && 'border-amber-400 ring-1 ring-amber-400/50',
      )}
      style={{ width: 160, minHeight: 72 }}
    >
      <Handle type="target" position={Position.Top} className="!bg-violet-500 !border-violet-400" />

      <div className="flex items-center gap-2">
        <Bot className="h-4 w-4 shrink-0 text-violet-300" />
        <p className="truncate font-semibold leading-tight" title={node.label}>
          {node.label.length > 20 ? node.label.slice(0, 20) + '…' : node.label}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {metrics?.costUsd !== undefined && (
          <span className="rounded bg-violet-800/70 px-1 text-[10px] text-violet-200">
            ${metrics.costUsd.toFixed(4)}
          </span>
        )}
        {metrics?.latencyMs !== undefined && (
          <span className="rounded bg-indigo-800/70 px-1 text-[10px] text-indigo-200">
            {metrics.latencyMs}ms
          </span>
        )}
        {highError && (
          <span className="rounded bg-red-900/70 px-1 text-[10px] text-red-300">
            {(errorRate * 100).toFixed(1)}% err
          </span>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="!bg-violet-500 !border-violet-400" />
    </div>
  )
}

export const AgentNode = memo(AgentNodeComponent)
