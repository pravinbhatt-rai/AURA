'use client'

import { cn } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import type { AnalysisRecommendation } from '@/types/analysis'
import { CheckCircle, TrendingDown, Zap } from 'lucide-react'

const EFFORT_CONFIG = {
  low:    { label: 'Low effort', className: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400' },
  medium: { label: 'Medium effort', className: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400' },
  high:   { label: 'High effort', className: 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400' },
}

const IMPACT_CONFIG = {
  low:    { icon: '●', className: 'text-slate-500' },
  medium: { icon: '●●', className: 'text-amber-500' },
  high:   { icon: '●●●', className: 'text-emerald-500' },
}

interface RecommendationsListProps {
  recommendations: AnalysisRecommendation[]
}

export function RecommendationsList({ recommendations }: RecommendationsListProps) {
  if (recommendations.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground text-sm">
        No recommendations generated.
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {recommendations.map((rec) => {
        const effort = EFFORT_CONFIG[rec.effortLevel] || EFFORT_CONFIG.medium
        const impact = IMPACT_CONFIG[rec.impactLevel] || IMPACT_CONFIG.medium

        return (
          <Card key={rec.id} className="group hover:shadow-sm transition-shadow">
            <CardHeader className="pb-3">
              <div className="flex items-start gap-3">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-violet-100 dark:bg-violet-900/30 text-violet-600 dark:text-violet-400 text-xs font-bold">
                  {rec.priority}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-sm">{rec.title}</span>
                    <Badge variant="outline" className="text-[10px]">{rec.category}</Badge>
                  </div>
                  <div className="flex gap-3 mt-1">
                    <span className={cn('text-[10px] font-medium px-1.5 py-0.5 rounded-full', effort.className)}>
                      {effort.label}
                    </span>
                    <span className={cn('text-[10px] font-medium self-center', impact.className)}>
                      {impact.icon} Impact
                    </span>
                  </div>
                </div>
              </div>
            </CardHeader>
            <CardContent className="pt-0 space-y-3">
              <p className="text-sm text-muted-foreground">{rec.description}</p>

              {rec.actionSteps.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Action Steps</p>
                  {rec.actionSteps.map((step, i) => (
                    <div key={i} className="flex items-start gap-2">
                      <CheckCircle className="h-3.5 w-3.5 text-emerald-500 shrink-0 mt-0.5" />
                      <p className="text-xs">{step}</p>
                    </div>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap gap-3 pt-1">
                {rec.estimatedCostSavingsPercent != null && (
                  <div className="flex items-center gap-1 text-xs text-emerald-600 dark:text-emerald-400">
                    <TrendingDown className="h-3.5 w-3.5" />
                    {Math.round(rec.estimatedCostSavingsPercent)}% cost reduction
                  </div>
                )}
                {rec.estimatedLatencyReductionMs != null && (
                  <div className="flex items-center gap-1 text-xs text-blue-600 dark:text-blue-400">
                    <Zap className="h-3.5 w-3.5" />
                    {Math.round(rec.estimatedLatencyReductionMs)}ms faster
                  </div>
                )}
                {rec.expectedImprovement && (
                  <p className="text-xs text-muted-foreground">{rec.expectedImprovement}</p>
                )}
              </div>
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}
