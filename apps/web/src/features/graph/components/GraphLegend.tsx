'use client'

import { useState } from 'react'
import { ChevronUp, ChevronDown } from 'lucide-react'
import { useGraphStore } from '@/store/graph.store'
import { cn } from '@/lib/utils'
import type { OverlayType } from '@/types/graph'

const legendData: Record<OverlayType, { label: string; color: string }[]> = {
  none: [],
  risk: [
    { label: 'Critical', color: '#ef4444' },
    { label: 'High', color: '#f97316' },
    { label: 'Medium', color: '#eab308' },
    { label: 'Low', color: '#22c55e' },
  ],
  complexity: [
    { label: 'Very High (>20)', color: '#ef4444' },
    { label: 'High (>10)', color: '#f97316' },
    { label: 'Medium (>5)', color: '#eab308' },
    { label: 'Low (≤5)', color: '#22c55e' },
  ],
  cost: [
    { label: 'Expensive (>$0.10)', color: '#ef4444' },
    { label: 'Moderate (>$0.01)', color: '#f97316' },
    { label: 'Low (>$0.001)', color: '#eab308' },
    { label: 'Cheap (≤$0.001)', color: '#22c55e' },
  ],
  latency: [
    { label: 'Very Slow (>5s)', color: '#ef4444' },
    { label: 'Slow (>2s)', color: '#f97316' },
    { label: 'Moderate (>500ms)', color: '#eab308' },
    { label: 'Fast (≤500ms)', color: '#22c55e' },
  ],
  errors: [
    { label: 'Critical (>10%)', color: '#ef4444' },
    { label: 'High (>5%)', color: '#f97316' },
    { label: 'Low (>1%)', color: '#eab308' },
    { label: 'Healthy (≤1%)', color: '#22c55e' },
  ],
  findings: [
    { label: 'Many (>5)', color: '#ef4444' },
    { label: 'Some (>2)', color: '#f97316' },
    { label: 'Few (>0)', color: '#eab308' },
    { label: 'None', color: '#22c55e' },
  ],
}

export function GraphLegend() {
  const { overlay } = useGraphStore()
  const [expanded, setExpanded] = useState(false)

  const entries = legendData[overlay]

  if (entries.length === 0) return null

  return (
    <div
      className={cn(
        'absolute bottom-4 left-4 z-10 rounded-lg border border-slate-700 bg-slate-800/95 backdrop-blur-sm shadow-lg transition-all',
        expanded ? 'w-44' : 'w-36',
      )}
    >
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between px-3 py-2 text-xs font-medium text-slate-300 hover:text-slate-100 transition-colors"
      >
        <span className="capitalize">{overlay} Legend</span>
        {expanded ? (
          <ChevronDown className="h-3.5 w-3.5" />
        ) : (
          <ChevronUp className="h-3.5 w-3.5" />
        )}
      </button>

      {expanded && (
        <div className="border-t border-slate-700 px-3 pb-3 pt-2">
          <ul className="space-y-1.5">
            {entries.map((entry) => (
              <li key={entry.label} className="flex items-center gap-2 text-[11px] text-slate-300">
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: entry.color }}
                />
                {entry.label}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
