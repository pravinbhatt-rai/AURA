'use client'

import { cn } from '@/lib/utils'
import { ArrowRight, TrendingDown, TrendingUp, Info } from 'lucide-react'
import type { OptimizationBeforeAfter, OptimizationSimulation } from '@/types/optimization'

interface BeforeAfterSimulationProps {
  beforeAfter: OptimizationBeforeAfter
  simulation?: OptimizationSimulation | null
}

export function BeforeAfterSimulation({ beforeAfter, simulation }: BeforeAfterSimulationProps) {
  const confidencePct = simulation ? Math.round(simulation.confidenceScore * 100) : 75

  return (
    <div className="space-y-6">
      {/* Narrative */}
      {beforeAfter.narrative && (
        <div className="rounded-lg border bg-muted/30 p-4">
          <p className="text-sm leading-relaxed">{beforeAfter.narrative}</p>
        </div>
      )}

      {/* Confidence note */}
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Info className="h-3.5 w-3.5" />
        <span>Projections at {confidencePct}% confidence based on static analysis. Validate with A/B testing.</span>
      </div>

      {/* Metrics grid */}
      <div className="space-y-3">
        {beforeAfter.metrics.map((metric) => {
          const isImprovement = metric.improvementPercent > 0
          const isPositiveMetric = ['Reliability', 'Aura Score'].includes(metric.name)
          const actuallyBetter = isPositiveMetric ? isImprovement : !isImprovement
          const TrendIcon = actuallyBetter ? TrendingDown : TrendingUp
          const trendColor = actuallyBetter ? 'text-emerald-500' : 'text-red-400'
          const absImprovement = Math.abs(metric.improvementPercent)

          return (
            <div key={metric.name} className="rounded-lg border bg-card p-4">
              <div className="flex items-center justify-between gap-4">
                <p className="text-sm font-medium w-32 shrink-0">{metric.name}</p>

                <div className="flex items-center gap-3 flex-1">
                  {/* Current */}
                  <div className="text-center flex-1">
                    <p className="text-xs text-muted-foreground mb-0.5">Current</p>
                    <p className="text-base font-semibold text-muted-foreground">
                      {metric.currentValue}{metric.unit}
                    </p>
                  </div>

                  <ArrowRight className="h-4 w-4 text-muted-foreground shrink-0" />

                  {/* Optimized */}
                  <div className="text-center flex-1">
                    <p className="text-xs text-muted-foreground mb-0.5">Optimized</p>
                    <p className={cn('text-base font-bold', actuallyBetter ? 'text-emerald-500' : 'text-muted-foreground')}>
                      {metric.optimizedValue}{metric.unit}
                    </p>
                  </div>

                  {/* Delta */}
                  {absImprovement > 0.5 && (
                    <div className={cn('flex items-center gap-1 shrink-0 min-w-[60px] justify-end', trendColor)}>
                      <TrendIcon className="h-3.5 w-3.5" />
                      <span className="text-sm font-bold">{absImprovement.toFixed(0)}%</span>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )
        })}
      </div>

      {/* Top wins */}
      {beforeAfter.topWins.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Top 3 High-Impact Changes</p>
          {beforeAfter.topWins.map((win, i) => (
            <div key={i} className="flex items-start gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-violet-100 dark:bg-violet-900/30 text-[10px] font-bold text-violet-600 dark:text-violet-400">
                {i + 1}
              </span>
              <p className="text-sm">{win}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
