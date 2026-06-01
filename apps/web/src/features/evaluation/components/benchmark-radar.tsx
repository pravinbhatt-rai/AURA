'use client'

import { cn } from '@/lib/utils'
import type { EvaluationBenchmark } from '@/types/evaluation'

interface BenchmarkRadarProps {
  benchmarks: EvaluationBenchmark[]
  scores: Array<{ dimension: string; score: number }>
  className?: string
}

const DIMENSION_LABELS: Record<string, string> = {
  hallucination: 'Hallucination',
  reliability: 'Reliability',
  security: 'Security',
  cost: 'Cost',
  latency: 'Latency',
  tool: 'Tools',
  memory: 'Memory',
  prompt: 'Prompts',
}

export function BenchmarkTable({ benchmarks, scores, className }: BenchmarkRadarProps) {
  const scoreMap = Object.fromEntries(scores.map(s => [s.dimension, s.score]))

  const getPercentileLabel = (p: number | null) => {
    if (p == null) return 'Insufficient data'
    if (p >= 90) return 'Top 10%'
    if (p >= 75) return 'Top 25%'
    if (p >= 50) return 'Top 50%'
    if (p >= 25) return 'Below average'
    return 'Bottom 25%'
  }

  const getPercentileColor = (p: number | null) => {
    if (p == null) return 'text-muted-foreground'
    if (p >= 90) return 'text-emerald-500'
    if (p >= 75) return 'text-blue-500'
    if (p >= 50) return 'text-amber-500'
    return 'text-red-400'
  }

  return (
    <div className={cn('space-y-2', className)}>
      {benchmarks
        .filter(b => b.dimension !== 'overall')
        .sort((a, b) => (b.percentileRank ?? 0) - (a.percentileRank ?? 0))
        .map((b) => {
          const score = scoreMap[b.dimension] ?? b.score
          const label = DIMENSION_LABELS[b.dimension] || b.dimension

          return (
            <div key={b.dimension} className="flex items-center gap-3 rounded-lg border bg-card p-3">
              <div className="w-24 shrink-0">
                <p className="text-xs font-medium">{label}</p>
                <p className="text-[10px] text-muted-foreground">{b.comparisonGroupSize} repos</p>
              </div>

              {/* Score bar */}
              <div className="flex-1">
                <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                  <div
                    className="h-full rounded-full bg-violet-500 transition-all duration-500"
                    style={{ width: `${score}%` }}
                  />
                </div>
              </div>

              <div className="w-16 text-right shrink-0">
                <p className="text-sm font-bold">{Math.round(score)}</p>
              </div>

              <div className="w-24 text-right shrink-0">
                <p className={cn('text-xs font-semibold', getPercentileColor(b.percentileRank))}>
                  {getPercentileLabel(b.percentileRank)}
                </p>
              </div>
            </div>
          )
        })}
    </div>
  )
}
