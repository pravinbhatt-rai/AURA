'use client'

import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { Wrench } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { GraphNode } from '@/types/graph'

function ToolNodeComponent({ data, selected }: NodeProps) {
  const node = data as unknown as GraphNode & { isSearchResult?: boolean }
  const metrics = node.metrics

  return (
    <div
      className={cn(
        'relative flex flex-col gap-1.5 rounded-lg border px-3 py-2.5 text-xs shadow-md transition-all',
        'bg-slate-800 text-slate-100',
        selected
          ? 'border-blue-400 shadow-blue-500/30 shadow-lg ring-1 ring-blue-400/50'
          : 'border-blue-700 hover:border-blue-500',
        node.isSearchResult && !selected && 'border-amber-400 ring-1 ring-amber-400/50',
      )}
      style={{ width: 144, minHeight: 60 }}
    >
      <Handle type="target" position={Position.Top} className="!bg-blue-500 !border-blue-400" />

      <div className="flex items-center gap-2">
        <Wrench className="h-4 w-4 shrink-0 text-blue-400" />
        <p className="truncate font-medium leading-tight" title={node.label}>
          {node.label.length > 18 ? node.label.slice(0, 18) + '…' : node.label}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {metrics?.callCount !== undefined && (
          <span className="rounded bg-slate-700 px-1 text-[10px] text-slate-300">
            {metrics.callCount} calls
          </span>
        )}
        {metrics?.successRate !== undefined && (
          <span className={cn(
            'rounded px-1 text-[10px]',
            metrics.successRate >= 0.9
              ? 'bg-green-900/60 text-green-300'
              : 'bg-yellow-900/60 text-yellow-300',
          )}>
            {(metrics.successRate * 100).toFixed(0)}% ok
          </span>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="!bg-blue-500 !border-blue-400" />
    </div>
  )
}

export const ToolNode = memo(ToolNodeComponent)
