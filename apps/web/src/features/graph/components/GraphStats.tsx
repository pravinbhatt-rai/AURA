'use client'

import { useGraphStats } from '@/hooks/use-graph'
import { useGraphStore } from '@/store/graph.store'
import { cn } from '@/lib/utils'

function Score({ value, label }: { value: number; label: string }) {
  const pct = value / 10
  const color =
    pct >= 0.7 ? 'text-green-400' : pct >= 0.4 ? 'text-yellow-400' : 'text-red-400'
  return (
    <span className="flex items-center gap-1">
      <span className="text-slate-500">{label}:</span>
      <span className={cn('font-semibold', color)}>{value.toFixed(1)}/10</span>
    </span>
  )
}

export function GraphStats() {
  const { activeRepositoryId } = useGraphStore()
  const { data: stats } = useGraphStats(activeRepositoryId)

  if (!stats) return null

  return (
    <div className="flex h-8 items-center gap-4 border-b border-slate-700 bg-slate-900/80 px-4 text-xs text-slate-400">
      <span>
        <span className="font-semibold text-slate-300">{stats.totalNodes.toLocaleString()}</span>{' '}
        nodes
      </span>
      <span>
        <span className="font-semibold text-slate-300">{stats.totalEdges.toLocaleString()}</span>{' '}
        edges
      </span>
      {stats.circularDepsCount > 0 && (
        <span className="text-orange-400">
          <span className="font-semibold">{stats.circularDepsCount}</span> circular deps
        </span>
      )}
      <Score value={stats.complexityScore} label="Complexity" />
      <Score value={stats.maintainabilityScore} label="Maintainability" />
    </div>
  )
}
