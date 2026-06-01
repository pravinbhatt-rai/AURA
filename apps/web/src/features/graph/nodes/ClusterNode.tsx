'use client'

import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { Layers } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { GraphNode } from '@/types/graph'

function ClusterNodeComponent({ data, selected }: NodeProps) {
  const node = data as unknown as GraphNode & { isSearchResult?: boolean }
  const count = node.clusterSize ?? 0
  const size = Math.max(120, Math.min(240, 80 + count * 4))

  return (
    <div
      className={cn(
        'relative flex flex-col items-center justify-center gap-1.5 rounded-xl border-2 border-dashed text-xs transition-all cursor-pointer',
        'bg-slate-800/60 text-slate-300',
        selected
          ? 'border-violet-400 shadow-violet-500/30 shadow-lg'
          : 'border-slate-500 hover:border-slate-300',
        node.isSearchResult && !selected && 'border-amber-400',
      )}
      style={{ width: size, height: size }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500 !border-slate-400" />

      <Layers className="h-6 w-6 text-slate-400" />
      <p className="text-center font-semibold">{node.label}</p>
      <span className="rounded-full bg-slate-700 px-2 py-0.5 text-[10px] text-slate-300">
        {count} nodes
      </span>

      <Handle type="source" position={Position.Bottom} className="!bg-slate-500 !border-slate-400" />
    </div>
  )
}

export const ClusterNode = memo(ClusterNodeComponent)
