'use client'

import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { Cpu } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { GraphNode } from '@/types/graph'

function ModelNodeComponent({ data, selected }: NodeProps) {
  const node = data as unknown as GraphNode & { isSearchResult?: boolean }
  const metrics = node.metrics

  return (
    <div
      className={cn(
        'relative flex flex-col gap-1.5 rounded-lg border px-3 py-2.5 text-xs shadow-md transition-all',
        'bg-slate-800 text-slate-100',
        selected
          ? 'border-cyan-400 shadow-cyan-500/30 shadow-lg ring-1 ring-cyan-400/50'
          : 'border-cyan-700 hover:border-cyan-500',
        node.isSearchResult && !selected && 'border-amber-400 ring-1 ring-amber-400/50',
      )}
      style={{ width: 160, minHeight: 64 }}
    >
      <Handle type="target" position={Position.Top} className="!bg-cyan-500 !border-cyan-400" />

      <div className="flex items-center gap-2">
        <Cpu className="h-4 w-4 shrink-0 text-cyan-400" />
        <p className="truncate font-medium leading-tight" title={node.label}>
          {node.label.length > 20 ? node.label.slice(0, 20) + '…' : node.label}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {metrics?.costUsd !== undefined && (
          <span className="rounded bg-slate-700 px-1 text-[10px] text-slate-300">
            ${metrics.costUsd.toFixed(4)}
          </span>
        )}
        {metrics?.latencyMs !== undefined && (
          <span className="rounded bg-cyan-900/60 px-1 text-[10px] text-cyan-300">
            avg {metrics.latencyMs}ms
          </span>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="!bg-cyan-500 !border-cyan-400" />
    </div>
  )
}

export const ModelNode = memo(ModelNodeComponent)
